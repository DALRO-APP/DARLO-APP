import { beforeEach, describe, expect, it, vi } from "vitest";
import { STARTS } from "../domain/catalog";
import { usePreferences } from "./preferences";
import AsyncStorage from "@react-native-async-storage/async-storage";
vi.mock("@react-native-async-storage/async-storage", () => ({
  default: {
    getItem: vi.fn(async () => null),
    setItem: vi.fn(async () => {}),
    removeItem: vi.fn(async () => {}),
  },
}));
beforeEach(() =>
  usePreferences.setState({
    request: {
      schema_version: "1.0",
      route_type: "loop",
      start: STARTS[0]!.coordinate,
      target_distance_m: 7000,
      purpose: "PACE",
      time_of_day: "day",
      distance_tolerance_ratio: 0.1,
    },
    favorites: ["existing"],
  }),
);
describe("Loop / Straight 조건 전환", () => {
  it("방식 전환 시 사용하지 않는 목적지를 제거하고 즐겨찾기를 보존한다", () => {
    const update = usePreferences.getState().update;
    update({
      route_type: "straight",
      target_distance_m: null,
      end: STARTS[1]!.coordinate,
    });
    expect(usePreferences.getState().request).toMatchObject({
      route_type: "straight",
      target_distance_m: null,
      end: STARTS[1]!.coordinate,
    });
    update({ route_type: "loop", target_distance_m: 5000 });
    expect(usePreferences.getState().request).not.toHaveProperty("end");
    expect(usePreferences.getState().favorites).toEqual(["existing"]);
  });
  it("두 장소를 동시에 바꿀 수 있고 같은 장소로 바꾸면 이전 상태를 보존한다", () => {
    const update = usePreferences.getState().update;
    update({
      route_type: "straight",
      target_distance_m: null,
      end: STARTS[1]!.coordinate,
    });
    update({ start: STARTS[1]!.coordinate, end: STARTS[0]!.coordinate });
    const valid = usePreferences.getState().request;
    expect(() => update({ end: STARTS[1]!.coordinate })).toThrow();
    expect(usePreferences.getState().request).toEqual(valid);
  });
});

describe("PACE·POWER 베타 선택", () => {
  it("POWER 선택을 보존하고 미지원 목적은 PACE로 전환한다", () => {
    usePreferences.getState().update({ purpose: "POWER" });
    usePreferences.getState().update({ target_distance_m: 5000 });
    expect(usePreferences.getState().request.purpose).toBe("POWER");
    for (const purpose of ["GREEN"] as const) {
      usePreferences.getState().update({ purpose });
      expect(usePreferences.getState().request.purpose).toBe("PACE");
    }
  });
  it("저장된 POWER의 야간 선택을 주간으로 정리하고 조건·즐겨찾기를 복원한다", async () => {
    const request = {
      ...usePreferences.getState().request,
      purpose: "POWER",
      time_of_day: "night",
    };
    vi.mocked(AsyncStorage.getItem).mockResolvedValueOnce(
      JSON.stringify({
        state: { request, favorites: ["saved-power-course"] },
        version: 0,
      }),
    );
    await usePreferences.persist.rehydrate();
    expect(usePreferences.getState().request).toEqual({
      ...request,
      time_of_day: "day",
    });
    expect(usePreferences.getState().favorites).toEqual(["saved-power-course"]);
  });
  it("저장된 NIGHT 조건·시간대·즐겨찾기를 복원한다", async () => {
    const request = {
      ...usePreferences.getState().request,
      purpose: "NIGHT",
      time_of_day: "night",
    };
    vi.mocked(AsyncStorage.getItem).mockResolvedValueOnce(
      JSON.stringify({
        state: { request, favorites: ["saved-night-course"] },
        version: 0,
      }),
    );
    await usePreferences.persist.rehydrate();
    expect(usePreferences.getState().request).toEqual({
      ...request,
      purpose: "NIGHT",
    });
    expect(usePreferences.getState().favorites).toEqual(["saved-night-course"]);
  });
});

it("NIGHT 선택과 시간대 변경·설정 복원에서도 야간을 유지한다", () => {
  usePreferences.getState().update({ purpose: "NIGHT", time_of_day: "day" });
  expect(usePreferences.getState().request).toMatchObject({
    purpose: "NIGHT",
    time_of_day: "night",
  });
  usePreferences.getState().update({ time_of_day: "day" });
  expect(usePreferences.getState().request.time_of_day).toBe("night");
});

it("NIGHT에서 다른 목적으로 바꾸면 주간으로 전환하고 숨은 야간 선택을 남기지 않는다", () => {
  for (const purpose of ["PACE", "POWER", "GREEN"] as const) {
    usePreferences.getState().update({ purpose: "NIGHT" });
    usePreferences.getState().update({ purpose, time_of_day: "night" });
    expect(usePreferences.getState().request).toMatchObject({
      purpose: purpose === "GREEN" ? "PACE" : purpose,
      time_of_day: "day",
    });
  }
});
