import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { OnboardingScreen } from "./OnboardingScreen";

const i18n = initI18n();

function Harness({ onFinish }: { onFinish: () => void }) {
  const [watchlist, setWatchlist] = useState<string[]>([]);
  return (
    <OnboardingScreen
      watchlist={watchlist}
      onToggleWatchlist={(ticker) =>
        setWatchlist((prev) =>
          prev.includes(ticker) ? prev.filter((held) => held !== ticker) : [...prev, ticker],
        )
      }
      onFinish={onFinish}
    />
  );
}

describe("OnboardingScreen", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    window.localStorage.clear();
    await i18n.changeLanguage("en");
  });

  test("three skippable steps record honest device state", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          prototype_test_set: ["TEST"],
          sectors: { "TEST sector": ["TEST"] },
        }),
        { status: 200 },
      ),
    );
    const onFinish = vi.fn();
    render(<Harness onFinish={onFinish} />);
    expect(screen.getByText("Step 1 of 3")).toBeDefined();
    expect(screen.getAllByText(/saved on this device only/).length).toBeGreaterThan(0);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    const pick = await screen.findByRole("button", { name: "TEST" });
    fireEvent.click(pick);
    expect(pick.getAttribute("aria-pressed")).toBe("true");
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    fireEvent.click(screen.getByRole("button", { name: /Student/ }));
    expect(window.localStorage.getItem("siftly-experience")).toBe("student");
    fireEvent.click(screen.getByRole("button", { name: "Finish" }));
    expect(onFinish).toHaveBeenCalled();
    expect(window.localStorage.getItem("siftly-onboarding-done")).toBe("true");
  });

  test("a company-load failure offers Retry and then shows the picks", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockRejectedValueOnce(new Error("network down"))
      .mockRejectedValueOnce(new Error("network down"))
      .mockResolvedValue(
        new Response(
          JSON.stringify({
            prototype_test_set: ["TEST"],
            sectors: { "TEST sector": ["TEST"] },
          }),
          { status: 200 },
        ),
      );
    render(<Harness onFinish={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText(/Candidate companies could not be loaded/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    expect(await screen.findByRole("button", { name: "TEST" })).toBeDefined();
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  test("an empty company list says so instead of a blank step", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ prototype_test_set: [], sectors: {} }), { status: 200 }),
    );
    render(<Harness onFinish={() => undefined} />);
    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText(/No companies to pick yet/)).toBeDefined();
  });

  test("skip finishes immediately", () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ prototype_test_set: [], sectors: {} }), { status: 200 }),
    );
    const onFinish = vi.fn();
    render(<Harness onFinish={onFinish} />);
    fireEvent.click(screen.getByRole("button", { name: "Skip for now" }));
    expect(onFinish).toHaveBeenCalled();
  });
});
