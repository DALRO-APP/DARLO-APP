import { View } from "react-native";
import { T } from "./ui";
import {
  explainEnvironmentPenalty,
  formatEnvironmentPenalty,
} from "../domain/presentation";
import type { Purpose } from "../domain/contracts";

export function EnvironmentPenalty({
  value,
  purpose,
}: {
  value: number | null;
  purpose: Purpose;
}) {
  return (
    <View style={{ gap: 4 }}>
      <T accent style={{ fontSize: 14, fontWeight: "700" }}>
        환경 패널티 {formatEnvironmentPenalty(value)}
      </T>
      <T muted style={{ fontSize: 12, lineHeight: 18 }}>
        {explainEnvironmentPenalty(value, purpose)}
      </T>
    </View>
  );
}
