import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { PeerPoint } from "../api/types";
import { hasEnoughPeers, position } from "./numberLineMath";
import { EvidenceChip } from "./EvidenceChip";
import { FigureGuide } from "./FigureGuide";
import { formatIsoDate } from "@siftly/shared";

/**
 * One metric as a horizontal number line (brief section 3). Each peer is a
 * small dot, the viewed company is a larger dot, an amber line marks the
 * peer median, the full peer range is a faint band behind the dots, and the
 * company's dot carries five small fading dots behind it for the last five
 * years (oldest faintest). On phones the trail becomes a small "5Y"
 * sparkline under the value instead of dots on the line.
 *
 * Fail closed: no company value renders "Not available"; fewer than three
 * peers renders "insufficient peers" with no median line. When the company
 * value exists but the peer range is missing, the value still renders with
 * the "insufficient peers" legend and no track or median — the verified
 * value is never hidden by a missing range.
 */
export function NumberLine({
  label,
  companyTicker,
  companyName,
  companyValue,
  peers,
  median,
  min,
  max,
  trail,
  source,
  filedDate,
  formatValue,
  onOpenEvidence,
  meaning,
  read,
  periodLabel,
}: {
  label: string;
  companyTicker: string;
  companyName: string;
  companyValue: number | null;
  peers: PeerPoint[];
  median: number | null;
  min: number | null;
  max: number | null;
  trail: (number | null)[];
  source: string;
  filedDate: string | null;
  formatValue: (value: number) => string;
  onOpenEvidence?: () => void;
  /** Plain meaning + how-to-read lines for this figure (i18n). */
  meaning?: string | null;
  read?: string | null;
  /** Human period label, e.g. "Period ended 31 Dec 2025". */
  periodLabel?: string;
}) {
  const { t, i18n } = useTranslation();
  const [activeDot, setActiveDot] = useState<string | null>(null);

  if (companyValue === null) {
    return (
      <div className="panel number-line">
        <h2>{label}</h2>
        <FigureGuide meaning={meaning} read={read} />
        {periodLabel ? <p className="small muted">{periodLabel}</p> : null}
        <p role="status">{t("numberLine.notAvailable")}</p>
      </div>
    );
  }

  // Text alternative for the dots: every peer value as ticker/value pairs,
  // for assistive technology (the track itself is a group, not an image).
  const peerTable = (
    <table className="visually-hidden">
      <caption>{label}</caption>
      <tbody>
        <tr>
          <th scope="row">{companyName}</th>
          <td>{formatValue(companyValue)}</td>
        </tr>
        {peers.map((peer) =>
          peer.value === null ? null : (
            <tr key={peer.ticker}>
              <th scope="row">{peer.ticker}</th>
              <td>{formatValue(peer.value)}</td>
            </tr>
          ),
        )}
      </tbody>
    </table>
  );

  const valueLine = (
    <p>
      <span className="number number-line-value">{formatValue(companyValue)}</span>{" "}
      <EvidenceChip
        source={source}
        filedDate={filedDate}
        onOpen={onOpenEvidence}
        figureName={label}
      />
    </p>
  );

  if (min === null || max === null) {
    return (
      <div className="panel number-line">
        <h2>{label}</h2>
        {valueLine}
        {periodLabel ? <p className="small muted">{periodLabel}</p> : null}
        <FigureGuide meaning={meaning} read={read} />
        <div className="number-line-legend">
          <span>{t("numberLine.company", { name: companyName })}</span>
          <span>{t("numberLine.insufficientPeers")}</span>
        </div>
        {peerTable}
      </div>
    );
  }

  // Pad the domain so dots at the extremes are not clipped at the edge.
  const span = max - min;
  const pad = span === 0 ? 1 : span * 0.1;
  const domainMin = min - pad;
  const domainMax = max + pad;
  const place = (value: number) => position(value, domainMin, domainMax) * 100;
  const enoughPeers = hasEnoughPeers(peers.filter((peer) => peer.value !== null).length);

  const dotDetails = (ticker: string, value: number): string => `${ticker}: ${formatValue(value)}`;

  // The tooltip names the source and filing date, as the brief requires.
  const tooltipDetails = (name: string, value: number): string => {
    const filed =
      filedDate === null
        ? ""
        : ` · ${t("evidence.filed", { date: formatIsoDate(filedDate, i18n.language) })}`;
    return `${name}: ${formatValue(value)} · ${source}${filed}`;
  };

  const trailValues = trail.filter((value): value is number => value !== null);
  const sparkPoints = trailValues
    .map(
      (value, index) =>
        `${(index / Math.max(1, trailValues.length - 1)) * 100},${100 - place(value)}`,
    )
    .join(" ");

  const activePeer =
    activeDot === null || activeDot === companyTicker
      ? null
      : (peers.find((peer) => peer.ticker === activeDot) ?? null);

  return (
    <div className="panel number-line">
      <h2>{label}</h2>
      {valueLine}
      {periodLabel ? <p className="small muted">{periodLabel}</p> : null}
      <FigureGuide meaning={meaning} read={read} />

      <div
        className="number-line-track"
        role="group"
        aria-label={t("numberLine.ariaLabel", { label })}
      >
        <div
          className="number-line-band"
          style={{ left: `${place(min)}%`, width: `${place(max) - place(min)}%` }}
        />
        {enoughPeers && median !== null ? (
          <div className="number-line-median" style={{ left: `${place(median)}%` }} />
        ) : null}
        {trail.map((value, index) =>
          value === null ? null : (
            <span
              key={`trail-${index}`}
              className="number-line-trail-dot"
              style={{ left: `${place(value)}%`, opacity: 0.45 + 0.11 * index }}
            />
          ),
        )}
        {peers.map((peer) =>
          peer.value === null ? null : (
            <button
              key={peer.ticker}
              type="button"
              className="number-line-dot"
              style={{ left: `${place(peer.value)}%` }}
              aria-label={dotDetails(peer.ticker, peer.value)}
              onMouseEnter={() => setActiveDot(peer.ticker)}
              onMouseLeave={() => setActiveDot(null)}
              onFocus={() => setActiveDot(peer.ticker)}
              onBlur={() => setActiveDot(null)}
            />
          ),
        )}
        <button
          type="button"
          className="number-line-dot number-line-dot-company"
          style={{ left: `${place(companyValue)}%` }}
          aria-label={`${companyName}: ${formatValue(companyValue)}`}
          onMouseEnter={() => setActiveDot(companyTicker)}
          onMouseLeave={() => setActiveDot(null)}
          onFocus={() => setActiveDot(companyTicker)}
          onBlur={() => setActiveDot(null)}
        />
      </div>

      {peerTable}

      <div className="number-line-legend">
        <span>{t("numberLine.company", { name: companyName })}</span>
        {enoughPeers && median !== null ? (
          <span>
            <bdi>
              {t("figures.medianRange", {
                median: formatValue(median),
                min: formatValue(min),
                max: formatValue(max),
              })}
            </bdi>
          </span>
        ) : (
          <span>{t("numberLine.insufficientPeers")}</span>
        )}
      </div>

      {trailValues.length > 0 ? (
        <svg
          className="number-line-sparkline"
          viewBox="0 0 100 100"
          preserveAspectRatio="none"
          role="img"
          aria-label={t("numberLine.trail5y")}
        >
          {trailValues.length === 1 ? (
            // A one-point polyline draws nothing, so a single trail value
            // gets a visible marker instead, centred on the value's height.
            <circle cx={50} cy={100 - place(trailValues[0])} r={4} />
          ) : (
            <polyline points={sparkPoints} fill="none" />
          )}
        </svg>
      ) : null}

      {activeDot !== null ? (
        <p role="status" className="number-line-tooltip">
          {activeDot === companyTicker
            ? tooltipDetails(companyName, companyValue)
            : activePeer !== null && activePeer.value !== null
              ? tooltipDetails(activePeer.ticker, activePeer.value)
              : null}
        </p>
      ) : null}
    </div>
  );
}
