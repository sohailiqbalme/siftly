import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { UserProfile } from "../../api/client";
import type { View } from "../shell/views";
import { SurfaceShell } from "./SurfaceShell";
import { WORKSPACE_SURFACES, surfaceBySlug } from "./surfaces";

/** FE-03 workspace: directory of every built surface plus the surface
 * itself. Restricted families require the Admin role; personal tools
 * require an account. Denial never renders the restricted layout. */
export function WorkspaceScreen({
  slug,
  user,
  watchlist,
  onOpenSurface,
  onNavigate,
  onSelectCompany,
}: {
  slug: string | null;
  user: UserProfile | null;
  watchlist: string[];
  onOpenSurface: (slug: string) => void;
  onNavigate: (view: View) => void;
  onSelectCompany: (ticker: string) => void;
}) {
  const { t } = useTranslation();
  const [query, setQuery] = useState("");
  const surface = surfaceBySlug(slug);
  const families = useMemo(() => {
    const grouped = new Map<string, typeof WORKSPACE_SURFACES>();
    for (const item of WORKSPACE_SURFACES) {
      if (item.access === "admin" && user?.role !== "Admin") continue;
      const title = t(`workspace.surfaces.${item.slug}.title`).toLowerCase();
      if (query && !title.includes(query.toLowerCase())) continue;
      grouped.set(item.family, [...(grouped.get(item.family) ?? []), item]);
    }
    return [...grouped.entries()];
  }, [query, t, user]);

  if (slug && !surface) {
    return (
      <div className="panel stack" role="status">
        <h1 className="screen-heading">{t("notFound.title")}</h1>
        <button type="button" className="btn-ghost" onClick={() => onOpenSurface("")}>
          {t("workspace.back")}
        </button>
      </div>
    );
  }

  if (surface) {
    if (surface.access === "admin" && user?.role !== "Admin") {
      return (
        <div className="panel stack" role="alert">
          <h1 className="screen-heading">{t("workspace.accessDeniedTitle")}</h1>
          <p>{t("workspace.accessDeniedBody")}</p>
          <button type="button" className="btn-ghost" onClick={() => onOpenSurface("")}>
            {t("workspace.back")}
          </button>
        </div>
      );
    }
    if (surface.access === "user" && !user) {
      return (
        <div className="panel stack" role="status">
          <h1 className="screen-heading">{t("workspace.signInTitle")}</h1>
          <p>{t("workspace.signInBody")}</p>
          <button type="button" className="btn-accent" onClick={() => onNavigate("login")}>
            {t("workspace.signIn")}
          </button>
        </div>
      );
    }
    return (
      <SurfaceShell
        key={surface.slug}
        surface={surface}
        watchlist={watchlist}
        onOpenSurface={onOpenSurface}
        onBrowseCompanies={() => onNavigate("companies")}
        onSearchCompanies={() => onNavigate("search")}
        onSelectCompany={onSelectCompany}
      />
    );
  }

  return (
    <div className="stack ws-surface">
      <header className="stack">
        <h1 className="screen-heading">{t("workspace.directoryTitle")}</h1>
        <p className="muted ws-purpose">{t("workspace.directoryIntro")}</p>
        <label className="ws-field">
          <span>{t("workspace.fields.search")}</span>
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
      </header>
      {families.map(([family, items]) => (
        <section
          key={family}
          className="panel stack"
          aria-label={t(`workspace.families.${family}`)}
        >
          <h2 className="panel-heading">{t(`workspace.families.${family}`)}</h2>
          <ul className="ws-directory">
            {items.map((item) => (
              <li key={item.slug}>
                <button type="button" className="ws-card" onClick={() => onOpenSurface(item.slug)}>
                  <strong>{t(`workspace.surfaces.${item.slug}.title`)}</strong>
                  <span>{t(`workspace.surfaces.${item.slug}.purpose`)}</span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      ))}
      {families.length === 0 ? <p role="status">{t("workspace.emptyBody")}</p> : null}
    </div>
  );
}
