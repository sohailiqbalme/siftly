import { useTranslation } from "react-i18next";

/**
 * Source chip: the source and filing date of a figure, e.g.
 * "10-K · filed 2025-11-03". Clicking it opens the exact filing passage
 * (the screen supplies onOpen). A figure without a source chip is a bug:
 * screens never render a figure without one.
 */
export function EvidenceChip({
  source,
  filedDate,
  onOpen,
}: {
  source: string;
  filedDate: string | null;
  onOpen?: () => void;
}) {
  const { t } = useTranslation();
  const label =
    filedDate === null ? source : `${source} · ${t("evidence.filed", { date: filedDate })}`;
  return (
    <button type="button" className="evidence-chip" onClick={onOpen} aria-label={label}>
      {label}
    </button>
  );
}
