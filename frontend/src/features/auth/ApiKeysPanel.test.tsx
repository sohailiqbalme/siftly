import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, test, vi } from "vitest";
import { initI18n } from "@siftly/shared";
import { ApiKeysPanel } from "./ApiKeysPanel";

const i18n = initI18n();
const key: {
  id: string;
  name: string;
  key_prefix: string;
  created_at: string;
  last_used_at: string | null;
  revoked_at: string | null;
} = {
  id: "k1",
  name: "mine",
  key_prefix: "sk-test",
  created_at: "2027-01-01T00:00:00Z",
  last_used_at: null,
  revoked_at: null,
};

describe("ApiKeysPanel", () => {
  afterEach(async () => {
    cleanup();
    vi.restoreAllMocks();
    await i18n.changeLanguage("en");
  });

  test("lists, creates (shown once) and revokes own keys", async () => {
    let keys = [key];
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url === "/api/v1/auth/api-keys" && init?.method === "POST") {
        keys = [...keys, { ...key, id: "k2", name: "second" }];
        return new Response(
          JSON.stringify({ api_key: "secret-once", key: keys[1], message: "copy" }),
          { status: 201 },
        );
      }
      if (url.startsWith("/api/v1/auth/api-keys/") && init?.method === "DELETE") {
        keys = keys.map((entry) =>
          entry.id === "k1" ? { ...entry, revoked_at: "2027-01-02T00:00:00Z" } : entry,
        );
        return new Response(JSON.stringify({ message: "revoked" }), { status: 200 });
      }
      return new Response(JSON.stringify({ keys }), { status: 200 });
    });
    render(<ApiKeysPanel />);
    expect(await screen.findByText(/mine — Active/)).toBeDefined();
    fireEvent.change(screen.getByLabelText("Key name"), { target: { value: "second" } });
    fireEvent.click(screen.getByRole("button", { name: "Create API key" }));
    expect(await screen.findByText(/secret-once/)).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Revoke mine" }));
    expect(await screen.findByText(/mine — Revoked/)).toBeDefined();
  });
});
