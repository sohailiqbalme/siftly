import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import type { WorkspaceSurface } from "./surfaces";
import { WORKSPACE_SURFACES } from "./surfaces";
import { FamilyWidget } from "./FamilyWidgets";

/** Shared shell for FE-03 workspace surfaces. Controls, validation and
 * navigation work locally; the primary service action stays honestly
 * unavailable until its backend contract is connected. No values are
 * invented: result tables render headers and a true empty state. */
export function SurfaceShell({
  surface,
  watchlist,
  onOpenSurface,
  onBrowseCompanies,
  onSearchCompanies,
  onSelectCompany,
}: {
  surface: WorkspaceSurface;
  watchlist: string[];
  onOpenSurface: (slug: string) => void;
  onBrowseCompanies: () => void;
  onSearchCompanies: () => void;
  onSelectCompany: (ticker: string) => void;
}) {
  const { t } = useTranslation();
  const [values, setValues] = useState<Record<string, string>>({});
  const [touched, setTouched] = useState(false);
  const [applied, setApplied] = useState(false);
  const [confirmLeave, setConfirmLeave] = useState(false);
  const dirty = Object.values(values).some((v) => v.trim() !== "");
  const rangeInvalid = useMemo(() => {
    const min = Number(values.minimum);
    const max = Number(values.maximum);
    return (
      values.minimum !== undefined &&
      values.maximum !== undefined &&
      values.minimum !== "" &&
      values.maximum !== "" &&
      Number.isFinite(min) &&
      Number.isFinite(max) &&
      min > max
    );
  }, [values]);
  const missingRequired =
    surface.kind === "form" &&
    surface.fields.some((f) => f !== "search" && !(values[f] ?? "").trim());
  const related = WORKSPACE_SURFACES.filter(
    (s) => s.family === surface.family && s.slug !== surface.slug,
  ).slice(0, 4);
  const fieldLabel = (key: string) => t(`workspace.fields.${key}`);

  return (
    <div className="stack ws-surface" data-surface={surface.slug}>
      <nav aria-label={t("workspace.related")}>
        <button type="button" className="btn-ghost" onClick={() => onOpenSurface("")}>
          {t("workspace.back")}
        </button>
      </nav>
      <header className="stack">
        <p className="ws-eyebrow">{t(`workspace.families.${surface.family}`)}</p>
        <h1 className="screen-heading">{t(`workspace.surfaces.${surface.slug}.title`)}</h1>
        <p className="muted ws-purpose">{t(`workspace.surfaces.${surface.slug}.purpose`)}</p>
      </header>

      <section className="panel stack" role="status" aria-label={t("workspace.unavailableTitle")}>
        <h2 className="panel-heading">{t("workspace.unavailableTitle")}</h2>
        <p>{t("workspace.unavailableBody")}</p>
      </section>

      <FamilyWidget
        surface={surface}
        watchlist={watchlist}
        onBrowseCompanies={onBrowseCompanies}
        onSearchCompanies={onSearchCompanies}
        onSelectCompany={onSelectCompany}
      />

      <section className="panel stack" aria-label={t("workspace.filters")}>
        <h2 className="panel-heading">{t("workspace.filters")}</h2>
        <form
          className="ws-form"
          onSubmit={(event) => {
            event.preventDefault();
            setTouched(true);
            if (!rangeInvalid && !missingRequired) setApplied(true);
          }}
        >
          {surface.fields.map((field) => (
            <label key={field} className="ws-field">
              <span>{fieldLabel(field)}</span>
              {field === "message" || field === "note" || field === "summary" ? (
                <textarea
                  rows={4}
                  value={values[field] ?? ""}
                  onChange={(e) => {
                    setValues((v) => ({ ...v, [field]: e.target.value }));
                    setApplied(false);
                  }}
                />
              ) : field === "date" || field === "expiry" ? (
                <input
                  type="date"
                  value={values[field] ?? ""}
                  onChange={(e) => setValues((v) => ({ ...v, [field]: e.target.value }))}
                />
              ) : field === "minimum" ||
                field === "maximum" ||
                field === "quantity" ||
                field === "value" ? (
                <input
                  type="number"
                  inputMode="decimal"
                  value={values[field] ?? ""}
                  aria-invalid={rangeInvalid || undefined}
                  onChange={(e) => {
                    setValues((v) => ({ ...v, [field]: e.target.value }));
                    setApplied(false);
                  }}
                />
              ) : field === "email" ? (
                <input
                  type="email"
                  autoComplete="email"
                  value={values[field] ?? ""}
                  onChange={(e) => setValues((v) => ({ ...v, [field]: e.target.value }))}
                />
              ) : (
                <input
                  type="text"
                  value={values[field] ?? ""}
                  onChange={(e) => {
                    setValues((v) => ({ ...v, [field]: e.target.value }));
                    setApplied(false);
                  }}
                />
              )}
            </label>
          ))}
          {touched && missingRequired ? (
            <p role="alert" className="ws-error">
              {t("workspace.required")}
            </p>
          ) : null}
          {rangeInvalid ? (
            <p role="alert" className="ws-error">
              {t("workspace.invalidRange")}
            </p>
          ) : null}
          {dirty ? <p role="status">{t("workspace.unsaved")}</p> : null}
          {applied ? <p role="status">{t("workspace.appliedLocally")}</p> : null}
          <div className="ws-actions">
            <button type="submit" className="btn-ghost">
              {t("workspace.fields.apply")}
            </button>
            <button
              type="button"
              className="btn-ghost"
              onClick={() => {
                if (dirty) setConfirmLeave(true);
                else {
                  setValues({});
                  setApplied(false);
                  setTouched(false);
                }
              }}
            >
              {t("workspace.reset")}
            </button>
            <button
              type="button"
              className="btn-accent"
              disabled
              aria-describedby={`ws-gated-${surface.slug}`}
            >
              {fieldLabel(surface.primary)}
            </button>
          </div>
          <p id={`ws-gated-${surface.slug}`} className="muted">
            {t("workspace.primaryGated")}
          </p>
          {confirmLeave ? (
            <div className="panel stack" role="alertdialog" aria-label={t("workspace.dirtyTitle")}>
              <p>{t("workspace.dirtyTitle")}</p>
              <div className="ws-actions">
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => {
                    setValues({});
                    setConfirmLeave(false);
                    setApplied(false);
                  }}
                >
                  {t("workspace.discard")}
                </button>
                <button type="button" className="btn-ghost" onClick={() => setConfirmLeave(false)}>
                  {t("workspace.keepEditing")}
                </button>
              </div>
            </div>
          ) : null}
        </form>
      </section>

      <section className="panel stack" aria-label={t("workspace.results")}>
        <h2 className="panel-heading">{t("workspace.results")}</h2>
        <div className="table-scroll" aria-label={t("workspace.columnsNote")}>
          <table className="data-table">
            <thead>
              <tr>
                {surface.columns.map((col) => (
                  <th key={col} scope="col">
                    {fieldLabel(col)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <td colSpan={surface.columns.length}>
                  <strong>{t("workspace.emptyTitle")}</strong>
                  <br />
                  {t("workspace.emptyBody")}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel stack" aria-label={t("workspace.nextStep")}>
        <h2 className="panel-heading">{t("workspace.nextStep")}</h2>
        <p>{t("workspace.nextStepBody")}</p>
        <div className="ws-actions">
          <button type="button" className="btn-ghost" onClick={onSearchCompanies}>
            {t("workspace.searchCompanies")}
          </button>
          <button type="button" className="btn-ghost" onClick={onBrowseCompanies}>
            {t("workspace.browseCompanies")}
          </button>
        </div>
        {related.length > 0 ? (
          <>
            <h3>{t("workspace.related")}</h3>
            <ul className="ws-related">
              {related.map((s) => (
                <li key={s.slug}>
                  <button type="button" className="btn-ghost" onClick={() => onOpenSurface(s.slug)}>
                    {t(`workspace.surfaces.${s.slug}.title`)}
                  </button>
                </li>
              ))}
            </ul>
          </>
        ) : null}
      </section>
    </div>
  );
}
