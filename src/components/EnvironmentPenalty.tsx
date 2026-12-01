import { View } from "react-native";
import { T } from "./ui";
import { formatEnvironmentPenalty } from "../domain/presentation";
import type { Purpose } from "../domain/contracts";

export function EnvironmentPenalty({
  value,
  purpose = "PACE",
}: {
  value: number | null;
  purpose?: Purpose;
}) {
  return (
    <View style={{ gap: 4 }}>
      <T accent style={{ fontSize: 14, fontWeight: "700" }}>
        환경 패널티 {formatEnvironmentPenalty(value)}
      </T>
      <T muted style={{ fontSize: 11, lineHeight: 17 }}>
        {purpose === "POWER"
          ? "0~1 · 낮을수록 경사 선호·신호 부착대 조건에 맞아요"
          : purpose === "NIGHT"
            ? "0~1 · 낮을수록 등록 가로등 근접·경사·정지요인 조건에 맞아요"
            : "0~1 · 낮을수록 멈춤 요인·경사 부담이 적어요"}
      </T>
    </View>
  );
}
