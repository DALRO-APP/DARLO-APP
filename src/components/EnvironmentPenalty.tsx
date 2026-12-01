import { T } from "./ui";
import { formatEnvironmentPenalty } from "../domain/presentation";

export function EnvironmentPenalty({ value }: { value: number | null }) {
  return (
    <T accent style={{ fontSize: 14, fontWeight: "700" }}>
      환경 패널티 {formatEnvironmentPenalty(value)}
    </T>
  );
}
