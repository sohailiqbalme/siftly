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
  | "account";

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
  return `#${VIEW_PATHS[view]}`;
}

export function parseHash(hash: string): { view: View; ticker: string | null } {
  const path = hash.replace(/^#/, "").split("?")[0] || "/";
  const companyMatch = /^\/company\/([^/]+)$/.exec(path);
  if (companyMatch) {
    return { view: "company", ticker: decodeURIComponent(companyMatch[1]).toUpperCase() };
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
