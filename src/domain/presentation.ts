import {
  haversine,
  type Course,
  type Purpose,
  type RecommendationRequest,
} from "./contracts";
import { STARTS } from "./catalog";

export function formatEnvironmentPenalty(
  value: number | null | undefined,
): string {
  // 이전에 저장한 모의 기록은 새 필드가 없어도 결과 화면을 열 수 있다.
  return value == null ? "미확인" : value.toFixed(3);
}

export function explainEnvironmentPenalty(
  value: number | null | undefined,
  purpose: Purpose,
): string {
  if (value == null) return "비교할 환경 정보가 없어요.";
  const preference = {
    PACE: "페이스 유지",
    POWER: "경사 선호",
    NIGHT: "가로등 근접",
    GREEN: "녹지 선호",
  }[purpose];
  // 0~1 범위를 세 구간으로 나눈 화면 설명이다. 실제 주행 난이도 등급이 아니다.
  if (value < 1 / 3) return `${preference} 조건에 잘 맞아요.`;
  if (value < 2 / 3) return `${preference} 조건을 어느 정도 만족해요.`;
  return `${preference} 조건과는 거리가 있는 편이에요.`;
}

// 조건에 저장한 장소 이름. 이전 버전 저장값처럼 이름이 없으면 시연 장소 좌표로 찾는다.
export function placeLabel(
  request: RecommendationRequest,
  field: "start" | "end",
): string {
  const label =
    field === "start"
      ? request.start_label
      : request.route_type === "straight"
        ? request.end_label
        : undefined;
  const position =
    field === "start"
      ? request.start
      : request.route_type === "straight"
        ? request.end
        : null;
  return (
    label ??
    (position &&
      STARTS.find((s) => haversine(s.coordinate, position) < 1)?.label) ??
    (field === "start" ? "선택한 출발지" : "선택한 목적지")
  );
}

// 코스 환경 설명이며 주행 분석 또는 안전 판정이 아닙니다.
export function courseExplanation(course: Course): string {
  // 실제 추천은 서버가 계산한 근거를 그대로 보여주고 고정 문구로 단정하지 않는다.
  const evidence = course.reasons.filter(
    (r) =>
      r.code === "signals" ||
      r.code === "flat" ||
      r.code === "hill" ||
      r.code === "lighting",
  );
  if (!course.is_mock && evidence.length)
    return (
      course.purpose === "NIGHT"
        ? evidence.filter((r) => r.code === "lighting")
        : evidence
    )
      .map((r) => r.description)
      .join(" · ");
  switch (course.purpose) {
    case "PACE":
      return "경사가 완만하고 신호가 적어 리듬을 유지하기 좋아요.";
    case "POWER":
      return "오르막 구간을 포함해 운동 강도를 높이는 코스예요.";
    case "NIGHT":
      return "조명 정보가 많은 구간을 중심으로 구성한 코스예요.";
    case "GREEN":
      return course.summary.green_ratio === null
        ? "공원과 녹지 주변을 달리는 코스예요."
        : `코스의 ${Math.round(course.summary.green_ratio * 100)}%가 녹지 인접 구간이에요.`;
  }
}

export function parseDistanceKm(input: string): number | null {
  const value = input.trim();
  if (!/^\d+(?:\.\d{1,3})?$/.test(value)) return null;
  const metres = Math.round(Number(value) * 1000);
  return metres >= 1000 && metres <= 20000 ? metres : null;
}
