import { useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import type { WorkspaceSurface } from "./surfaces";
import { WORKSPACE_SURFACES } from "./surfaces";
import { FamilyWidget } from "./FamilyWidgets";
import {
  allowNextNavigation,
  clearNavigationGuard,
  getHistoryIndex,
  historyIndexOf,
  registerNavigationGuard,
} from "../navigationGuard";
import {
  decodeRules,
  encodeRules,
  fieldSchema,
  isRequired,
  metricUnit,
  newRule,
  validateField,
  validateForm,
  validateRules,
  visibleFields,
  type Combinator,
  type ScreenerRule,
} from "./fieldSchema";

/** Shared chrome for workspace surfaces with a real draft/applied
 * model: dirty is draft-vs-baseline, Review validates and snapshots
 * the actual entered criteria, any later edit hides the review, and
 * navigation away from unsaved work asks first. The connected-service
 * action is explained once, contextually; there is no permanent empty
 * table or disabled primary button. */

interface Snapshot {
  values: Record<string, string>;
  rules: ScreenerRule[];
  combinator: Combinator;
  sections: string[];
  columns: string[];
}

type PendingAction =
  | { type: "surface"; slug: string }
  | { type: "browse" }
  | { type: "search" }
  | { type: "company"; ticker: string }
  | { type: "hash"; hash: string }
  | { type: "proceed"; proceed: () => void }
  | { type: "reset" };

const RESULTS_KINDS = new Set([
  "feed",
  "table",
  "market",
  "screener",
  "compare",
  "chart",
  "detail",
  "exposure",
  "portfolio",
  "personal",
  "admin",
  "dev",
  "commercial",
  "report",
]);

const GATED_PRIMARIES = new Set([
  "send",
  "save",
  "create",
  "download",
  "invite",
  "connect",
  "ask",
  "calculate",
  "restore",
  "compare",
]);

const DEFAULT_SECTIONS = ["summary", "evidence", "risk", "report"];

/** Survives the remount a browser Back/Forward guard causes: the hash
 * is restored, the router returns here, and the dialog reopens with
 * the intended destination. Draft criteria ride in the URL. */
let pendingHashGuard: { slug: string; hash: string; at: number } | null = null;

function cloneSnapshot(s: Snapshot): Snapshot {
  return {
    values: { ...s.values },
    rules: s.rules.map((r) => ({ ...r })),
    combinator: s.combinator,
    sections: [...s.sections],
    columns: [...s.columns],
  };
}

function snapshotsEqual(a: Snapshot, b: Snapshot): boolean {
  const valuesEqual = (x: Record<string, string>, y: Record<string, string>) => {
    const keys = new Set([...Object.keys(x), ...Object.keys(y)]);
    return [...keys].every((k) => (x[k] ?? "") === (y[k] ?? ""));
  };
  const rulesEqual = (x: ScreenerRule[], y: ScreenerRule[]) =>
    x.length === y.length &&
    x.every(
      (r, i) =>
        r.metric === y[i].metric &&
        r.operator === y[i].operator &&
        r.value === y[i].value &&
        r.valueTo === y[i].valueTo,
    );
  return (
    valuesEqual(a.values, b.values) &&
    rulesEqual(a.rules, b.rules) &&
    a.combinator === b.combinator &&
    a.sections.join(",") === b.sections.join(",") &&
    [...a.columns].sort().join(",") === [...b.columns].sort().join(",")
  );
}

/** Restore non-sensitive draft criteria from `#/workspace/<slug>?…`.
 * The hash router splits on "?" before matching, so this is safe. */
function initialSnapshot(surface: WorkspaceSurface): Snapshot {
  const snapshot: Snapshot = {
    values: {},
    rules: surface.kind === "screener" ? [newRule()] : [],
    combinator: "and",
    sections: [...DEFAULT_SECTIONS],
    columns: [...surface.columns],
  };
  if (typeof window === "undefined") return snapshot;
  const hash = window.location.hash;
  const prefix = `#/workspace/${surface.slug}`;
  if (hash !== prefix && !hash.startsWith(`${prefix}?`)) return snapshot;
  const params = new URLSearchParams(hash.slice(prefix.length + 1));
  for (const field of visibleFields(surface)) {
    if (fieldSchema(field).sensitive) continue;
    const value = params.get(field);
    // Drop hand-edited link values the form itself would reject, so a
    // restored draft never shows a raw option key or impossible date.
    if (value !== null && validateField(surface, field, value, {}) === null) {
      snapshot.values[field] = value;
    }
  }
  const encodedRules = params.get("rules");
  if (encodedRules && surface.kind === "screener") {
    const decoded = decodeRules(encodedRules);
    if (decoded) {
      snapshot.rules = decoded.rules;
      snapshot.combinator = decoded.combinator;
    }
  }
  const cols = params.get("cols");
  if (cols) {
    const selected = cols.split(",").filter((c) => surface.columns.includes(c));
    if (selected.length > 0) snapshot.columns = selected;
  }
  const sections = params.get("sections");
  if (sections) {
    const ordered = sections.split(",").filter((s) => DEFAULT_SECTIONS.includes(s));
    if (ordered.length === DEFAULT_SECTIONS.length) snapshot.sections = ordered;
  }
  return snapshot;
}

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
  const [initial] = useState(() => initialSnapshot(surface));
  const [values, setValues] = useState(initial.values);
  const [rules, setRules] = useState(initial.rules);
  const [combinator, setCombinator] = useState<Combinator>(initial.combinator);
  const [sections, setSections] = useState(initial.sections);
  const [columns, setColumns] = useState(initial.columns);
  const [baseline, setBaseline] = useState<Snapshot>(() => cloneSnapshot(initial));
  const [applied, setApplied] = useState<Snapshot | null>(null);
  const [submitted, setSubmitted] = useState(false);
  const [pending, setPending] = useState<PendingAction | null>(() => {
    if (
      pendingHashGuard &&
      pendingHashGuard.slug === surface.slug &&
      Date.now() - pendingHashGuard.at < 10_000
    ) {
      const hash = pendingHashGuard.hash;
      pendingHashGuard = null;
      return { type: "hash", hash };
    }
    return null;
  });

  const containerRef = useRef<HTMLDivElement | null>(null);
  const keepEditingRef = useRef<HTMLButtonElement | null>(null);
  const dialogRef = useRef<HTMLDivElement | null>(null);
  const lastFocusRef = useRef<HTMLElement | null>(null);
  const bypassHashRef = useRef(false);
  const ownHashRef = useRef(`#/workspace/${surface.slug}`);

  const draft: Snapshot = useMemo(
    () => ({ values, rules, combinator, sections, columns }),
    [values, rules, combinator, sections, columns],
  );
  const fields = visibleFields(surface);
  /* Review is a local check, not a send or save. On surfaces whose
   * primary action is gated (send/save/create/…), sensitive content
   * the user typed is still unsent after Review, so it must keep the
   * navigation guard armed even though Review snapshots the baseline
   * for criteria surfaces. Sensitive values are excluded from the
   * baseline comparison so clearing them returns to clean. */
  const gatedPrimary = GATED_PRIMARIES.has(surface.primary);
  const unsentSensitive =
    gatedPrimary &&
    fields.some((f) => fieldSchema(f).sensitive && (values[f]?.trim() ?? "") !== "");
  const withoutSensitive = (s: Snapshot): Snapshot =>
    gatedPrimary
      ? {
          ...s,
          values: Object.fromEntries(
            Object.entries(s.values).filter(([f]) => !fieldSchema(f).sensitive),
          ),
        }
      : s;
  const dirty =
    unsentSensitive || !snapshotsEqual(withoutSensitive(draft), withoutSensitive(baseline));
  const appliedVisible = applied !== null && snapshotsEqual(draft, applied);
  const fieldErrors = useMemo(() => validateForm(surface, values), [surface, values]);
  const ruleErrors = useMemo(
    () => (surface.kind === "screener" ? validateRules(rules, combinator) : {}),
    [surface.kind, rules, combinator],
  );
  const rulesRequired =
    surface.kind === "screener" && surface.slug !== "screener-results" && rules.length === 0;
  const columnsRequired = RESULTS_KINDS.has(surface.kind) && columns.length === 0;
  const related = WORKSPACE_SURFACES.filter(
    (s) => s.family === surface.family && s.slug !== surface.slug,
  ).slice(0, 4);
  const resultsLike = RESULTS_KINDS.has(surface.kind);
  const fieldLabel = (key: string) => t(`workspace.fields.${key}`);

  /* URL sync of the non-sensitive draft (replace, never push). */
  useEffect(() => {
    const prefix = `#/workspace/${surface.slug}`;
    const hash = window.location.hash;
    if (hash !== prefix && !hash.startsWith(`${prefix}?`)) return;
    const params = new URLSearchParams();
    for (const field of fields) {
      if (fieldSchema(field).sensitive) continue;
      const value = values[field]?.trim();
      if (value) params.set(field, values[field]);
    }
    if (surface.kind === "screener") {
      const meaningful =
        combinator === "or" ||
        rules.some(
          (r) => r.value || r.valueTo || r.metric !== "revenueGrowth" || r.operator !== "gt",
        );
      if (meaningful) params.set("rules", encodeRules(rules, combinator));
    }
    if (columns.length !== surface.columns.length) params.set("cols", columns.join(","));
    if (sections.join(",") !== DEFAULT_SECTIONS.join(",")) {
      params.set("sections", sections.join(","));
    }
    const query = params.toString();
    const next = query ? `${prefix}?${query}` : prefix;
    ownHashRef.current = next;
    if (window.location.hash !== next) {
      window.history.replaceState(window.history.state, "", next);
    }
    // fields is derived from surface; values/rules/etc drive the sync.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [surface, values, rules, combinator, columns, sections]);

  /* Central guard: footer/sidebar/palette/bottom-menu navigation is
   * decided here before App unmounts this screen. */
  useEffect(() => {
    if (!dirty) return;
    return registerNavigationGuard((destinationHash, proceed) => {
      if (destinationHash === ownHashRef.current) return false;
      pendingHashGuard = null;
      lastFocusRef.current = document.activeElement as HTMLElement | null;
      setPending({ type: "proceed", proceed });
      return true;
    });
  }, [dirty]);

  /* Browser Back/Forward guard. */
  useEffect(() => {
    if (!dirty) return;
    const onHashChange = () => {
      if (bypassHashRef.current) {
        bypassHashRef.current = false;
        return;
      }
      const destination = window.location.hash;
      if (destination === ownHashRef.current) return;
      pendingHashGuard = { slug: surface.slug, hash: destination, at: Date.now() };
      lastFocusRef.current = document.activeElement as HTMLElement | null;
      setPending({ type: "hash", hash: destination });
      // Restore this screen's own history entry. Assigning
      // location.hash would push a duplicate entry; replaceState
      // would rewrite the destination entry and trap Back behind
      // it. Moving back/forward to the entry we came from keeps
      // both entries intact: cancel can retry Back, discard sets
      // the destination hash afresh. A pasted link has no stamped
      // index, so its entry is rewritten in place instead.
      const destinationIndex = historyIndexOf(window.history.state);
      const ownIndex = getHistoryIndex();
      bypassHashRef.current = true;
      if (destinationIndex !== null && ownIndex !== null && destinationIndex < ownIndex) {
        window.history.forward();
      } else if (destinationIndex !== null && ownIndex !== null && destinationIndex > ownIndex) {
        window.history.back();
      } else {
        bypassHashRef.current = false;
        window.history.replaceState(window.history.state, "", ownHashRef.current);
      }
    };
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = "";
    };
    window.addEventListener("hashchange", onHashChange);
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => {
      window.removeEventListener("hashchange", onHashChange);
      window.removeEventListener("beforeunload", onBeforeUnload);
    };
  }, [dirty, surface.slug]);

  /* Dialog initial focus, Escape and Tab containment. */
  useEffect(() => {
    if (!pending) return;
    keepEditingRef.current?.focus();
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        e.preventDefault();
        pendingHashGuard = null;
        setPending(null);
        lastFocusRef.current?.focus();
      } else if (e.key === "Tab" && dialogRef.current) {
        const buttons = [...dialogRef.current.querySelectorAll<HTMLButtonElement>("button")];
        if (buttons.length === 0) return;
        const first = buttons[0];
        const last = buttons[buttons.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [pending]);

  const perform = (action: PendingAction) => {
    bypassHashRef.current = true;
    pendingHashGuard = null;
    // Discard was approved once; the resulting navigation must not
    // be intercepted again by this screen's own guard.
    clearNavigationGuard();
    if (action.type === "surface") onOpenSurface(action.slug);
    else if (action.type === "browse") onBrowseCompanies();
    else if (action.type === "search") onSearchCompanies();
    else if (action.type === "company") onSelectCompany(action.ticker);
    else if (action.type === "proceed") action.proceed();
    else if (action.type === "hash") {
      allowNextNavigation(action.hash);
      window.location.hash = action.hash;
    }
  };

  const attempt = (action: PendingAction) => {
    if (dirty) {
      pendingHashGuard = null;
      lastFocusRef.current = document.activeElement as HTMLElement | null;
      setPending(action);
    } else {
      perform(action);
    }
  };

  const keepEditing = () => {
    pendingHashGuard = null;
    setPending(null);
    lastFocusRef.current?.focus();
  };

  const discard = () => {
    const action = pending;
    setPending(null);
    if (!action) return;
    if (action.type === "reset") {
      const restored = cloneSnapshot(baseline);
      setValues(restored.values);
      setRules(restored.rules);
      setCombinator(restored.combinator);
      setSections(restored.sections);
      setColumns(restored.columns);
      setSubmitted(false);
      lastFocusRef.current?.focus();
    } else {
      perform(action);
    }
  };

  const submit = (event: React.FormEvent) => {
    event.preventDefault();
    setSubmitted(true);
    const firstField = fields.find((f) => fieldErrors[f]);
    const firstRule = rules.find((r) => ruleErrors[r.id]);
    if (firstField || firstRule || rulesRequired || columnsRequired) {
      const root = containerRef.current;
      if (firstField) {
        root?.querySelector<HTMLElement>(`[data-field="${firstField}"]`)?.focus();
      } else if (firstRule) {
        const ruleRoot = root?.querySelector(`[data-rule-id="${firstRule.id}"]`);
        (
          ruleRoot?.querySelector<HTMLElement>('input[type="number"]') ??
          ruleRoot?.querySelector<HTMLElement>("select")
        )?.focus();
      } else if (rulesRequired) {
        root?.querySelector<HTMLElement>("[data-add-rule]")?.focus();
      } else {
        root?.querySelector<HTMLElement>("[data-column-checkbox]")?.focus();
      }
      return;
    }
    const snapshot = cloneSnapshot(draft);
    setBaseline(snapshot);
    setApplied(snapshot);
    setSubmitted(false);
  };

  const displayValue = (field: string, value: string) => {
    const schema = fieldSchema(field);
    return schema.kind === "select" ? t(`workspace.options.${value}`) : value;
  };

  const ruleSummary = (rule: ScreenerRule) => {
    const unit = metricUnit(rule.metric);
    const unitLabel =
      unit === "percent"
        ? t("workspace.unitPercent")
        : unit === "ratio"
          ? t("workspace.unitRatio")
          : "";
    if (unit === "sector") {
      return t("workspace.ruleSummary", {
        metric: t("workspace.metrics.sector"),
        operator: t("workspace.operators.equals"),
        value: t(`workspace.options.${rule.value}`),
        unit: "",
      }).trim();
    }
    if (rule.operator === "between") {
      return t("workspace.ruleSummaryBetween", {
        metric: t(`workspace.metrics.${rule.metric}`),
        from: rule.value,
        to: rule.valueTo,
        unit: unitLabel,
      });
    }
    return t("workspace.ruleSummary", {
      metric: t(`workspace.metrics.${rule.metric}`),
      operator: t(`workspace.operators.${rule.operator}`),
      value: rule.value,
      unit: unitLabel,
    });
  };

  const reviewItems: string[] = [];
  if (appliedVisible && applied) {
    for (const field of fields) {
      const value = applied.values[field]?.trim();
      if (value) reviewItems.push(`${fieldLabel(field)}: ${displayValue(field, value)}`);
    }
    if (surface.kind === "screener" && applied.rules.length > 0) {
      reviewItems.push(
        applied.combinator === "and" ? t("workspace.combinatorAnd") : t("workspace.combinatorOr"),
      );
      for (const rule of applied.rules) reviewItems.push(ruleSummary(rule));
    }
    if (surface.slug === "report-customization" || surface.slug === "report-builder") {
      reviewItems.push(
        `${fieldLabel("section")}: ${applied.sections.map((s) => fieldLabel(s)).join(", ")}`,
      );
    }
    if (resultsLike) {
      reviewItems.push(
        `${t("workspace.columnsToShow")}: ${applied.columns.map((c) => fieldLabel(c)).join(", ")}`,
      );
    }
  }

  const widget = (
    <FamilyWidget
      surface={surface}
      watchlist={watchlist}
      message={values.message ?? ""}
      rules={rules}
      combinator={combinator}
      ruleErrors={ruleErrors}
      showRuleErrors={submitted}
      sections={sections}
      onRulesChange={(nextRules, nextCombinator) => {
        setRules(nextRules);
        setCombinator(nextCombinator);
      }}
      onSectionsChange={setSections}
      onBrowseCompanies={() => attempt({ type: "browse" })}
      onSearchCompanies={() => attempt({ type: "search" })}
      onSelectCompany={(ticker) => attempt({ type: "company", ticker })}
    />
  );

  return (
    <div
      className={`stack ws-surface ws-family-${surface.family} ws-kind-${surface.kind}`}
      data-surface={surface.slug}
      ref={containerRef}
    >
      <nav aria-label={t("workspace.related")}>
        <button
          type="button"
          className="btn-ghost"
          onClick={() => attempt({ type: "surface", slug: "" })}
        >
          {t("workspace.back")}
        </button>
      </nav>
      <header className="stack">
        <p className="ws-eyebrow">{t(`workspace.families.${surface.family}`)}</p>
        <h1 className="screen-heading">{t(`workspace.surfaces.${surface.slug}.title`)}</h1>
        <p className="muted ws-purpose">{t(`workspace.surfaces.${surface.slug}.purpose`)}</p>
        {surface.family === "dev" ? (
          <p className="ws-diagnostic-badge mono small">{t("workspace.diagnosticReadOnly")}</p>
        ) : null}
        {surface.access === "admin" ? (
          <p className="honest-note small">{t("workspace.guardConfirmationNote")}</p>
        ) : null}
      </header>

      <div className="ws-workspace-grid">
        <section className="panel stack" aria-label={t(`workspace.taskHeadings.${surface.kind}`)}>
          <h2 className="panel-heading">{t(`workspace.taskHeadings.${surface.kind}`)}</h2>
          <p className="muted">{t(`workspace.taskBody.${surface.kind}`)}</p>
          {surface.slug !== "contact-support" ? widget : null}
          <form className="stack" noValidate onSubmit={submit}>
            {fields.length > 0 ? (
              <div className="ws-form">
                {fields.map((field) => {
                  const schema = fieldSchema(field);
                  const required = isRequired(surface, field);
                  const error = submitted ? fieldErrors[field] : undefined;
                  const inputId = `ws-${surface.slug}-${field}`;
                  const errorId = `${inputId}-error`;
                  const hintId = `${inputId}-hint`;
                  const hint =
                    schema.kind === "percent"
                      ? t("workspace.hintPercent")
                      : schema.kind === "quantity"
                        ? t("workspace.hintQuantity")
                        : schema.kind === "currency"
                          ? t("workspace.hintCurrency")
                          : schema.kind === "decimal"
                            ? t("workspace.hintDecimal")
                            : null;
                  const describedBy =
                    [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(" ") ||
                    undefined;
                  const common = {
                    id: inputId,
                    "data-field": field,
                    value: values[field] ?? "",
                    "aria-invalid": error ? (true as const) : undefined,
                    "aria-describedby": describedBy,
                    "aria-required": required || undefined,
                    onChange: (
                      e: React.ChangeEvent<
                        HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement
                      >,
                    ) => setValues((v) => ({ ...v, [field]: e.target.value })),
                  };
                  return (
                    <div key={field} className="ws-field">
                      <label htmlFor={inputId}>
                        {fieldLabel(field)}
                        {required ? "" : ` (${t("workspace.optional")})`}
                      </label>
                      {schema.kind === "textarea" ? (
                        <textarea {...common} rows={4} maxLength={schema.maxLength} />
                      ) : schema.kind === "select" ? (
                        <select {...common}>
                          <option value="">{t("workspace.chooseOption")}</option>
                          {(schema.options ?? []).map((option) => (
                            <option key={option} value={option}>
                              {t(`workspace.options.${option}`)}
                            </option>
                          ))}
                        </select>
                      ) : schema.kind === "date" ? (
                        <input {...common} type="date" />
                      ) : schema.kind === "email" ? (
                        <input {...common} type="email" autoComplete="email" />
                      ) : schema.kind === "search" ? (
                        <input {...common} type="search" maxLength={schema.maxLength} />
                      ) : schema.kind === "text" ? (
                        <input {...common} type="text" maxLength={schema.maxLength} />
                      ) : (
                        <input
                          {...common}
                          type="number"
                          inputMode={schema.kind === "quantity" ? "numeric" : "decimal"}
                          step={schema.step}
                          min={schema.min}
                          max={schema.max}
                        />
                      )}
                      {hint ? (
                        <span id={hintId} className="muted">
                          {hint}
                        </span>
                      ) : null}
                      {error ? (
                        <span role="alert" id={errorId} className="ws-error">
                          {t(error)}
                        </span>
                      ) : null}
                    </div>
                  );
                })}
              </div>
            ) : null}

            {resultsLike ? (
              <fieldset className="ws-field">
                <legend>{t("workspace.columnsToShow")}</legend>
                <div className="ws-actions">
                  {surface.columns.map((col) => (
                    <label key={col}>
                      <input
                        type="checkbox"
                        data-column-checkbox="true"
                        aria-invalid={submitted && columnsRequired ? true : undefined}
                        checked={columns.includes(col)}
                        onChange={(e) =>
                          setColumns((prev) =>
                            e.target.checked
                              ? surface.columns.filter((c) => prev.includes(c) || c === col)
                              : prev.filter((c) => c !== col),
                          )
                        }
                      />{" "}
                      {fieldLabel(col)}
                    </label>
                  ))}
                </div>
              </fieldset>
            ) : null}

            {submitted && columnsRequired ? (
              <p role="alert" className="ws-error">
                {t("workspace.columnsRequired")}
              </p>
            ) : null}
            {submitted && rulesRequired ? (
              <p role="alert" className="ws-error">
                {t("workspace.noRules")}
              </p>
            ) : null}
            {dirty ? <p role="status">{t("workspace.unsaved")}</p> : null}
            <div className="ws-actions">
              <button type="submit" className="btn-accent">
                {t("workspace.reviewChoices")}
              </button>
              <button
                type="button"
                className="btn-ghost"
                onClick={(e) => {
                  if (dirty) {
                    lastFocusRef.current = e.currentTarget;
                    setPending({ type: "reset" });
                  } else {
                    setSubmitted(false);
                  }
                }}
              >
                {t("workspace.reset")}
              </button>
            </div>
          </form>
          {surface.slug === "contact-support" ? widget : null}
        </section>

        <section
          className="panel stack"
          aria-label={resultsLike ? t("workspace.results") : t("workspace.reviewHeading")}
        >
          <h2 className="panel-heading">
            {resultsLike ? t("workspace.results") : t("workspace.reviewHeading")}
          </h2>
          {appliedVisible ? (
            <div className="stack" role="status">
              <h3>{t("workspace.reviewHeading")}</h3>
              <p>{t("workspace.reviewBody")}</p>
              {reviewItems.length > 0 ? (
                <ul className="ws-related">
                  {reviewItems.map((item, index) => (
                    <li key={`${index}-${item}`}>{item}</li>
                  ))}
                </ul>
              ) : (
                <p>{t("workspace.reviewEmpty")}</p>
              )}
            </div>
          ) : null}
          <p>
            {resultsLike ? t("workspace.resultsUnavailable") : t("workspace.outcomeUnavailable")}
          </p>
          {GATED_PRIMARIES.has(surface.primary) ? (
            <p className="muted">
              {t("workspace.gatedAction", { action: fieldLabel(surface.primary) })}
            </p>
          ) : null}
          {resultsLike && columns.length > 0 ? (
            <p className="muted">
              {t("workspace.columnsNote")}: {columns.map((c) => fieldLabel(c)).join(", ")}
            </p>
          ) : null}
        </section>
      </div>

      <section className="panel stack" aria-label={t("workspace.nextStep")}>
        <h2 className="panel-heading">{t("workspace.nextStep")}</h2>
        <p>{t("workspace.nextStepBody")}</p>
        <div className="ws-actions">
          <button type="button" className="btn-ghost" onClick={() => attempt({ type: "search" })}>
            {t("workspace.searchCompanies")}
          </button>
          <button type="button" className="btn-ghost" onClick={() => attempt({ type: "browse" })}>
            {t("workspace.browseCompanies")}
          </button>
        </div>
        {related.length > 0 ? (
          <>
            <h3>{t("workspace.related")}</h3>
            <ul className="ws-related">
              {related.map((s) => (
                <li key={s.slug}>
                  <button
                    type="button"
                    className="btn-ghost"
                    onClick={() => attempt({ type: "surface", slug: s.slug })}
                  >
                    {t(`workspace.surfaces.${s.slug}.title`)}
                  </button>
                </li>
              ))}
            </ul>
          </>
        ) : null}
      </section>

      {pending ? (
        <div
          className="panel stack ws-dialog"
          role="alertdialog"
          aria-modal="true"
          aria-labelledby="ws-dialog-title"
          aria-describedby="ws-dialog-body"
          ref={dialogRef}
        >
          <h2 id="ws-dialog-title" className="panel-heading">
            {pending.type === "reset" ? t("workspace.resetTitle") : t("workspace.dirtyTitle")}
          </h2>
          <p id="ws-dialog-body">
            {pending.type === "reset" ? t("workspace.resetBody") : t("workspace.dirtyBody")}
          </p>
          <div className="ws-actions">
            <button type="button" className="btn-accent" ref={keepEditingRef} onClick={keepEditing}>
              {t("workspace.keepEditing")}
            </button>
            <button type="button" className="btn-ghost" onClick={discard}>
              {pending.type === "reset" ? t("workspace.confirmReset") : t("workspace.discard")}
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
