import { useTranslation } from "react-i18next";
import { formatIsoDate } from "@siftly/shared";
import { plainDisplayText } from "./plainText";

/**
 * Source chip: the source and filing date of a figure, e.g.
 * "10-K · filed 2025-11-03". Clicking it opens the exact filing passage
 * (the screen supplies onOpen). A figure without a source chip is a bug:
 * screens never render a figure without one.
 *
 * No opener, no button: when no screen passes onOpen the chip is a plain
 * span, never a dead focusable control. When an opener exists, the
 * accessible name includes the figure or metric name, so chips for
 * different figures do not all announce the same text.
 */
export function EvidenceChip({
  source,
  filedDate,
  onOpen,
  figureName,
}: {
  source: string;
  filedDate: string | null;
  onOpen?: () => void;
  figureName?: string;
}) {
  const { t, i18n } = useTranslation();
  const cleanSource = plainDisplayText(source) || t("evidence.notAvailable");
  const label =
    filedDate === null
      ? cleanSource
      : `${cleanSource} · ${t("evidence.filed", { date: formatIsoDate(filedDate, i18n.language) })}`;
  if (onOpen === undefined) {
    return <span className="evidence-chip">{label}</span>;
  }
  const accessibleName = figureName === undefined ? label : `${figureName}: ${label}`;
  return (
    <button type="button" className="evidence-chip" onClick={onOpen} aria-label={accessibleName}>
      {label}
    </button>
  );
}
