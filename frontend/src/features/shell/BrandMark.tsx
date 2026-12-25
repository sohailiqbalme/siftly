import type { MouseEvent } from "react";
import { useTranslation } from "react-i18next";

/** Folded S brand mark on a 40px lime tile with obsidian S geometry. */
export function FoldedSIcon({ size = 40 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 42 42"
      aria-hidden="true"
      className="brand-tile-svg"
    >
      <rect width="42" height="42" rx="13" fill="#ccff00" />
      <path
        d="M10 17 23 9l10 5-6 4-4-2-6 4 10 5-6 4-11-6zm22 2v6l-13 8-9-5 5-3 4 2z"
        fill="#101300"
      />
    </svg>
  );
}

/** Primary brand link: folded S on lime + Space Grotesk wordmark. */
export function BrandMark({ onHome, size = 39 }: { onHome?: () => void; size?: number }) {
  const { t } = useTranslation();
  const handleClick = (event: MouseEvent<HTMLAnchorElement>) => {
    if (
      !onHome ||
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      event.button !== 0
    ) {
      return;
    }
    event.preventDefault();
    onHome();
  };

  if (!onHome) {
    return (
      <span className="brand-mark">
        <FoldedSIcon size={size} />
        <span className="brand-mark-text">{t("brand.name")}</span>
      </span>
    );
  }

  return (
    <a
      href="#/"
      className="brand-mark"
      aria-label={`${t("brand.name")} — ${t("nav.home")}`}
      onClick={handleClick}
    >
      <FoldedSIcon size={size} />
      <span className="brand-mark-text">{t("brand.name")}</span>
    </a>
  );
}
