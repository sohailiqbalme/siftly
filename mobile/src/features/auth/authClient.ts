import type { components } from "@siftly/api-types";
import { normalizeLanguage } from "@siftly/i18n";
import { API_BASE_URL } from "../../api/apiClient";

export type UserProfile = components["schemas"]["User"];

export interface ApiErrorShape {
  error: string;
  message: string;
  message_ur?: string;
  request_id?: string;
}

/** Auth errors on mobile, following the web auth client shape.
 * Sign-in plus password reset / email verification (slice-4 parity);
 * register and profile editing stay web-only for now (D56). */
export class AuthApiError extends Error {
  readonly code: string;
  readonly messageUr: string;
  readonly requestId: string;

  constructor(payload: ApiErrorShape) {
    super(payload.message);
    this.code = payload.error;
    this.messageUr = payload.message_ur ?? payload.message;
    this.requestId = payload.request_id ?? "-";
  }

  localizedMessage(language: string | undefined): string {
    return normalizeLanguage(language) === "ur" && this.messageUr ? this.messageUr : this.message;
  }
}

async function parseJsonBody(response: Response): Promise<unknown> {
  try {
    return (await response.json()) as unknown;
  } catch {
    throw new AuthApiError({
      error: "invalid_response",
      message: "The server returned a response that could not be read.",
      message_ur: "سرور کا جواب پڑھا نہیں جا سکا۔",
    });
  }
}

const NETWORK_ERROR: ApiErrorShape = {
  error: "network_error",
  message: "The server could not be reached. Please try again.",
  message_ur: "سرور تک نہیں پہنچ سکا۔ براہ کرم دوبارہ کوشش کریں۔",
};

// Every outside call has a timeout (FR-24.6), matching apiClient's 30s.
const REQUEST_TIMEOUT_MS = 30_000;

async function requestJson<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...(init.headers ?? {}),
      },
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  } catch {
    throw new AuthApiError(NETWORK_ERROR);
  }
  const body = (await parseJsonBody(response)) as T | ApiErrorShape;
  if (!response.ok) {
    throw new AuthApiError(body as ApiErrorShape);
  }
  return body as T;
}

export async function fetchCurrentUser(): Promise<UserProfile | null> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
      method: "GET",
      credentials: "include",
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  } catch {
    throw new AuthApiError(NETWORK_ERROR);
  }
  if (response.status === 401) {
    return null;
  }
  const body = (await parseJsonBody(response)) as { user: UserProfile } | ApiErrorShape;
  if (!response.ok) {
    throw new AuthApiError(body as ApiErrorShape);
  }
  return (body as { user: UserProfile }).user;
}

export async function loginAccount(input: {
  email: string;
  password: string;
}): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify(input),
  });
  return res.user;
}

export interface AuthMessage {
  message: string;
  message_ur?: string;
}

/** Sign out: invalidate the session server-side and clear the cookie. */
export async function logoutAccount(): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/logout", {
    method: "POST",
  });
}

/** Request a password-reset link; identical response for unknown
 * emails, so account existence is never leaked (FR-19.5). */
export async function requestPasswordReset(email: string): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/password/reset-request", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

/** Confirm a single-use reset token and set a new password. */
export async function confirmPasswordReset(input: {
  token: string;
  new_password: string;
}): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/password/reset-confirm", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

/** Verify an email address with its single-use token (FR-19.11).
 * Verification does not sign the user in by itself. */
export async function verifyEmailToken(token: string): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/verify-email", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
  return res.user;
}
