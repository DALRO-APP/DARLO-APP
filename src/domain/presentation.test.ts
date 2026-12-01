import { describe, expect, it } from "vitest";
import {
  parseDistanceKm,
  courseExplanation,
  placeLabel,
  formatEnvironmentPenalty,
  explainEnvironmentPenalty,
} from "./presentation";
import { makeMockCourse } from "../data/mock";
import { STARTS } from "./catalog";

describe("환경 패널티 한 줄 설명", () => {
  it.each([
    [0, "페이스 유지 조건에 잘 맞아요."],
    [1 / 3 - 0.0001, "페이스 유지 조건에 잘 맞아요."],
    [1 / 3, "페이스 유지 조건을 어느 정도 만족해요."],
    [2 / 3 - 0.0001, "페이스 유지 조건을 어느 정도 만족해요."],
    [2 / 3, null],
    [1, null],
  ])("%s의 구간을 반전하지 않고 설명한다", (value, expected) => {
    expect(explainEnvironmentPenalty(value, "PACE")).toBe(expected);
  });

  it.each(["PACE", "POWER", "NIGHT", "GREEN"] as const)(
    "%s의 높은 수치를 부적합 문구로 단정하지 않는다",
    (purpose) => {
      expect(explainEnvironmentPenalty(0.8, purpose)).toBeNull();
    },
  );

  it("목적마다 다른 선호를 설명하고 미측정을 낮은 패널티로 해석하지 않는다", () => {
    expect(explainEnvironmentPenalty(0.1, "POWER")).toBe(
      "경사 선호 조건에 잘 맞아요.",
    );
    expect(explainEnvironmentPenalty(0.1, "NIGHT")).toBe(
      "가로등 근접 조건에 잘 맞아요.",
    );
    expect(explainEnvironmentPenalty(0.5, "GREEN")).toBe(
      "녹지 선호 조건을 어느 정도 만족해요.",
    );
    expect(explainEnvironmentPenalty(null, "PACE")).toBe(
      "비교할 환경 정보가 없어요.",
    );
    expect(explainEnvironmentPenalty(undefined, "POWER")).toBe(
      "비교할 환경 정보가 없어요.",
    );
  });
});

describe("직접 입력 거리", () => {
  it("패널티를 반전하지 않고 표시하며 0과 미확인을 구분한다", () => {
    expect(formatEnvironmentPenalty(0)).toBe("0.000");
    expect(formatEnvironmentPenalty(0.047123)).toBe("0.047");
    expect(formatEnvironmentPenalty(1)).toBe("1.000");
    expect(formatEnvironmentPenalty(null)).toBe("미확인");
    expect(formatEnvironmentPenalty(undefined)).toBe("미확인");
  });
  it.each([
    ["1", 1000],
    ["20", 20000],
    ["7.125", 7125],
    [" 8 ", 8000],
  ])("%s km를 m로 바꾼다", (input, expected) =>
    expect(parseDistanceKm(input)).toBe(expected),
  );
  it.each([
    "",
    "0",
    "0.999",
    "20.001",
    "-3",
    "abc",
    "5km",
    "1e1",
    "7.1234",
    "1,5",
  ])("잘못된 입력 %s를 거부한다", (input) =>
    expect(parseDistanceKm(input)).toBeNull(),
  );
  it("미측정 녹지 비율을 0으로 표시하지 않는다", () => {
    const course = makeMockCourse(
      {
        schema_version: "1.0",
        start: STARTS[0]!.coordinate,
        target_distance_m: 5000,
        purpose: "GREEN",
        time_of_day: "day",
        route_type: "loop",
        distance_tolerance_ratio: 0.1,
      },
      "GREEN",
    );
    course.summary.green_ratio = null;
    expect(courseExplanation(course)).not.toContain("0%");
    course.summary.green_ratio = 0;
    expect(courseExplanation(course)).toContain("0%");
  });
  it("실제 추천은 고정 문구 대신 서버 근거를 보여준다", () => {
    const course = makeMockCourse(
      {
        schema_version: "1.0",
        start: STARTS[0]!.coordinate,
        target_distance_m: 5000,
        purpose: "PACE",
        time_of_day: "day",
        route_type: "loop",
        distance_tolerance_ratio: 0.1,
      },
      "PACE",
    );
    expect(courseExplanation(course)).toContain("신호가 적어");
    course.is_mock = false;
    course.reasons = [
      {
        code: "signals",
        title: "멈춤 요인 정보 반영",
        description: "신호 부착대·횡단보도 km당 9.1곳 (용산구 도로 평균 5.1곳)",
      },
      { code: "loop", title: "출발지로 돌아오기", description: "제자리로" },
    ];
    expect(courseExplanation(course)).toBe(
      "신호 부착대·횡단보도 km당 9.1곳 (용산구 도로 평균 5.1곳)",
    );
    course.purpose = "POWER";
    course.reasons = [
      {
        code: "hill",
        title: "지형 경사 선호",
        description: "실제 오르막 방향·상승고도는 미산출이에요.",
      },
    ];
    expect(courseExplanation(course)).toBe(
      "실제 오르막 방향·상승고도는 미산출이에요.",
    );
  });
});

describe("조건 장소 이름", () => {
  const base = {
    schema_version: "1.0" as const,
    start: STARTS[1]!.coordinate,
    purpose: "PACE" as const,
    time_of_day: "day" as const,
    distance_tolerance_ratio: 0.1,
  };
  it("검색한 이름을 쓰고 이전 저장값은 시연 장소 좌표로 찾는다", () => {
    const loop = {
      ...base,
      route_type: "loop" as const,
      target_distance_m: 5000,
    };
    expect(placeLabel(loop, "start")).toBe("남산 둘레길");
    expect(placeLabel({ ...loop, start_label: "삼각지역" }, "start")).toBe(
      "삼각지역",
    );
    expect(placeLabel({ ...loop, start: [126.97, 37.53] }, "start")).toBe(
      "선택한 출발지",
    );
    const straight = {
      ...base,
      route_type: "straight" as const,
      target_distance_m: null,
      end: [126.9946, 37.5345] as [number, number],
      end_label: "이태원역",
    };
    expect(placeLabel(straight, "end")).toBe("이태원역");
  });
});
