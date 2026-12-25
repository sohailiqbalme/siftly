/** Every v6 view (brief sections 5-8). Routing is hash-based so a view
 * can be linked and refreshed without a server rewrite; the company
 * ticker rides in the hash as #/company/<TICKER>. */
export type View =
  | "landing"
  | "market"
  | "peers"
  | "companies"
  | "company"
  | "assistant"
  | "saved"
  | "learn"
  | "docs"
  | "sources"
  | "search"
  | "settings"
  | "admin"
  | "legal-privacy"
  | "legal-terms"
  | "legal-disclosures"
  | "about"
  | "not-found"
  | "error"
  | "maintenance"
  | "login"
  | "register"
  | "forgot-password"
  | "reset-password"
  | "verify-email"
  | "check-email"
  | "onboarding"
  | "account"
  | "workspace";

export const VIEW_PATHS: Record<View, string> = {
  landing: "/",
  market: "/market",
  peers: "/peers",
  companies: "/companies",
  company: "/company",
  assistant: "/assistant",
  saved: "/saved",
  learn: "/learn",
  docs: "/docs",
  sources: "/sources",
  search: "/search",
  settings: "/settings",
  admin: "/admin",
  "legal-privacy": "/legal/privacy",
  "legal-terms": "/legal/terms",
  "legal-disclosures": "/legal/disclosures",
  about: "/about",
  "not-found": "/not-found",
  error: "/error",
  maintenance: "/maintenance",
  login: "/login",
  register: "/register",
  "forgot-password": "/forgot-password",
  "reset-password": "/reset-password",
  "verify-email": "/verify-email",
  "check-email": "/check-email",
  onboarding: "/onboarding",
  account: "/account",
  workspace: "/workspace",
};

/** Views that need a login (FR-19.9, unchanged from v3): company,
 * assistant, saved and search. Settings/admin/onboarding also need an
 * account by nature. Landing, market, peers, companies, sources, docs,
 * learn, legal and about stay public. */
export const GATED_VIEWS: View[] = [
  "company",
  "assistant",
  "saved",
  "search",
  "settings",
  "admin",
  "onboarding",
];

/** Auth split-screen views: no sidebar, forest panel instead. */
export const AUTH_VIEWS: View[] = [
  "login",
  "register",
  "forgot-password",
  "reset-password",
  "verify-email",
  "check-email",
  "account",
];

export function hashForView(view: View, ticker?: string | null): string {
  if (view === "company" && ticker) {
    return `#/company/${encodeURIComponent(ticker.toUpperCase())}`;
  }
  if (view === "workspace" && ticker) {
    return `#/workspace/${encodeURIComponent(ticker)}`;
  }
  return `#${VIEW_PATHS[view]}`;
}

/** Decode one route segment exactly once. Malformed percent
 * sequences or invalid UTF-8 yield null so the caller can recover
 * with the not-found view instead of throwing during render. */
function decodeSegment(segment: string): string | null {
  try {
    return decodeURIComponent(segment);
  } catch {
    return null;
  }
}

export function parseHash(hash: string): { view: View; ticker: string | null } {
  const rawPath = hash.replace(/^#/, "").split("?")[0] || "/";
  const path = rawPath.length > 1 ? rawPath.replace(/\/+$/, "") || "/" : rawPath;
  const workspaceMatch = /^\/workspace\/([^/]+)$/.exec(path);
  if (workspaceMatch) {
    const slug = decodeSegment(workspaceMatch[1]);
    return slug ? { view: "workspace", ticker: slug } : { view: "not-found", ticker: null };
  }
  const companyMatch = /^\/company\/([^/]+)$/.exec(path);
  if (companyMatch) {
    const ticker = decodeSegment(companyMatch[1]);
    return ticker
      ? { view: "company", ticker: ticker.toUpperCase() }
      : { view: "not-found", ticker: null };
  }
  for (const [view, viewPath] of Object.entries(VIEW_PATHS) as [View, string][]) {
    if (viewPath === path) {
      return { view, ticker: null };
    }
  }
  return { view: "not-found", ticker: null };
}

/** A token arriving in a verify/reset link hash query, e.g.
 * #/verify-email?token=... — read once by the auth screens. */
export function tokenFromHash(hash: string): string {
  const query = hash.split("?")[1] ?? "";
  return new URLSearchParams(query).get("token") ?? "";
}

/** Remove the token value from the visible URL once the auth screen
 * has extracted it into its form field, so it cannot leak through
 * screenshots, copied links, logs or later navigation. Rewrites the
 * current history entry in place (no new entry, no hashchange);
 * other query values are preserved. Reopening the original email
 * link still works if the page is reloaded before submitting. */
export function stripTokenFromUrl(): void {
  const hash = window.location.hash;
  const queryStart = hash.indexOf("?");
  if (queryStart === -1) return;
  const params = new URLSearchParams(hash.slice(queryStart + 1));
  if (!params.has("token")) return;
  params.delete("token");
  const query = params.toString();
  const next = hash.slice(0, queryStart) + (query ? `?${query}` : "");
  window.history.replaceState(window.history.state, "", next);
}

/** Document-title i18n key per view (null: brand name only). */
export const VIEW_TITLE_KEYS: Record<View, string | null> = {
  landing: null,
  market: "nav.market",
  peers: "nav.peers",
  companies: "nav.companies",
  company: "nav.company",
  assistant: "nav.assistant",
  saved: "nav.saved",
  learn: "nav.learn",
  docs: "nav.docs",
  sources: "nav.sources",
  search: "nav.search",
  settings: "nav.settings",
  admin: "nav.admin",
  "legal-privacy": "nav.privacy",
  "legal-terms": "nav.terms",
  "legal-disclosures": "nav.disclosures",
  about: "nav.about",
  "not-found": "notFound.title",
  error: "system.errorTitle",
  maintenance: "system.maintenanceTitle",
  login: "auth.signIn",
  register: "auth.createAccount",
  "forgot-password": "auth.resetHeading",
  "reset-password": "auth.resetConfirmHeading",
  "verify-email": "auth.verifyHeading",
  "check-email": "auth.verifyHeading",
  onboarding: "nav.onboarding",
  account: "auth.accountAccess",
  workspace: "nav.workspace",
};
