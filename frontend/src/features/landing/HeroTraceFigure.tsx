import { useCallback, useEffect, useRef, useState, type PointerEvent } from "react";
import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import { NavSvg } from "../shell/NavSvg";
import {
  formatStatementCell,
  resolveWithheldText,
  type HeroTraceScene,
  type QualifiedTraceOption,
} from "./heroTraceModel";

interface WireGeometry {
  width: number;
  height: number;
  d: string;
  startX: number;
  startY: number;
  endX: number;
  endY: number;
}

/** Build a smooth rounded orthogonal elbow path between two stage points. */
function buildElbowPath(
  sx: number,
  sy: number,
  ex: number,
  ey: number,
  stacked: boolean,
  isRtl: boolean,
  stageWidth: number,
): string {
  if (stacked || Math.abs(ey - sy) < 28) {
    const midY = sy + (ey - sy) * 0.5;
    const dx = ex - sx;
    const r = Math.min(10, Math.abs(dx) * 0.5, Math.abs(ey - sy) * 0.25);
    if (Math.abs(dx) < 2) {
      return `M ${sx.toFixed(1)} ${sy.toFixed(1)} L ${ex.toFixed(1)} ${ey.toFixed(1)}`;
    }
    const dirX = dx > 0 ? 1 : -1;
    return [
      `M ${sx.toFixed(1)} ${sy.toFixed(1)}`,
      `L ${sx.toFixed(1)} ${(midY - r).toFixed(1)}`,
      `Q ${sx.toFixed(1)} ${midY.toFixed(1)} ${(sx + dirX * r).toFixed(1)} ${midY.toFixed(1)}`,
      `L ${(ex - dirX * r).toFixed(1)} ${midY.toFixed(1)}`,
      `Q ${ex.toFixed(1)} ${midY.toFixed(1)} ${ex.toFixed(1)} ${(midY + r).toFixed(1)}`,
      `L ${ex.toFixed(1)} ${ey.toFixed(1)}`,
    ].join(" ");
  }

  // Step outward past the paper edge into the dark margin before turning down into the card top
  const outOffset = 22;
  const channelX = isRtl
    ? Math.max(8, Math.min(sx - outOffset, ex))
    : Math.min(stageWidth - 8, Math.max(sx + outOffset, ex));
  const dir1 = channelX >= sx ? 1 : -1;
  const r1 = Math.min(12, Math.abs(channelX - sx) * 0.45, Math.abs(ey - sy) * 0.35);

  if (Math.abs(channelX - ex) < 6) {
    return [
      `M ${sx.toFixed(1)} ${sy.toFixed(1)}`,
      `L ${(ex - dir1 * r1).toFixed(1)} ${sy.toFixed(1)}`,
      `Q ${ex.toFixed(1)} ${sy.toFixed(1)} ${ex.toFixed(1)} ${(sy + r1).toFixed(1)}`,
      `L ${ex.toFixed(1)} ${ey.toFixed(1)}`,
    ].join(" ");
  }

  const elbowY = Math.max(sy + 26, ey - 20);
  const dir2 = ex >= channelX ? 1 : -1;
  const r2 = Math.min(
    10,
    Math.abs(ex - channelX) * 0.45,
    Math.abs(elbowY - sy) * 0.4,
    Math.abs(ey - elbowY) * 0.45,
  );
  return [
    `M ${sx.toFixed(1)} ${sy.toFixed(1)}`,
    `L ${(channelX - dir1 * r1).toFixed(1)} ${sy.toFixed(1)}`,
    `Q ${channelX.toFixed(1)} ${sy.toFixed(1)} ${channelX.toFixed(1)} ${(sy + r1).toFixed(1)}`,
    `L ${channelX.toFixed(1)} ${(elbowY - r2).toFixed(1)}`,
    `Q ${channelX.toFixed(1)} ${elbowY.toFixed(1)} ${(channelX + dir2 * r2).toFixed(1)} ${elbowY.toFixed(1)}`,
    `L ${(ex - dir2 * r2).toFixed(1)} ${elbowY.toFixed(1)}`,
    `Q ${ex.toFixed(1)} ${elbowY.toFixed(1)} ${ex.toFixed(1)} ${(elbowY + r2).toFixed(1)}`,
    `L ${ex.toFixed(1)} ${ey.toFixed(1)}`,
  ].join(" ");
}

/**
 * FE-06 Concept A financial document & connected calculation stage:
 * renders an HTML statement excerpt on layered warm paper, connects the
 * highlighted row to the calculation card via a ResizeObserver-driven SVG path,
 * and falls back cleanly to an educational guide when public figures are absent.
 */
