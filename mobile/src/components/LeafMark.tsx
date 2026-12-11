import { StyleSheet, View } from "react-native";
import { useTheme } from "../theme/ThemeContext";

/** Leaf sprig brand mark (brief section 4), drawn with plain views like
 * the neutral icons: a stem with three leaves. Gold on forest in the
 * header/tab chrome, olive on cream elsewhere. Decorative only. */
export function LeafMark({ color, size = 28 }: { color?: string; size?: number }) {
  const { palette } = useTheme();
  const stroke = color ?? palette.olive;
  const styles = StyleSheet.create({
    container: { alignItems: "center", height: size, justifyContent: "center", width: size },
    leaf: {
      borderColor: stroke,
      borderRadius: size / 3,
      borderWidth: 1.6,
      height: size / 2.6,
      position: "absolute",
      width: size / 2.2,
    },
    leafLeft: { left: size * 0.08, top: size * 0.12, transform: [{ rotate: "-38deg" }] },
    leafLower: { left: size * 0.1, top: size * 0.52, transform: [{ rotate: "-38deg" }] },
    leafRight: { right: size * 0.08, top: size * 0.32, transform: [{ rotate: "38deg" }] },
    stem: { backgroundColor: stroke, height: size * 0.86, width: 1.6 },
  });
  return (
    <View accessible={false} style={styles.container}>
      <View style={styles.stem} />
      <View style={[styles.leaf, styles.leafLeft]} />
      <View style={[styles.leaf, styles.leafRight]} />
      <View style={[styles.leaf, styles.leafLower]} />
    </View>
  );
}
