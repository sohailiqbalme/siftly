import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import type { WorkspaceSurface } from "./surfaces";

/** Task-specific working controls per family. Everything here is local
 * interaction only: no figures are created and nothing is saved. */
export function FamilyWidget({
  surface,
  watchlist,
  onBrowseCompanies,
  onSearchCompanies,
  onSelectCompany,
}: {
  surface: WorkspaceSurface;
  watchlist: string[];
  onBrowseCompanies: () => void;
  onSearchCompanies: () => void;
  onSelectCompany: (ticker: string) => void;
}) {
  const { t } = useTranslation();
  const [mode, setMode] = useState("list");
  const [monthOffset, setMonthOffset] = useState(0);
  const [rules, setRules] = useState<string[]>(["metric"]);
  const [sections, setSections] = useState<string[]>(["summary", "evidence", "risk", "report"]);
  const [online, setOnline] = useState(() => navigator.onLine);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    const update = () => setOnline(navigator.onLine);
    window.addEventListener("online", update);
    window.addEventListener("offline", update);
    return () => {
      window.removeEventListener("online", update);
      window.removeEventListener("offline", update);
    };
  }, []);

  if (surface.slug === "dashboard") {
    return (
      <section className="panel stack" aria-label={t("workspace.watchlistHeading")}>
        <h2 className="panel-heading">{t("workspace.watchlistHeading")}</h2>
        {watchlist.length === 0 ? (
          <p role="status">{t("workspace.watchlistEmpty")}</p>
        ) : (
          <ul className="ws-related">
            {watchlist.map((ticker) => (
              <li key={ticker}>
                <button type="button" className="btn-ghost" onClick={() => onSelectCompany(ticker)}>
                  {ticker} — {t("workspace.openCompany")}
                </button>
              </li>
            ))}
          </ul>
        )}
        <div className="ws-actions">
          <button type="button" className="btn-accent" onClick={onSearchCompanies}>
            {t("workspace.searchCompanies")}
          </button>
          <button type="button" className="btn-ghost" onClick={onBrowseCompanies}>
            {t("workspace.browseCompanies")}
          </button>
        </div>
      </section>
    );
  }

  if (surface.slug === "market-calendar") {
    const base = new Date();
    const shown = new Date(base.getFullYear(), base.getMonth() + monthOffset, 1);
    const label = shown.toLocaleDateString(undefined, { month: "long", year: "numeric" });
    return (
      <section className="panel stack" aria-label={label}>
        <div className="ws-actions">
          <button type="button" className="btn-ghost" onClick={() => setMonthOffset((m) => m - 1)}>
            {t("workspace.previousMonth")}
          </button>
          <strong aria-live="polite">{label}</strong>
          <button type="button" className="btn-ghost" onClick={() => setMonthOffset((m) => m + 1)}>
            {t("workspace.nextMonth")}
          </button>
        </div>
        <p role="status">{t("workspace.emptyBody")}</p>
      </section>
    );
  }

  if (surface.kind === "screener") {
    return (
      <section className="panel stack" aria-label={t("workspace.fields.rule")}>
        <h2 className="panel-heading">{t("workspace.fields.rule")}</h2>
        <ul className="ws-related">
          {rules.map((rule, index) => (
            <li key={`${rule}-${index}`} className="ws-actions">
              <span>
                {t("workspace.fields.rule")} {index + 1}: {t(`workspace.fields.${rule}`)}
              </span>
              <button
                type="button"
                className="btn-ghost"
                disabled={rules.length === 1}
                onClick={() => setRules((r) => r.filter((_, i) => i !== index))}
              >
                {t("workspace.removeRule")}
              </button>
            </li>
          ))}
        </ul>
        <button
          type="button"
          className="btn-ghost"
          onClick={() => setRules((r) => [...r, r.length % 2 ? "sector" : "yield"])}
        >
          {t("workspace.addRule")}
        </button>
      </section>
    );
  }

  if (surface.slug === "report-customization" || surface.slug === "report-builder") {
    const move = (index: number, delta: number) => {
      setSections((prev) => {
        const next = [...prev];
        const target = index + delta;
        if (target < 0 || target >= next.length) return prev;
        [next[index], next[target]] = [next[target], next[index]];
        return next;
      });
    };
    return (
      <section className="panel stack" aria-label={t("workspace.fields.section")}>
        <h2 className="panel-heading">{t("workspace.fields.section")}</h2>
        <ol className="ws-related">
          {sections.map((section, index) => (
            <li key={section} className="ws-actions">
              <span>{t(`workspace.fields.${section}`)}</span>
              <button type="button" className="btn-ghost" onClick={() => move(index, -1)}>
                {t("workspace.moveUp")}
              </button>
              <button type="button" className="btn-ghost" onClick={() => move(index, 1)}>
                {t("workspace.moveDown")}
              </button>
            </li>
          ))}
        </ol>
        <p role="status">{t("workspace.unsaved")}</p>
      </section>
    );
  }

  if (
    surface.slug === "exposure-map" ||
    surface.slug === "market-heatmap" ||
    surface.slug === "price-volume"
  ) {
    const modes =
      surface.slug === "exposure-map"
        ? [
            ["graph", t("workspace.graphView")],
            ["list", t("workspace.listView")],
          ]
        : [
            ["map", t("workspace.mapView")],
            ["table", t("workspace.tableView")],
          ];
    return (
      <section className="panel stack" aria-label={t("workspace.fields.view")}>
        <div className="ws-actions" role="group" aria-label={t("workspace.fields.view")}>
          {modes.map(([value, label]) => (
            <button
              key={value}
              type="button"
              className="btn-ghost"
              aria-pressed={mode === value}
              onClick={() => setMode(value)}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="ws-canvas" role="img" aria-label={t("workspace.emptyTitle")}>
          <p role="status">{t("workspace.emptyBody")}</p>
        </div>
      </section>
    );
  }

  if (surface.slug === "offline-recovery") {
    return (
      <section className="panel stack" aria-label={t("workspace.fields.connection")}>
        <p role="status">{online ? t("workspace.online") : t("workspace.offline")}</p>
        <button type="button" className="btn-accent" onClick={() => setOnline(navigator.onLine)}>
          {t("workspace.retryConnection")}
        </button>
      </section>
    );
  }

  if (surface.slug === "contact-support") {
    return (
      <section className="panel stack" aria-label={t("workspace.copyMessage")}>
        <button
          type="button"
          className="btn-ghost"
          onClick={() => {
            void navigator.clipboard
              ?.writeText(document.querySelector("textarea")?.value ?? "")
              .then(() => setCopied(true))
              .catch(() => setCopied(false));
          }}
        >
          {t("workspace.copyMessage")}
        </button>
        {copied ? <p role="status">{t("workspace.copied")}</p> : null}
      </section>
    );
  }

  if (surface.slug === "movers") {
    return (
      <section className="panel stack" aria-label={t("workspace.fields.sort")}>
        <div className="ws-actions" role="group" aria-label={t("workspace.fields.sort")}>
          {[
            ["gainers", t("workspace.gainers")],
            ["losers", t("workspace.losers")],
          ].map(([value, label]) => (
            <button
              key={value}
              type="button"
              className="btn-ghost"
              aria-pressed={mode === value}
              onClick={() => setMode(value)}
            >
              {label}
            </button>
          ))}
        </div>
      </section>
    );
  }

  return null;
}