export function HeroTraceFigure({
  scene,
  activeOption,
  selectedMetricId,
  loading,
  error,
  onSelectMetric,
  onInspect,
  onLearn,
  onRetry,
}: {
  scene: HeroTraceScene;
  activeOption: QualifiedTraceOption | null;
  selectedMetricId: string | null;
  loading: boolean;
  error: boolean;
  onSelectMetric: (metricId: string) => void;
  onInspect: (focusCalculation: boolean) => void;
  onLearn: () => void;
  onRetry: () => void;
}) {
  const { t, i18n } = useTranslation();
  const stageRef = useRef<HTMLElement>(null);
  const dotRef = useRef<HTMLSpanElement>(null);
  const paperRef = useRef<HTMLDivElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const switchTimerRef = useRef<number | undefined>(undefined);

  const [wire, setWire] = useState<WireGeometry | null>(null);
  const [entering, setEntering] = useState(true);
  const [switching, setSwitching] = useState(false);
  const [tilt, setTilt] = useState<{ rx: number; ry: number }>({ rx: 0, ry: 0 });

  const recomputeWire = useCallback(() => {
    const stage = stageRef.current;
    const card = cardRef.current;
    if (!stage || !card) return;
    const stageRect = stage.getBoundingClientRect();
    if (stageRect.width < 10 || stageRect.height < 10) return;

    const stacked = window.innerWidth <= 560;
    const isRtl = document.documentElement.dir === "rtl";
    const cardRect = card.getBoundingClientRect();
    const paperRect = paperRef.current?.getBoundingClientRect();
    const dotRect = dotRef.current?.getBoundingClientRect();

    let sx: number;
    let sy: number;
    if (stacked && paperRect) {
      sx = paperRect.left + paperRect.width * 0.5 - stageRect.left;
      sy = paperRect.bottom - stageRect.top + 2;
    } else if (dotRect && dotRect.width > 0) {
      sx = dotRect.left + dotRect.width * 0.5 - stageRect.left;
      sy = dotRect.top + dotRect.height * 0.5 - stageRect.top;
    } else if (paperRect) {
      sx = (isRtl ? paperRect.left + 12 : paperRect.right - 12) - stageRect.left;
      sy = paperRect.top + paperRect.height * 0.45 - stageRect.top;
    } else {
      return;
    }

    const ex =
      cardRect.left + cardRect.width * (stacked ? 0.5 : isRtl ? 0.22 : 0.78) - stageRect.left;
    const ey = cardRect.top - stageRect.top - 2;

    setWire({
      width: Math.round(stageRect.width),
      height: Math.round(stageRect.height),
      d: buildElbowPath(sx, sy, ex, ey, stacked, isRtl, stageRect.width),
      startX: sx,
      startY: sy,
      endX: ex,
      endY: ey,
    });
  }, []);

  useEffect(() => {
    const entryTimer = window.setTimeout(() => setEntering(false), 1600);
    return () => window.clearTimeout(entryTimer);
  }, []);

  useEffect(() => {
    const stage = stageRef.current;
    if (!stage) return;

    const raf = window.requestAnimationFrame(recomputeWire);
    let ro: ResizeObserver | undefined;
    if (typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(() => recomputeWire());
      ro.observe(stage);
      if (paperRef.current) ro.observe(paperRef.current);
      if (cardRef.current) ro.observe(cardRef.current);
    }
    window.addEventListener("resize", recomputeWire);
    void document.fonts?.ready?.then(() => recomputeWire());

    return () => {
      window.cancelAnimationFrame(raf);
      ro?.disconnect();
      window.removeEventListener("resize", recomputeWire);
    };
  }, [recomputeWire, i18n.language, selectedMetricId, scene.kind, scene.rows.length]);

  useEffect(() => {
    return () => {
      if (switchTimerRef.current !== undefined) window.clearTimeout(switchTimerRef.current);
    };
  }, []);

  const handleSelectMetric = (metricId: string) => {
    if (metricId === activeOption?.metric.metricId) return;
    if (switchTimerRef.current !== undefined) window.clearTimeout(switchTimerRef.current);
    setSwitching(true);
    onSelectMetric(metricId);
    switchTimerRef.current = window.setTimeout(() => setSwitching(false), 220);
  };

  const handlePointerMove = (event: PointerEvent<HTMLElement>) => {
    if (event.pointerType !== "mouse") return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    if (event.currentTarget.contains(document.activeElement)) return;
    const rect = event.currentTarget.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return;
    const nx = ((event.clientX - rect.left) / rect.width - 0.5) * 2;
    const ny = ((event.clientY - rect.top) / rect.height - 0.5) * 2;
    setTilt({
      rx: Number((-ny * 1.8).toFixed(2)),
      ry: Number((nx * 1.8).toFixed(2)),
    });
  };

  const clearTilt = () => setTilt({ rx: 0, ry: 0 });

  const isEducational = scene.kind === "educational";
  const isReportedOnly = scene.kind === "reported_only" || Boolean(activeOption?.withheldReason);

  const priorHeader = scene.priorPeriodEnd
    ? formatIsoDate(scene.priorPeriodEnd, i18n.language)
    : t("cover.fe06ConceptPriorPeriod");
  const currHeader = scene.periodEnd
    ? formatIsoDate(scene.periodEnd, i18n.language)
    : t("cover.fe06ConceptCurrentPeriod");

  const activePeriodLabel =
    scene.priorPeriodEnd && scene.periodEnd
      ? t("cover.fe06ConceptPeriodComparison", {
          prior: scene.priorPeriodEnd.slice(0, 4),
          current: scene.periodEnd.slice(0, 4),
        })
      : scene.periodEnd
        ? formatIsoDate(scene.periodEnd, i18n.language)
        : null;

  const firstHighlightedIdx = scene.rows.findIndex((r) => r.highlighted);

  return (
    <figure
      ref={stageRef}
      className="trace-stage"
      data-entering={entering ? "true" : "false"}
      data-switching={switching ? "true" : "false"}
      data-mode={scene.kind}
      onPointerMove={handlePointerMove}
      onPointerLeave={clearTilt}
      onFocusCapture={clearTilt}
      aria-label={t("cover.fe06ConceptStatementCaption")}
    >
      <div className="hero-glow" aria-hidden="true" />

      {scene.options.length > 1 ? (
        <div
          className="trace-metric-switch"
          role="group"
          aria-label={t("cover.fe06ConceptSelectMetricLabel")}
        >
          {scene.options.map((opt) => {
            const selected = opt.metric.metricId === activeOption?.metric.metricId;
            return (
              <button
                key={opt.metric.metricId}
                type="button"
                className="trace-metric-pill"
                aria-pressed={selected}
                onClick={() => handleSelectMetric(opt.metric.metricId)}
              >
                {opt.metric.name}
              </button>
            );
          })}
        </div>
      ) : null}

      <div
        className="trace-composition"
        style={
          tilt.rx !== 0 || tilt.ry !== 0
            ? { transform: `rotateX(${tilt.rx}deg) rotateY(${tilt.ry}deg)` }
            : undefined
        }
      >
        {wire ? (
          <svg
            className="trace-wire"
            aria-hidden="true"
            viewBox={`0 0 ${wire.width} ${wire.height}`}
            preserveAspectRatio="none"
          >
            <path pathLength={1} d={wire.d} />
            <circle cx={wire.startX} cy={wire.startY} r={4} className="trace-wire-dot" />
            <circle cx={wire.endX} cy={wire.endY} r={4} className="trace-wire-dot" />
          </svg>
        ) : null}

        <div ref={paperRef} className="trace-paper">
          <div className="trace-paper-head">
            <div className="trace-paper-filing">
              <NavSvg name="file-text" size={14} />
              <span className="mono">
                <bdi>
                  {isEducational
                    ? t("cover.fe06ConceptEducationalBadge")
                    : [scene.filingType, scene.fiscalYear ? `FY ${scene.fiscalYear}` : ""]
                        .filter(Boolean)
                        .join(" · ")}
                </bdi>
              </span>
            </div>
            <span className="trace-excerpt-tag">
              {isEducational
                ? t("cover.fe06ConceptEducationalBadge")
                : t("cover.fe06ConceptExcerptBadge")}
            </span>
          </div>

          <div className="trace-paper-issuer">
            <strong>
              {isEducational
                ? t("cover.fe06ConceptStatementCaption")
                : `${scene.companyName ?? scene.ticker ?? ""}${scene.ticker ? ` (${scene.ticker})` : ""}`}
            </strong>
            <span className="trace-paper-unit mono">
              <bdi>
                {isEducational
                  ? t("cover.fe06ConceptReportingPeriod")
                  : [
                      scene.currency ?? "",
                      scene.scaleDivisor === 1_000_000 ? "Millions" : "",
                      scene.sourceName,
                    ]
                      .filter(Boolean)
                      .join(" · ")}
              </bdi>
            </span>
          </div>

          <div
            className="trace-table-wrap"
            role="region"
            aria-label={t("cover.fe06ConceptStatementCaption")}
            tabIndex={0}
          >
            <table className="trace-table">
              <thead>
                <tr>
                  <th scope="col">{t("cover.fe06ConceptReportingPeriod")}</th>
                  <th scope="col" className="trace-num-head">
                    {isEducational ? t("cover.fe06ConceptPriorPeriod") : priorHeader}
                  </th>
                  <th scope="col" className="trace-num-head">
                    {isEducational ? t("cover.fe06ConceptCurrentPeriod") : currHeader}
                  </th>
                </tr>
              </thead>
              <tbody>
                {scene.rows.map((row, idx) => {
                  const attachDot = idx === firstHighlightedIdx;
                  const rowLabel = row.labelKey ? t(row.labelKey) : row.fallbackLabel;
                  return (
                    <tr key={row.id} data-selected={row.highlighted ? "true" : "false"}>
                      <th scope="row">{rowLabel}</th>
                      <td className="trace-num" data-numeric="">
                        <bdi>
                          {isEducational
                            ? row.id === "source"
                              ? t("cover.fe06ConceptEducationalSource")
                              : "—"
                            : formatStatementCell(row.priorNum, row.priorRaw, scene.scaleDivisor)}
                        </bdi>
                      </td>
                      <td className="trace-num" data-numeric="">
                        <bdi>
                          {isEducational
                            ? row.id === "source"
                              ? t("cover.fe06Checklist1")
                              : "—"
                            : formatStatementCell(
                                row.currentNum,
                                row.currentRaw,
                                scene.scaleDivisor,
                              )}
                        </bdi>
                        {attachDot ? (
                          <span ref={dotRef} className="trace-row-anchor" aria-hidden="true" />
                        ) : null}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        <div ref={cardRef} className="trace-result">
          <div className="spread trace-result-head">
            <span className="trace-result-kicker">
              {isEducational
                ? t("cover.fe06ConceptEducationalTitle")
                : (activeOption?.metric.name ?? t("cover.fe06GuideCardTitle"))}
            </span>
            {!isEducational && isReportedOnly ? (
              <span className="trace-reported-pill">{t("cover.fe06ConceptReportedOnly")}</span>
            ) : (
              <NavSvg name="landmark" size={16} />
            )}
          </div>

          {isEducational ? (
            <>
              <p className="trace-result-guide">
                {loading ? t("common.loading") : t("cover.fe06ConceptEducationalBody")}
              </p>
              <div className="trace-result-actions">
                <button type="button" className="proof-trace-btn" onClick={onLearn}>
                  <span>{t("cover.fe06HowToReadFiling")}</span>
                  <NavSvg name="arrow-up-right" size={15} />
                </button>
                {error && !loading ? (
                  <button type="button" className="proof-retry-btn" onClick={onRetry}>
                    {t("common.retry")}
                  </button>
                ) : null}
              </div>
            </>
          ) : isReportedOnly ? (
            <>
              <div className="trace-result-reported-note">
                <strong>{t("cover.fe06ConceptCompareUnavailable")}</strong>
                <p className="small">{resolveWithheldText(activeOption, (k) => t(k))}</p>
              </div>
              <div className="trace-result-meta mono">
                <span>
                  {[scene.ticker, scene.filingType, scene.sourceName].filter(Boolean).join(" · ")}
                </span>
              </div>
              <div className="trace-result-actions">
                <button type="button" className="proof-trace-btn" onClick={() => onInspect(false)}>
                  <span>{t("cover.fe06ConceptViewFiling")}</span>
                  <NavSvg name="arrow-up-right" size={15} />
                </button>
                {scene.sourceUrl ? (
                  <a
                    href={scene.sourceUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="proof-retry-btn"
                  >
                    {t("cover.fe06ConceptOpenOriginal")}
                  </a>
                ) : null}
              </div>
            </>
          ) : (
            <>
              <div className="trace-result-value-row">
                <strong
                  className={`trace-result-value mono movement-${activeOption?.movementSign ?? "neutral"}`}
                  data-numeric=""
                >
                  <bdi>{activeOption?.signedResult}</bdi>
                </strong>
                {activeOption?.absChangeText ? (
                  <span className="trace-result-abs mono" data-numeric="">
                    <bdi>
                      {t("cover.fe06ConceptAbsChange", { change: activeOption.absChangeText })}
                    </bdi>
                  </span>
                ) : null}
              </div>
              <div className="trace-result-meta mono">
                <span>
                  <bdi>{scene.ticker}</bdi> · <bdi>{activePeriodLabel}</bdi> ·{" "}
                  <bdi>{scene.sourceName}</bdi>
                </span>
              </div>
              <button type="button" className="proof-trace-btn" onClick={() => onInspect(true)}>
                <span>{t("cover.fe06ConceptCardCta")}</span>
                <NavSvg name="arrow-up-right" size={15} />
              </button>
            </>
          )}
        </div>
      </div>
    </figure>
  );
}
