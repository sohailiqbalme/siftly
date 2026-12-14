import { Pressable, StyleSheet } from "react-native";
import { useTranslation } from "react-i18next";
import { ThemedText as Text } from "../theme/ThemedText";
import { useTheme } from "../theme/ThemeContext";

/** Retry control for a failed load (FR-24): re-runs the screen's own
 * load. Disabled while that load is running again, with pressed
 * feedback like the other main buttons. */
export function RetryButton({
  onPress,
  disabled = false,
}: {
  onPress: () => void;
  disabled?: boolean;
}) {
  const { palette } = useTheme();
  const { t } = useTranslation();
  const styles = StyleSheet.create({
    button: {
      alignSelf: "flex-start",
      backgroundColor: palette.softFill,
      borderColor: palette.olive,
      borderRadius: 12,
      borderWidth: 1,
      justifyContent: "center",
      marginTop: 8,
      minHeight: 44,
      paddingHorizontal: 16,
      paddingVertical: 12,
    },
    buttonDisabled: { backgroundColor: palette.beige, borderColor: palette.sage },
    buttonPressed: { opacity: 0.7 },
    buttonText: { fontSize: 16, fontWeight: "600" },
  });
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={t("common.retry")}
      accessibilityState={{ disabled }}
      onPress={onPress}
      disabled={disabled}
      style={({ pressed }: { pressed: boolean }) => [
        styles.button,
        pressed ? styles.buttonPressed : null,
        disabled ? styles.buttonDisabled : null,
      ]}
    >
      <Text style={styles.buttonText}>{t("common.retry")}</Text>
    </Pressable>
  );
}
