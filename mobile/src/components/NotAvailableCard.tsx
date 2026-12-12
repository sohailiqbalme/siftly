import { StyleSheet, View } from "react-native";
import { ThemedText as Text } from "../theme/ThemedText";
import { useTheme } from "../theme/ThemeContext";
import { plainBackendText } from "./formatFigure";

/** Fail-closed section card (v6): a heading plus the plain Not-available
 * note naming the missing source. Never a guessed figure. */
export function NotAvailableCard({ heading, note }: { heading: string; note: string }) {
  const { palette, fonts } = useTheme();
  const styles = StyleSheet.create({
    card: {
      backgroundColor: palette.panel,
      borderColor: palette.border,
      borderRadius: 16,
      borderWidth: 1,
      marginTop: 12,
      padding: 16,
    },
    heading: { fontFamily: fonts.display, fontSize: 18, fontWeight: "bold" },
    note: { color: palette.textMuted, fontSize: 14, marginTop: 6 },
    rule: { backgroundColor: palette.gold, height: 2, marginTop: 8, width: 36 },
  });
  return (
    <View style={styles.card}>
      <Text accessibilityRole="header" style={styles.heading}>
        {heading}
      </Text>
      <View accessible={false} style={styles.rule} />
      <Text style={styles.note}>{plainBackendText(note)}</Text>
    </View>
  );
}
