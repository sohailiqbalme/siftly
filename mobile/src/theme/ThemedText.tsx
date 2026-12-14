import type { ComponentProps } from "react";
import { StyleSheet, Text as RNText } from "react-native";
import { useTranslation } from "react-i18next";
import { useTheme } from "./ThemeContext";

type ThemedTextProps = ComponentProps<typeof RNText>;

/**
 * Text with the v6 body role applied by default (palette text colour +
 * system sans), so plain <Text> stays readable in both themes. Screen
 * styles merge on top and win. Imported as `Text` by the screens.
 *
 * Line height is set here, once, from the screen language: Urdu in
 * Nastaliq needs about 1.9x the font size or the tall strokes clip,
 * English reads well at 1.45x. A screen style that sets its own
 * lineHeight keeps it only when it is at least as roomy.
 */
export function ThemedText({ style, ...rest }: ThemedTextProps) {
  const { palette, fonts } = useTheme();
  const { i18n } = useTranslation(undefined, { useSuspense: false });
  const flat = StyleSheet.flatten(style) as { fontSize?: number; lineHeight?: number } | undefined;
  const fontSize = typeof flat?.fontSize === "number" ? flat.fontSize : 15;
  const wanted = Math.round(fontSize * (i18n?.language === "ur" ? 1.9 : 1.45));
  const lineHeight = Math.max(wanted, flat?.lineHeight ?? 0);
  return (
    <RNText
      {...rest}
      style={StyleSheet.flatten([
        { color: palette.text, fontFamily: fonts.body, fontSize, lineHeight },
        style,
        { lineHeight },
      ])}
    />
  );
}
