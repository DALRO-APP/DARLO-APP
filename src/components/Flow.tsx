import { router } from "expo-router";
import { Pressable, View } from "react-native";
import { Icon, T } from "./ui";
import { colors } from "../theme/tokens";
import { isDemo } from "../services/repository";

export function FlowHeader({
  title,
  step,
  back = "/",
}: {
  title: string;
  step?: string;
  back?: "/" | "/explore" | "/recommendations" | "/records" | "/route-type";
}) {
  return (
    <View style={{ flexDirection: "row", alignItems: "center", gap: 12 }}>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel="뒤로"
        onPress={() =>
          router.canGoBack() ? router.back() : router.replace(back)
        }
        style={{ padding: 8 }}
      >
        <Icon name="arrow-back" size={22} />
      </Pressable>
      <T style={{ flex: 1, fontSize: 18, fontWeight: "700" }}>{title}</T>
      {step && (
        <T muted style={{ fontSize: 12 }}>
          {step}
        </T>
      )}
    </View>
  );
}

export function DemoNote({
  running = false,
  mock,
}: {
  running?: boolean;
  /** 표시 중인 코스의 is_mock. 없으면 데이터 모드로 안내한다. */
  mock?: boolean;
}) {
  if (!running && !(mock ?? isDemo)) return null;

  return (
    <T muted style={{ fontSize: 11, lineHeight: 18 }}>
      {running ? "모의 러닝" : "더미 코스 · 시연용"}
    </T>
  );
}

export function Metric({
  value,
  label,
  large = false,
}: {
  value: string;
  label: string;
  large?: boolean;
}) {
  return (
    <View style={{ flex: 1, gap: 6 }}>
      <T
        style={{
          fontSize: large ? 38 : 27,
          fontWeight: "800",
          letterSpacing: -1,
          color: colors.text,
        }}
      >
        {value}
      </T>
      <T muted style={{ fontSize: 12 }}>
        {label}
      </T>
    </View>
  );
}
