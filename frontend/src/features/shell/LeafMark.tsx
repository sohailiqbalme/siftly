import { useTranslation } from "react-i18next";

/** Leaf sprig brand mark (brief section 4): stem + three leaves, 1.6px
 * stroke. Used in the lockup, footer sign-off and favicon only — never
 * scattered as decoration. */
export function LeafMark({ size = 34 }: { size?: number }) {
  return (
    <span className="leaf-mark" aria-hidden="true">
      <svg
        width={size}
        height={size}
        viewBox="0 0 32 32"
        fill="none"
        stroke="currentColor"
        strokeWidth={1.6}
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <path d="M16 29 C16 21 16 13 16 4" />
        <path d="M16 11 C11.5 11 8.6 8.2 8 3.6 C12.6 4.2 15.4 7 16 11 Z" />
        <path d="M16 16.5 C20.5 16.5 23.4 13.7 24 9.1 C19.4 9.7 16.6 12.5 16 16.5 Z" />
        <path d="M16 22 C12 22 9.4 19.6 8.8 15.4 C13 15.9 15.5 18.4 16 22 Z" />
      </svg>
    </span>
  );
}

/** Full lockup: leaf above the wordmark, tagline under it, gold rule. */
export function BrandLockup({ onHome }: { onHome?: () => void }) {
  const { t } = useTranslation();
  const content = (
    <>
      <LeafMark size={38} />
      <span className="brand-wordmark">{t("brand.name")}</span>
      <span className="brand-tagline">{t("brand.tagline")}</span>
      <span className="brand-rule" aria-hidden="true">
        <span className="brand-rule-diamond" />
      </span>
    </>
  );
  if (!onHome) {
    return <div className="brand-lockup">{content}</div>;
  }
  return (
    <button type="button" className="brand-lockup" onClick={onHome} aria-label={t("nav.home")}>
      {content}
    </button>
  );
}

/** Compact horizontal lockup for the landing header. */
export function BrandCompact({ onHome }: { onHome: () => void }) {
  const { t } = useTranslation();
  return (
    <button type="button" className="brand-compact" onClick={onHome} aria-label={t("nav.home")}>
      <LeafMark size={28} />
      <span className="brand-wordmark">{t("brand.name")}</span>
    </button>
  );
}
