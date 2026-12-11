import { createContext, useContext, useMemo, useState, type ReactNode } from "react";
import { Platform } from "react-native";
import { fontCandidates, themes, type ThemeMode, type ThemePalette } from "./tokens";

export interface ThemeFonts {
  display: string;
  body: string;
  mono: string;
}

export interface Theme {
  mode: ThemeMode;
  palette: ThemePalette;
  fonts: ThemeFonts;
  toggleMode: () => void;
  setMode: (mode: ThemeMode) => void;
}

function pickFont(candidates: { ios: string; android: string; default: string }): string {
  return Platform.select(candidates) ?? candidates.default;
}

const fonts: ThemeFonts = {
  display: pickFont(fontCandidates.display),
  body: pickFont(fontCandidates.body),
  mono: pickFont(fontCandidates.mono),
};

// Light cream is the default (v6), matching the web. The mode lives in
// memory for the session only: no storage dependency is bundled yet, and
// tokens/credentials are never written to device storage (standing rule).
// Persisting the theme choice is a phase-two item (tasks.md T15 note).
const ThemeContext = createContext<Theme>({
  mode: "light",
  palette: themes.light,
  fonts,
  toggleMode: () => undefined,
  setMode: () => undefined,
});

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [mode, setMode] = useState<ThemeMode>("light");
  const value = useMemo<Theme>(
    () => ({
      mode,
      palette: themes[mode],
      fonts,
      toggleMode: () => setMode((current) => (current === "light" ? "dark" : "light")),
      setMode,
    }),
    [mode],
  );
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): Theme {
  return useContext(ThemeContext);
}
