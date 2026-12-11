import { useTranslation } from "react-i18next";
import { LeafMark } from "../shell/LeafMark";
import type { View } from "../shell/views";

/** Honest Not-available page for views whose real content lands in a
 * later phase (Learn T13, Legal/About T14). It names what is missing
 * and offers a real next step — never a blank page, never invented
 * content presented as finished. */
export function PlaceholderPage({
  titleKey,
  bodyKey,
  missingKey,
  onNavigate,
  onRetry,
}: {
  titleKey: string;
  bodyKey: string;
  missingKey: string;
  onNavigate: (view: View) => void;
  onRetry?: () => void;
}) {
  const { t } = useTranslation();
  return (
    <section className="screen placeholder-page panel stack" aria-label={t(titleKey)}>
      <LeafMark size={34} />
      <h2 className="screen-heading">{t(titleKey)}</h2>
      <p>{t(bodyKey)}</p>
      <p role="status" className="honest-note">
        {t("analysis.notAvailable")} — {t(missingKey)}
      </p>
      <div className="row">
        {onRetry ? (
          <button type="button" className="btn-accent" onClick={onRetry}>
            {t("placeholder.retry")}
          </button>
        ) : null}
        <button type="button" className="btn-ghost" onClick={() => onNavigate("docs")}>
          {t("placeholder.goDocs")}
        </button>
        <button type="button" className="btn-ghost" onClick={() => onNavigate("landing")}>
          {t("placeholder.goHome")}
        </button>
      </div>
    </section>
  );
}

export function NotFoundPage({ onNavigate }: { onNavigate: (view: View) => void }) {
  const { t } = useTranslation();
  return (
    <section className="screen not-found panel" aria-label={t("notFound.title")}>
      <p className="not-found-code">{t("notFound.code")}</p>
      <h2 className="screen-heading">{t("notFound.title")}</h2>
      <p className="muted">{t("notFound.body")}</p>
      <button type="button" className="btn-accent" onClick={() => onNavigate("landing")}>
        {t("notFound.home")}
      </button>
    </section>
  );
}
