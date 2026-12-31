// Mobile deep links (P03-035) and authorised source links (P03-039).
//
// Deep links use the app scheme `siftly://`:
//   siftly://evidence/<companyId>/<reportId>/<figureId>
//   siftly://report/<companyId>
//   siftly://company/<companyId>
//   siftly://market | siftly://docs
// Anything else — other schemes, credentials, token query keys,
// traversal, unknown routes — is rejected, never guessed. Native OS
// registration (Android intent filters / iOS associated domains) and
// on-device proof remain a native-build step; this parser is the
// code-level contract those registrations will feed.
import { Linking } from "react-native";

export type DeepLinkRoute =
  | { view: "evidence"; companyId: string; reportId: string; figureId: string }
  | { view: "report"; companyId: string }
  | { view: "company"; companyId: string }
  | { view: "market" }
  | { view: "docs" };

const ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._:-]*$/;
const TOKEN_KEYS = new Set(["token", "api_key", "apikey", "key", "secret", "password", "auth"]);

function validId(value: string): boolean {
  return ID_PATTERN.test(value) && !value.includes("..");
}

export function parseDeepLink(rawUrl: string): DeepLinkRoute | null {
  let url: URL;
  try {
    url = new URL(rawUrl);
  } catch {
    return null;
  }
  if (url.protocol !== "siftly:") return null;
  if (url.username || url.password) return null;
  for (const key of url.searchParams.keys()) {
    if (TOKEN_KEYS.has(key.toLowerCase())) return null;
  }
  const segments = [url.hostname, ...url.pathname.split("/").filter(Boolean)].map((segment) => {
    try {
      return decodeURIComponent(segment);
    } catch {
      return "";
    }
  });
  const [route, ...rest] = segments;
  if (route === "market" || route === "docs") {
    return rest.length === 0 ? { view: route as "market" | "docs" } : null;
  }
  if (route === "report" || route === "company") {
    return rest.length === 1 && validId(rest[0])
      ? { view: route as "report" | "company", companyId: rest[0] }
      : null;
  }
  if (route === "evidence") {
    return rest.length === 3 && rest.every(validId)
      ? { view: "evidence", companyId: rest[0], reportId: rest[1], figureId: rest[2] }
      : null;
  }
  return null;
}

// Source-document links open only on authorised official hosts over
// https — the same allowlist the web evidence drawer enforces.
const AUTHORIZED_SOURCE_HOSTS = new Set([
  "sec.gov",
  "www.sec.gov",
  "psx.com.pk",
  "www.psx.com.pk",
  "treasury.gov",
  "home.treasury.gov",
  "bls.gov",
  "api.bls.gov",
  "bea.gov",
  "apps.bea.gov",
]);

export function isAuthorizedSourceUrl(rawUrl: string): boolean {
  let url: URL;
  try {
    url = new URL(rawUrl);
  } catch {
    return false;
  }
  if (url.protocol !== "https:") return false;
  if (url.username || url.password) return false;
  for (const key of url.searchParams.keys()) {
    if (TOKEN_KEYS.has(key.toLowerCase())) return false;
  }
  return AUTHORIZED_SOURCE_HOSTS.has(url.hostname.toLowerCase());
}

/** Open a source link only when authorised; returns whether it opened. */
export async function openAuthorizedSource(rawUrl: string): Promise<boolean> {
  if (!isAuthorizedSourceUrl(rawUrl)) return false;
  await Linking.openURL(rawUrl);
  return true;
}
