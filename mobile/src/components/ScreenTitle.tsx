import { StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../theme/ThemedText";
import { useTheme } from "../theme/ThemeContext";

/** Serif screen title with the rationed gold rule, as on the web pages. */
export function ScreenTitle({ title, subtitle }: { title: string; subtitle?: string }) {
  const { palette, fonts } = useTheme();
  const styles = StyleSheet.create({
    rule: { backgroundColor: palette.gold, height: 2, marginTop: 8, width: 44 },
    subtitle: { color: palette.textMuted, fontSize: 15, marginTop: 8 },
    title: { fontFamily: fonts.display, fontSize: 28, fontWeight: "bold" },
  });
  return (
    <View>
      <Text accessibilityRole="header" style={styles.title}>
        {title}
      </Text>
      <View accessible={false} style={styles.rule} />
      {subtitle ? <Text style={styles.subtitle}>{subtitle}</Text> : null}
    </View>
  );
}
