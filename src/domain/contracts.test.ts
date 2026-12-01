import { describe, expect, it } from "vitest";
import { readFileSync } from "node:fs";
import {
  courseSchema,
  haversine,
  recommendationRequestSchema,
  roadNetworkSchema,
  lineDistance,
} from "./contracts";
import { makeMockCourse } from "../data/mock";
import { STARTS } from "./catalog";
const request = recommendationRequestSchema.parse({
  schema_version: "1.0",
  start: STARTS[0]!.coordinate,
  target_distance_m: 5000,
  purpose: "PACE",
  time_of_day: "day",
  route_type: "loop",
  distance_tolerance_ratio: 0.1,
});
describe("데이터 경계와 회귀 경로 계약", () => {
  it("지도 방향은 경로의 각 구간과 대응하며 가로등 위치는 경위도다", () => {
    const course = makeMockCourse(request, "POWER");
    const directions = course.geometry.coordinates
      .slice(1)
      .map((_, i) => (i === 0 ? "up" : null));
    expect(
      courseSchema.parse({ ...course, terrain_directions: directions })
        .terrain_directions,
    ).toEqual(directions);
    expect(
      courseSchema.safeParse({
        ...course,
        terrain_directions: directions.slice(1),
      }).success,
    ).toBe(false);
    expect(
      courseSchema.safeParse({ ...course, streetlight_positions: [[127, 95]] })
        .success,
    ).toBe(false);
  });
  it("환경 패널티의 0·1·미측정과 구버전 점수를 구분한다", () => {
    const course = makeMockCourse(request, "PACE");
    for (const value of [0, 1, 0.047123, null]) {
      expect(
        courseSchema.parse({
          ...course,
          summary: { ...course.summary, environment_penalty: value },
        }).summary.environment_penalty,
      ).toBe(value);
    }
    for (const value of [-0.01, 1.01, 95]) {
      expect(
        courseSchema.safeParse({
          ...course,
          summary: { ...course.summary, environment_penalty: value },
        }).success,
      ).toBe(false);
    }
    const { environment_penalty: _, ...legacySummary } = course.summary;
    const legacy = courseSchema.parse({
      ...course,
      summary: { ...legacySummary, environment_score: 95 },
    });
    expect(legacy.summary.environment_penalty).toBeNull();
    expect(legacy.summary).not.toHaveProperty("environment_score");
  });
  it("신호등 위치는 생략·미확인·측정된 0을 구분하고 실제 좌표와 개수를 검증한다", () => {
    const course = makeMockCourse(request, "PACE");
    expect(courseSchema.parse(course).signal_positions).toBeUndefined();
    expect(
      courseSchema.parse({ ...course, signal_positions: null })
        .signal_positions,
    ).toBeNull();
    expect(
      courseSchema.parse({
        ...course,
        summary: { ...course.summary, signal_count: 0 },
        signal_positions: [],
      }).signal_positions,
    ).toEqual([]);
    const positions = [STARTS[0]!.coordinate, STARTS[1]!.coordinate];
    expect(
      courseSchema.parse({ ...course, signal_positions: positions })
        .signal_positions,
    ).toEqual(positions);
    expect(
      courseSchema.safeParse({
        ...course,
        signal_positions: [
          [200, 37],
          [127, 37],
        ],
      }).success,
    ).toBe(false);
    expect(
      courseSchema.safeParse({
        ...course,
        signal_positions: [...positions, positions[0]],
      }).success,
    ).toBe(false);
  });
  it.each(["PACE", "POWER", "NIGHT", "GREEN"] as const)(
    "%s 코스는 선택한 출발지로 돌아오며 목표 거리와 일치한다",
    (purpose) => {
      for (const start of STARTS)
        for (const distance of [3000, 5000, 8000]) {
          const course = makeMockCourse(
            {
              ...request,
              route_type: "loop",
              start: start.coordinate,
              target_distance_m: distance,
            },
            purpose,
          );
          expect(course.geometry.coordinates[0]).toEqual(start.coordinate);
          expect(
            haversine(
              course.geometry.coordinates[0]!,
              course.geometry.coordinates.at(-1)!,
            ),
          ).toBeLessThan(1);
          expect(Math.abs(course.summary.distance_m - distance)).toBeLessThan(
            10,
          );
        }
    },
  );
  it("허용 오차 0인 요청에서 대안 코스의 거리를 임의로 늘리지 않는다", () => {
    const course = makeMockCourse(
      { ...request, distance_tolerance_ratio: 0 },
      "GREEN",
      1,
    );
    expect(Math.abs(course.summary.distance_m - 5000)).toBeLessThan(10);
  });
  it("열린 경로와 불일치하는 표시 거리를 거부한다", () => {
    const course = makeMockCourse(request, "PACE");
    expect(
      courseSchema.safeParse({
        ...course,
        geometry: {
          ...course.geometry,
          coordinates: course.geometry.coordinates.slice(0, -1),
        },
      }).success,
    ).toBe(false);
    expect(
      courseSchema.safeParse({
        ...course,
        summary: { ...course.summary, distance_m: 100 },
      }).success,
    ).toBe(false);
  });
  it("미측정과 측정된 0을 구분하며 음수 시설 수를 거부한다", () => {
    const course = makeMockCourse(request, "PACE");
    expect(
      courseSchema.parse({
        ...course,
        summary: { ...course.summary, light_count: null, signal_count: 0 },
      }).summary.light_count,
    ).toBeNull();
    expect(
      courseSchema.safeParse({
        ...course,
        summary: { ...course.summary, signal_count: -1 },
      }).success,
    ).toBe(false);
  });
  it("중복 edge_id와 같은 node의 서로 다른 좌표를 거부한다", () => {
    const network = JSON.parse(
      readFileSync("examples/data/roads.geojson", "utf8"),
    );
    const duplicate = structuredClone(network);
    duplicate.features.push(duplicate.features[0]);
    expect(roadNetworkSchema.safeParse(duplicate).success).toBe(false);
    const disconnected = structuredClone(network);
    disconnected.features[1].geometry.coordinates[0][0] += 0.0005;
    expect(roadNetworkSchema.safeParse(disconnected).success).toBe(false);
  });
  it("경위도 범위와 지원하지 않는 목적을 거부한다", () => {
    expect(
      recommendationRequestSchema.safeParse({ ...request, start: [200, 37] })
        .success,
    ).toBe(false);
    expect(
      recommendationRequestSchema.safeParse({ ...request, purpose: "FASTEST" })
        .success,
    ).toBe(false);
  });
});

