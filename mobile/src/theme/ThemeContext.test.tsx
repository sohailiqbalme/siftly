import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test } from "vitest";
import { Pressable } from "react-native";
import { ThemeProvider, useTheme } from "./ThemeContext";
import { ThemedText } from "./ThemedText";
import { themes } from "./tokens";

function Probe() {
  const { mode, palette, toggleMode } = useTheme();
  return (
    <>
      <ThemedText>{`${mode}:${palette.background}`}</ThemedText>
      <Pressable accessibilityRole="button" accessibilityLabel="toggle" onPress={toggleMode} />
    </>
  );
}

describe("ThemeProvider", () => {
  afterEach(cleanup);

  test("defaults to light cream and toggles to dark forest", () => {
    render(
      <ThemeProvider>
        <Probe />
      </ThemeProvider>,
    );
    expect(screen.getByText(`light:${themes.light.background}`)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "toggle" }));
    expect(screen.getByText(`dark:${themes.dark.background}`)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "toggle" }));
    expect(screen.getByText(`light:${themes.light.background}`)).toBeDefined();
  });

  test("screens render in light without a provider (test default)", () => {
    render(<Probe />);
    expect(screen.getByText(`light:${themes.light.background}`)).toBeDefined();
  });
});
