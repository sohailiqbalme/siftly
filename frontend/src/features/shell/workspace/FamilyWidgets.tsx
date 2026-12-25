import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { getHealth } from "../../../api/client";
import type { WorkspaceSurface } from "./surfaces";
import {
  SCREENER_METRICS,
  SECTOR_VALUES,
  metricUnit,
  newRule,
  operatorsFor,
  type Combinator,
  type RuleOperator,
  type ScreenerRule,
} from "./fieldSchema";

/** Task-specific working controls. State that counts as an unsaved
 * edit (screener rules, report section order) is owned by the shell
 * and passed in; browsing state (month, view mode) stays local.
 * Nothing here invents figures or claims a service ran. */
export function FamilyWidget({
  surface,
  watchlist,
  message,
  rules,
  combinator,
  ruleErrors,
  showRuleErrors,
  sections,
  onRulesChange,
  onSectionsChange,
  onBrowseCompanies,
  onSearchCompanies,
  onSelectCompany,
}: {
  surface: WorkspaceSurface;
  watchlist: string[];
  message: string;
  rules: ScreenerRule[];
  combinator: Combinator;
  ruleErrors: Record<string, string>;
  showRuleErrors: boolean;
  sections: string[];
  onRulesChange: (rules: ScreenerRule[], combinator: Combinator) => void;
  onSectionsChange: (sections: string[]) => void;
  onBrowseCompanies: () => void;
  onSearchCompanies: () => void;
  onSelectCompany: (ticker: string) => void;
}) {
  const { t, i18n } = useTranslation();
  const [mode, setMode] = useState(() =>
    surface.slug === "movers"
      ? "gainers"
      : surface.slug === "market-heatmap" || surface.slug === "price-volume"
        ? "table"
        : "list",
  );
  const [monthOffset, setMonthOffset] = useState(0);
  const [page, setPage] = useState(1);
  const [zoom, setZoom] = useState(100);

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
    const label = shown.toLocaleDateString(i18n.language, { month: "long", year: "numeric" });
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
        <p role="status">{t("workspace.resultsUnavailable")}</p>
      </section>
    );
  }

  if (surface.kind === "screener") {
    return (
      <ScreenerRuleEditor
        rules={rules}
        combinator={combinator}
        ruleErrors={ruleErrors}
        showRuleErrors={showRuleErrors}
        onRulesChange={onRulesChange}
      />
    );
  }

  if (surface.slug === "report-customization" || surface.slug === "report-builder") {
    const move = (index: number, delta: number) => {
      const next = [...sections];
      const target = index + delta;
      if (target < 0 || target >= next.length) return;
      [next[index], next[target]] = [next[target], next[index]];
      onSectionsChange(next);
    };
    return (
      <section className="panel stack" aria-label={t("workspace.fields.section")}>
        <h2 className="panel-heading">{t("workspace.fields.section")}</h2>
        <ol className="ws-related">
          {sections.map((section, index) => (
            <li key={section} className="ws-actions">
              <span>{t(`workspace.fields.${section}`)}</span>
              <button
                type="button"
                className="btn-ghost"
                aria-label={`${t("workspace.moveUp")}: ${t(`workspace.fields.${section}`)}`}
                onClick={() => move(index, -1)}
              >
                {t("workspace.moveUp")}
              </button>
              <button
                type="button"
                className="btn-ghost"
                aria-label={`${t("workspace.moveDown")}: ${t(`workspace.fields.${section}`)}`}
                onClick={() => move(index, 1)}
              >
                {t("workspace.moveDown")}
              </button>
            </li>
          ))}
        </ol>
      </section>
    );
  }

  if (surface.slug === "document-viewer") {
    return (
      <section className="panel stack" aria-label={t("workspace.fields.document")}>
        <div className="ws-actions">
          <button
            type="button"
            className="btn-ghost"
            onClick={() => setPage((p) => Math.max(1, p - 1))}
          >
            {t("workspace.previousPage")}
          </button>
          <strong aria-live="polite">
            {t("workspace.pageLabel")} {page} · {zoom}%
          </strong>
          <button type="button" className="btn-ghost" onClick={() => setPage((p) => p + 1)}>
            {t("workspace.nextPage")}
          </button>
          <button
            type="button"
            className="btn-ghost"
            aria-label={t("workspace.zoomIn")}
            onClick={() => setZoom((z) => Math.min(200, z + 25))}
          >
            +
          </button>
          <button
            type="button"
            className="btn-ghost"
            aria-label={t("workspace.zoomOut")}
            onClick={() => setZoom((z) => Math.max(50, z - 25))}
          >
            −
          </button>
        </div>
        <p role="status">{t("workspace.outcomeUnavailable")}</p>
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
          <p role="status">{t("workspace.resultsUnavailable")}</p>
        </div>
      </section>
    );
  }

  if (surface.slug === "offline-recovery") {
    return <OfflineRecovery />;
  }

  if (surface.slug === "contact-support") {
    return <ContactCopy message={message} />;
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

/* ------------------------------------------------------------------ */

function ScreenerRuleEditor({
  rules,
  combinator,
  ruleErrors,
  showRuleErrors,
  onRulesChange,
}: {
  rules: ScreenerRule[];
  combinator: Combinator;
  ruleErrors: Record<string, string>;
  showRuleErrors: boolean;
  onRulesChange: (rules: ScreenerRule[], combinator: Combinator) => void;
}) {
  const { t } = useTranslation();
  const update = (id: string, patch: Partial<ScreenerRule>) =>
    onRulesChange(
      rules.map((r) => (r.id === id ? { ...r, ...patch } : r)),
      combinator,
    );

  return (
    <section className="panel stack" aria-label={t("workspace.fields.rule")}>
      <h2 className="panel-heading">{t("workspace.fields.rule")}</h2>
      <fieldset className="ws-field">
        <legend>{t("workspace.combinator")}</legend>
        <div className="ws-actions" role="radiogroup" aria-label={t("workspace.combinator")}>
          {(["and", "or"] as Combinator[]).map((value) => (
            <label key={value}>
              <input
                type="radio"
                name="ws-combinator"
                value={value}
                checked={combinator === value}
                onChange={() => onRulesChange(rules, value)}
              />{" "}
              {value === "and" ? t("workspace.combinatorAnd") : t("workspace.combinatorOr")}
            </label>
          ))}
        </div>
      </fieldset>
      {rules.length === 0 ? <p role="status">{t("workspace.noRules")}</p> : null}
      <ul className="ws-related">
        {rules.map((rule, index) => {
          const unit = metricUnit(rule.metric);
          const error = showRuleErrors ? ruleErrors[rule.id] : undefined;
          const errorId = `ws-rule-error-${rule.id}`;
          const ruleName = `${t("workspace.fields.rule")} ${index + 1}`;
          const unitLabel =
            unit === "percent" ? t("workspace.unitPercent") : t("workspace.unitRatio");
          return (
            <li key={rule.id}>
              <fieldset className="ws-rule" data-rule-id={rule.id}>
                <legend>{ruleName}</legend>
                <div className="ws-form">
                  <label className="ws-field">
                    <span>{t("workspace.ruleMetric")}</span>
                    <select
                      aria-label={`${ruleName} ${t("workspace.ruleMetric")}`}
                      value={rule.metric}
                      onChange={(e) => {
                        const metric = e.target.value;
                        const nextUnit = metricUnit(metric);
                        if (nextUnit === "sector" || unit === "sector") {
                          update(rule.id, {
                            metric,
                            operator: nextUnit === "sector" ? "equals" : "gt",
                            value: "",
                            valueTo: "",
                          });
                        } else {
                          update(rule.id, { metric });
                        }
                      }}
                    >
                      {SCREENER_METRICS.map((m) => (
                        <option key={m.id} value={m.id}>
                          {t(`workspace.metrics.${m.id}`)}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label className="ws-field">
                    <span>{t("workspace.ruleOperator")}</span>
                    <select
                      aria-label={`${ruleName} ${t("workspace.ruleOperator")}`}
                      value={rule.operator}
                      onChange={(e) =>
                        update(rule.id, { operator: e.target.value as RuleOperator })
                      }
                    >
                      {operatorsFor(rule.metric).map((op) => (
                        <option key={op} value={op}>
                          {t(`workspace.operators.${op}`)}
                        </option>
                      ))}
                    </select>
                  </label>
                  {unit === "sector" ? (
                    <label className="ws-field">
                      <span>{t("workspace.ruleSectorValue")}</span>
                      <select
                        aria-label={`${ruleName} ${t("workspace.ruleSectorValue")}`}
                        value={rule.value}
                        aria-invalid={error ? true : undefined}
                        aria-describedby={error ? errorId : undefined}
                        onChange={(e) => update(rule.id, { value: e.target.value })}
                      >
                        <option value="">{t("workspace.chooseOption")}</option>
                        {SECTOR_VALUES.map((sector) => (
                          <option key={sector} value={sector}>
                            {t(`workspace.options.${sector}`)}
                          </option>
                        ))}
                      </select>
                    </label>
                  ) : (
                    <>
                      <label className="ws-field">
                        <span>
                          {t("workspace.ruleValue")} ({unitLabel})
                        </span>
                        <input
                          type="number"
                          inputMode="decimal"
                          step="any"
                          aria-label={`${ruleName} ${t("workspace.ruleValue")}`}
                          value={rule.value}
                          aria-invalid={error ? true : undefined}
                          aria-describedby={error ? errorId : undefined}
                          onChange={(e) => update(rule.id, { value: e.target.value })}
                        />
                      </label>
                      {rule.operator === "between" ? (
                        <label className="ws-field">
                          <span>
                            {t("workspace.ruleValueTo")} ({unitLabel})
                          </span>
                          <input
                            type="number"
                            inputMode="decimal"
                            step="any"
                            aria-label={`${ruleName} ${t("workspace.ruleValueTo")}`}
                            value={rule.valueTo}
                            aria-invalid={error ? true : undefined}
                            aria-describedby={error ? errorId : undefined}
                            onChange={(e) => update(rule.id, { valueTo: e.target.value })}
                          />
                        </label>
                      ) : null}
                    </>
                  )}
                </div>
                {error ? (
                  <p role="alert" id={errorId} className="ws-error">
                    {t(error)}
                  </p>
                ) : null}
                <button
                  type="button"
                  className="btn-ghost"
                  aria-label={`${t("workspace.removeRule")} ${index + 1}`}
                  onClick={() =>
                    onRulesChange(
                      rules.filter((r) => r.id !== rule.id),
                      combinator,
                    )
                  }
                >
                  {t("workspace.removeRule")}
                </button>
              </fieldset>
            </li>
          );
        })}
      </ul>
      <div className="ws-actions">
        <button
          type="button"
          className="btn-ghost"
          data-add-rule="true"
          onClick={() => onRulesChange([...rules, newRule()], combinator)}
        >
          {t("workspace.addRule")}
        </button>
        {rules.length > 0 ? (
          <button type="button" className="btn-ghost" onClick={() => onRulesChange([], combinator)}>
            {t("workspace.clearRules")}
          </button>
        ) : null}
      </div>
      <p className="muted">{t("workspace.executeGated")}</p>
    </section>
  );
}

/* ------------------------------------------------------------------ */

function ContactCopy({ message }: { message: string }) {
  const { t } = useTranslation();
  const [state, setState] = useState<"idle" | "copied" | "manual" | "empty">("idle");
  const manualRef = useRef<HTMLTextAreaElement | null>(null);
  const messageRef = useRef(message);
  useEffect(() => {
    messageRef.current = message;
  }, [message]);
  const firstRender = useRef(true);

  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    setState("idle");
  }, [message]);

  useEffect(() => {
    if (state === "manual") {
      manualRef.current?.focus();
      manualRef.current?.select();
    }
  }, [state]);

  const copy = async () => {
    const copiedMessage = message;
    if (!message.trim()) {
      setState("empty");
      return;
    }
    const clipboard = navigator.clipboard;
    if (!clipboard?.writeText) {
      setState("manual");
      return;
    }
    try {
      await clipboard.writeText(copiedMessage);
      // An edit during the async copy makes the success stale.
      setState((current) => (messageRef.current === copiedMessage ? "copied" : current));
    } catch {
      setState((current) => (messageRef.current === copiedMessage ? "manual" : current));
    }
  };

  return (
    <section className="panel stack" aria-label={t("workspace.copyMessage")}>
      <div className="ws-actions">
        <button type="button" className="btn-ghost" onClick={() => void copy()}>
          {t("workspace.copyMessage")}
        </button>
      </div>
      {state === "copied" ? <p role="status">{t("workspace.copied")}</p> : null}
      {state === "empty" ? (
        <p role="alert" className="ws-error">
          {t("workspace.copyEmpty")}
        </p>
      ) : null}
      {state === "manual" ? (
        <>
          <p role="alert" className="ws-error">
            {t("workspace.copyFailed")}
          </p>
          <label className="ws-field">
            <span>{t("workspace.manualCopy")}</span>
            <textarea ref={manualRef} rows={4} readOnly value={message} />
          </label>
          <p className="muted">{t("workspace.manualCopyHint")}</p>
        </>
      ) : null}
      <p className="muted">{t("workspace.notSubmitted")}</p>
    </section>
  );
}

/* ------------------------------------------------------------------ */

type HealthState =
  "idle" | "checking" | "reachable" | "unreachable" | "offline" | "expired" | "denied";

function OfflineRecovery() {
  const { t } = useTranslation();
  const [state, setState] = useState<HealthState>(() => (navigator.onLine ? "idle" : "offline"));
  const abortRef = useRef<AbortController | null>(null);
  const checkingRef = useRef(false);
  const mountedRef = useRef(true);

  useEffect(() => {
    const onOffline = () => setState((s) => (s === "checking" ? s : "offline"));
    const onOnline = () => setState((s) => (s === "offline" ? "idle" : s));
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      abortRef.current?.abort();
    };
  }, []);

  const retry = async () => {
    if (checkingRef.current) return;
    if (!navigator.onLine) {
      setState("offline");
      return;
    }
    checkingRef.current = true;
    setState("checking");
    const controller = new AbortController();
    abortRef.current = controller;
    const timer = setTimeout(() => controller.abort(), 10_000);
    try {
      await getHealth(controller.signal);
      if (mountedRef.current && !controller.signal.aborted) setState("reachable");
    } catch (err) {
      if (!mountedRef.current) return;
      if (controller.signal.aborted) {
        setState("unreachable");
      } else {
        const status = (err as { status?: number } | null)?.status;
        if (status === 401) setState("expired");
        else if (status === 403) setState("denied");
        else if (!navigator.onLine) setState("offline");
        else setState("unreachable");
      }
    } finally {
      clearTimeout(timer);
      checkingRef.current = false;
    }
  };

  const message =
    state === "checking"
      ? t("workspace.checkingConnection")
      : state === "reachable"
        ? t("workspace.serviceReachable")
        : state === "unreachable"
          ? t("workspace.serviceUnreachable")
          : state === "expired"
            ? t("workspace.sessionExpired")
            : state === "denied"
              ? t("workspace.serviceNoAccess")
              : state === "offline"
                ? t("workspace.offlineNow")
                : t("workspace.online");

  return (
    <section className="panel stack" aria-label={t("workspace.fields.connection")}>
      <p role="status">{message}</p>
      <button
        type="button"
        className="btn-accent"
        disabled={state === "checking"}
        onClick={() => void retry()}
      >
        {t("workspace.retryConnection")}
      </button>
    </section>
  );
}
