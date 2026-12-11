import type { ComponentProps } from "react";
import { StyleSheet, Text as RNText } from "react-native";
import { useTheme } from "./ThemeContext";

type ThemedTextProps = ComponentProps<typeof RNText>;

/**
 * Text with the v6 body role applied by default (palette text colour +
 * system sans), so plain <Text> stays readable in both themes. Screen
 * styles merge on top and win. Imported as `Text` by the screens.
 */
export function ThemedText({ style, ...rest }: ThemedTextProps) {
  const { palette, fonts } = useTheme();
  return (
    <RNText
      {...rest}
      style={StyleSheet.flatten([{ color: palette.text, fontFamily: fonts.body }, style])}
    />
  );
}
