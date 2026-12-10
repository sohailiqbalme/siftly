import { useState } from "react";
import { useTranslation } from "react-i18next";
import type { PeerPoint } from "../api/types";
import { hasEnoughPeers, position } from "./numberLineMath";
import { EvidenceChip } from "./EvidenceChip";

/**
 * One metric as a horizontal number line (brief section 3). Each peer is a
 * small dot, the viewed company is a larger dot, an amber line marks the
 * peer median, the full peer range is a faint band behind the dots, and the
 * company's dot carries five small fading dots behind it for the last five
 * years (oldest faintest). On phones the trail becomes a small "5Y"
 * sparkline under the value instead of dots on the line.
 *
 * Fail closed: no company value renders "Not available"; fewer than three
 * peers renders "insufficient peers" with no median line.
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
}) {
  const { t } = useTranslation();
  const [activeDot, setActiveDot] = useState<string | null>(null);

  if (companyValue === null || min === null || max === null) {
    return (
      <div className="panel number-line">
        <h3>{label}</h3>
        <p role="status">{t("numberLine.notAvailable")}</p>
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

  const dotDetails = (ticker: string, value: number | null): string => {
    if (value === null) return `${ticker}: ${t("numberLine.notAvailable")}`;
    return `${ticker}: ${formatValue(value)}`;
  };

  const trailValues = trail.filter((value): value is number => value !== null);
  const sparkPoints = trailValues
    .map(
      (value, index) =>
        `${(index / Math.max(1, trailValues.length - 1)) * 100},${100 - place(value)}`,
    )
    .join(" ");

  return (
    <div className="panel number-line">
      <h3>{label}</h3>
      <p>
        <span className="number number-line-value">{formatValue(companyValue)}</span>{" "}
        <EvidenceChip source={source} filedDate={filedDate} onOpen={onOpenEvidence} />
      </p>

      <div
        className="number-line-track"
        role="img"
        aria-label={t("numberLine.ariaLabel", { label })}
      >
        <div
          className="number-line-band"
          style={{ left: `${place(min)}%`, width: `${place(max) - place(min)}%` }}
        />
        {enoughPeers && median !== null ? (
          <div
            className="number-line-median"
            style={{ left: `${place(median)}%` }}
            aria-label={t("numberLine.peerMedian")}
          />
        ) : null}
        {trail.map((value, index) =>
          value === null ? null : (
            <span
              key={`trail-${index}`}
              className="number-line-trail-dot"
              style={{ left: `${place(value)}%`, opacity: 0.2 + 0.15 * index }}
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

      <div className="number-line-legend">
        <span>{t("numberLine.company", { name: companyName })}</span>
        {enoughPeers && median !== null ? (
          <span>
            {t("numberLine.peerMedian")}: {formatValue(median)}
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
          aria-label={t("numberLine.trail5y")}
        >
          <polyline points={sparkPoints} fill="none" />
        </svg>
      ) : null}

      {activeDot !== null ? (
        <p role="status" className="number-line-tooltip">
          {activeDot === companyTicker
            ? `${companyName}: ${formatValue(companyValue)}`
            : dotDetails(activeDot, peers.find((peer) => peer.ticker === activeDot)?.value ?? null)}
        </p>
      ) : null}
    </div>
  );
}
