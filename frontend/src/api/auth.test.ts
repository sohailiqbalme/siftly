import { afterEach, describe, expect, test, vi } from "vitest";
import { ApiError, changeOwnPassword, fetchCurrentUser, type ApiErrorShape } from "./client";

const sampleUser = {
  id: "u-1",
  name: "Sohail Iqbal",
  email: "sohail@example.com",
  role: "User",
  bio: "",
  language_preference: "en",
  email_verified: true,
  is_active: true,
  created_at: "2026-12-06T00:00:00Z",
};

describe("ApiError (auth)", () => {
  test("falls back to the English message when message_ur is missing", () => {
    const err = new ApiError(
      {
        error: "invalid_credentials",
        message: "Invalid email or password.",
      },
      401,
    );
    expect(err.messageUr).toBe("Invalid email or password.");
    expect(err.localizedMessage("ur")).toBe("Invalid email or password.");
    expect(err.localizedMessage("en")).toBe("Invalid email or password.");
    expect(err.localizedMessage(undefined)).toBe("Invalid email or password.");
  });

  test("falls back to '-' when request_id is missing", () => {
    const err = new ApiError({ error: "not_found", message: "Not found." }, 404);
    expect(err.requestId).toBe("-");
    expect(err.code).toBe("not_found");
  });

  test("uses the Urdu message in Urdu mode and keeps the request id when present", () => {
    const err = new ApiError(
      {
        error: "invalid_credentials",
        message: "Invalid email or password.",
        message_ur: "ای میل یا پاس ورڈ درست نہیں ہے۔",
        request_id: "req-9",
      },
      401,
    );
    expect(err.localizedMessage("ur")).toBe("ای میل یا پاس ورڈ درست نہیں ہے۔");
    expect(err.localizedMessage("en")).toBe("Invalid email or password.");
    expect(err.requestId).toBe("req-9");
  });
});

describe("fetchCurrentUser", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test("returns null on 401 without reading the body", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ error: "unauthorized", message: "Login required" }), {
        status: 401,
      }),
    );
    await expect(fetchCurrentUser()).resolves.toBeNull();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/auth/me",
      expect.objectContaining({ method: "GET" }),
    );
  });

  test("returns the user on 200", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ user: sampleUser }), { status: 200 }),
    );
    await expect(fetchCurrentUser()).resolves.toEqual(sampleUser);
  });

  test("throws ApiError on a non-401 error, keeping code, message and request id", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: "internal_error",
          message: "Something went wrong.",
          message_ur: "کچھ غلط ہو گیا۔",
          request_id: "req-500",
        } satisfies ApiErrorShape),
        { status: 500 },
      ),
    );
    const caught = await fetchCurrentUser().catch((err: unknown) => err);
    expect(caught).toBeInstanceOf(ApiError);
    const err = caught as ApiError;
    expect(err.code).toBe("internal_error");
    expect(err.message).toBe("Something went wrong.");
    expect(err.localizedMessage("ur")).toBe("کچھ غلط ہو گیا۔");
    expect(err.requestId).toBe("req-500");
  });
});

describe("requestJson error path", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test("changeOwnPassword throws ApiError with the fallback request id when the payload omits it", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          error: "invalid_credentials",
          message: "Current password is wrong.",
        } satisfies ApiErrorShape),
        { status: 401 },
      ),
    );
    const caught = await changeOwnPassword({
      old_password: "WrongOld1",
      new_password: "NewStrong1",
    }).catch((err: unknown) => err);
    expect(caught).toBeInstanceOf(ApiError);
    expect((caught as ApiError).requestId).toBe("-");
    expect((caught as ApiError).localizedMessage("ur")).toBe("Current password is wrong.");
  });
});

describe("admin user functions", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  test("adminListUsers reads the real admin endpoint", async () => {
    const { adminListUsers } = await import("./client");
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(JSON.stringify({ users: [sampleUser] }), { status: 200 }));
    await expect(adminListUsers()).resolves.toEqual([sampleUser]);
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/auth/users?limit=50&offset=0",
      expect.objectContaining({ method: "GET", credentials: "include" }),
    );
  });

  test("adminDisableUser posts to the real disable endpoint", async () => {
    const { adminDisableUser } = await import("./client");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ user: { ...sampleUser, is_active: false } }), {
        status: 200,
      }),
    );
    await expect(adminDisableUser("u-1")).resolves.toMatchObject({ is_active: false });
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/auth/users/u-1/disable",
      expect.objectContaining({ method: "POST", credentials: "include" }),
    );
  });
});