describe("Straight 출발·목적지 계약", () => {
  const straight = recommendationRequestSchema.parse({
    ...request,
    route_type: "straight",
    end: STARTS[1]!.coordinate,
    target_distance_m: null,
  });
  it.each(["PACE", "POWER", "NIGHT", "GREEN"] as const)(
    "%s 후보 세 개가 선택한 두 장소를 정확히 잇는다",
    (purpose) => {
      for (const start of STARTS)
        for (const end of STARTS.filter((place) => place.id !== start.id)) {
          const courses = [0, 1, 2].map((rank) =>
            makeMockCourse(
              {
                ...straight,
                route_type: "straight",
                target_distance_m: null,
                start: start.coordinate,
                end: end.coordinate,
              },
              purpose,
              rank,
            ),
          );
          for (const course of courses) {
            expect(course.route_type).toBe("straight");
            expect(course.geometry.coordinates[0]).toEqual(start.coordinate);
            expect(course.geometry.coordinates.at(-1)).toEqual(end.coordinate);
            expect(course.end_label).toBe(end.label);
            expect(
              Math.abs(
                lineDistance(course.geometry.coordinates) -
                  course.summary.distance_m,
              ),
            ).toBeLessThan(1);
          }
          expect(
            new Set(courses.map((course) => JSON.stringify(course.geometry)))
              .size,
          ).toBe(3);
        }
    },
  );
  it("목적지 누락·동일 장소·숫자 목표 거리를 거부한다", () => {
    expect(
      recommendationRequestSchema.safeParse({ ...straight, end: undefined })
        .success,
    ).toBe(false);
    expect(
      recommendationRequestSchema.safeParse({
        ...straight,
        end: straight.start,
      }).success,
    ).toBe(false);
    expect(
      recommendationRequestSchema.safeParse({
        ...straight,
        target_distance_m: 5000,
      }).success,
    ).toBe(false);
  });
  it("목적지와 끝점이 다른 코스와 회귀 코스를 Straight로 표시하면 거부한다", () => {
    const course = makeMockCourse(straight, "PACE");
    expect(
      courseSchema.safeParse({ ...course, end: STARTS[2]!.coordinate }).success,
    ).toBe(false);
    expect(
      courseSchema.safeParse({ ...course, end_label: undefined }).success,
    ).toBe(false);
    expect(
      courseSchema.safeParse({
        ...makeMockCourse(request, "PACE"),
        route_type: "straight",
        end: straight.start,
        end_label: "출발지",
      }).success,
    ).toBe(false);
  });
  it("기존 응답에 방식 필드가 없으면 Loop로 호환한다", () => {
    expect(
      courseSchema.parse({
        ...makeMockCourse(request, "PACE"),
        route_type: undefined,
      }).route_type,
    ).toBe("loop");
  });
});

it("NIGHT는 야간 요청만 허용하고 가로등 근접 비율은 0과 미확인을 구분한다", () => {
  expect(
    recommendationRequestSchema.safeParse({ ...request, purpose: "NIGHT" })
      .success,
  ).toBe(false);
  expect(
    recommendationRequestSchema.safeParse({
      ...request,
      purpose: "NIGHT",
      time_of_day: "night",
    }).success,
  ).toBe(true);
  const course = makeMockCourse(request, "PACE");
  for (const value of [0, 1, null, undefined]) {
    expect(
      courseSchema.parse({
        ...course,
        summary: { ...course.summary, light_proximity_ratio: value },
      }).summary.light_proximity_ratio,
    ).toBe(value);
  }
  for (const value of [-0.01, 1.01]) {
    expect(
      courseSchema.safeParse({
        ...course,
        summary: { ...course.summary, light_proximity_ratio: value },
      }).success,
    ).toBe(false);
  }
});
