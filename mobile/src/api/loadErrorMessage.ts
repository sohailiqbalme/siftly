import { ApiError } from "./apiClient";

/** The plain localised message for a failed load. An ApiError carries
 * its own English/Urdu message; anything else (a thrown non-API
 * failure) becomes the generic localised message instead of being
 * swallowed, so the screen can show it with a Retry (FR-24). */
export function loadErrorMessage(err: unknown, language: string, generic: string): string {
  return err instanceof ApiError ? err.localizedMessage(language) : generic;
}
