import { StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";
import { ThemedText as Text } from "../theme/ThemedText";
import { useTheme } from "../theme/ThemeContext";
import { RetryButton } from "./RetryButton";

/** A failed load, said plainly, with the way to try again (FR-24).
 * The message is already localised by the screen; a failure that is
 * not an ApiError arrives here as the generic localised message, so
 * nothing fails silently. */
export function ErrorWithRetry({
  message,
  onRetry,
  retryDisabled = false,
}: {
  message: string;
  onRetry: () => void;
  retryDisabled?: boolean;
}) {
  const { palette } = useTheme();
  const { t } = useTranslation();
  const styles = StyleSheet.create({
    error: { color: palette.error, fontSize: 14, fontWeight: "bold", marginTop: 8 },
  });
  return (
    <View>
      <Text accessibilityLiveRegion="assertive" style={styles.error}>
        {message || t("auth.genericError")}
      </Text>
      <RetryButton onPress={onRetry} disabled={retryDisabled} />
    </View>
  );
}
