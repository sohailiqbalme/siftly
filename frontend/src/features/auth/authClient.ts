import type { components } from "@siftly/api-types";
import { normalizeLanguage } from "@siftly/i18n";

export type UserProfile = components["schemas"]["User"];
export type AuthMessage = components["schemas"]["AuthMessageResponse"];

// Single frontend source for the minimum password length. It mirrors the
// backend provisional policy (config/rate_limits.yaml password_policy,
// TODO(supervisor)); every auth form reads this value, never a literal.
export const MIN_PASSWORD_LENGTH = 8;

export interface ApiErrorShape {
  error: string;
  message: string;
  message_ur?: string;
  request_id?: string;
}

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

async function requestJson<T>(path: string, init: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(init.headers ?? {}),
    },
  });
  const body = (await parseJsonBody(response)) as T | ApiErrorShape;
  if (!response.ok) {
    throw new AuthApiError(body as ApiErrorShape);
  }
  return body as T;
}

export async function fetchCurrentUser(): Promise<UserProfile | null> {
  const response = await fetch("/api/v1/auth/me", {
    method: "GET",
    credentials: "include",
  });
  if (response.status === 401) {
    return null;
  }
  const body = (await parseJsonBody(response)) as { user: UserProfile } | ApiErrorShape;
  if (!response.ok) {
    throw new AuthApiError(body as ApiErrorShape);
  }
  return (body as { user: UserProfile }).user;
}

export async function registerAccount(input: {
  name: string;
  email: string;
  password: string;
}): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/register", {
    method: "POST",
    body: JSON.stringify(input),
  });
  return res.user;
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

export async function logoutAccount(): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/logout", {
    method: "POST",
  });
}

export async function updateOwnProfile(input: {
  name?: string;
  bio?: string;
  language_preference?: "en" | "ur";
}): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/me", {
    method: "PATCH",
    body: JSON.stringify(input),
  });
  return res.user;
}

export async function changeOwnPassword(input: {
  old_password: string;
  new_password: string;
}): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/password/change", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function requestPasswordReset(email: string): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/password/reset-request", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function confirmPasswordReset(input: {
  token: string;
  new_password: string;
}): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/password/reset-confirm", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export async function verifyEmailToken(token: string): Promise<UserProfile> {
  const res = await requestJson<{ user: UserProfile }>("/api/v1/auth/verify-email", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
  return res.user;
}

export async function deleteOwnAccount(confirm: boolean): Promise<AuthMessage> {
  return requestJson<AuthMessage>("/api/v1/auth/me", {
    method: "DELETE",
    body: JSON.stringify({ confirm }),
  });
}
