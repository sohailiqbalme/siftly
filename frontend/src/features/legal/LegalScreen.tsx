import { useTranslation } from "react-i18next";
import type { View } from "../shell/views";

export type LegalPage = "privacy" | "terms" | "disclosures";

const LEGAL_NAV: { page: LegalPage; view: View; labelKey: string }[] = [
  { page: "privacy", view: "legal-privacy", labelKey: "nav.privacy" },
  { page: "terms", view: "legal-terms", labelKey: "nav.terms" },
  { page: "disclosures", view: "legal-disclosures", labelKey: "nav.disclosures" },
];

type LegalSection = { heading: string; body: string };

/** Legal pages (brief 8.11): one shared template — left nav with the
 * active page marked, a document card, and a last-updated date. The
 * text lives in i18n (legal.*, EN + UR) and describes the system as it
 * actually behaves today. */
export function LegalScreen({
  page,
  onNavigate,
}: {
  page: LegalPage;
  onNavigate: (view: View) => void;
}) {
  const { t } = useTranslation();
  const sections = t(`legal.${page}.sections`, {
    returnObjects: true,
  }) as unknown as LegalSection[];

  return (
    <section className="screen legal-layout" aria-label={t(`legal.${page}.title`)}>
      <nav className="glass-panel docs-toc stack" aria-label={t("legal.navHeading")}>
        <p className="panel-heading" aria-hidden="true">
          <strong>{t("legal.navHeading")}</strong>
        </p>
        <ul className="stack legal-nav-list">
          {LEGAL_NAV.map((item) => (
            <li key={item.page}>
              <button
                type="button"
                className="legal-nav-item"
                aria-current={item.page === page ? "page" : undefined}
                onClick={() => onNavigate(item.view)}
              >
                {t(item.labelKey)}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <article className="panel legal-page">
        <h1 className="screen-heading">{t(`legal.${page}.title`)}</h1>
        <p className="muted small">{t("legal.lastUpdated", { date: t("legal.updatedDate") })}</p>
        <p>{t(`legal.${page}.intro`)}</p>
        {sections.map((section) => (
          <section key={section.heading} aria-label={section.heading}>
            <h2>{section.heading}</h2>
            <p>{section.body}</p>
          </section>
        ))}
        <p role="note" className="honest-note">
          {t("app.educationalNotice")}
        </p>
      </article>
    </section>
  );
}
