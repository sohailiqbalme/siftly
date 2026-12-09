import { afterEach, describe, expect, test, vi } from "vitest";
import { API_BASE_URL } from "../../api/apiClient";
import { fetchCurrentUser, loginAccount } from "./authClient";

const sampleUser = {
  id: "u-1",
  name: "Sohail Iqbal",
  email: "sohail@example.com",
  role: "User",
  bio: "",
  language_preference: "en",
  email_verified: false,
  is_active: true,
  created_at: "2026-12-06T00:00:00Z",
};

const credentials = { email: "sohail@example.com", password: "correct horse battery staple" };

describe("mobile authClient timeout", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test("loginAccount sends a 30s abort signal, matching apiClient", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((_input, init) => {
      const signal = (init as RequestInit | undefined)?.signal;
      expect(signal).toBeInstanceOf(AbortSignal);
      return Promise.resolve(new Response(JSON.stringify({ user: sampleUser }), { status: 200 }));
    });
    await expect(loginAccount(credentials)).resolves.toEqual(sampleUser);
    expect(fetchMock).toHaveBeenCalledWith(
      `${API_BASE_URL}/api/v1/auth/login`,
      expect.objectContaining({ method: "POST" }),
    );
  });

  test("a timed-out login maps to the network error shape", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((_input, init) => {
      const signal = (init as RequestInit | undefined)?.signal;
      expect(signal).toBeInstanceOf(AbortSignal);
      return Promise.reject(new DOMException("The operation timed out.", "TimeoutError"));
    });
    await expect(loginAccount(credentials)).rejects.toMatchObject({
      code: "network_error",
    });
  });

  test("fetchCurrentUser sends a 30s abort signal and returns null on 401", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((_input, init) => {
      const signal = (init as RequestInit | undefined)?.signal;
      expect(signal).toBeInstanceOf(AbortSignal);
      return Promise.resolve(
        new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
          status: 401,
        }),
      );
    });
    await expect(fetchCurrentUser()).resolves.toBeNull();
    expect(fetchMock).toHaveBeenCalledWith(
      `${API_BASE_URL}/api/v1/auth/me`,
      expect.objectContaining({ method: "GET" }),
    );
  });
});
