import { useTranslation } from "react-i18next";
import { LeafMark } from "./LeafMark";
import type { View } from "./views";

const COLUMNS: { headingKey: string; links: { view: View; labelKey: string }[] }[] = [
  {
    headingKey: "footer.product",
    links: [
      { view: "market", labelKey: "footer.market" },
      { view: "peers", labelKey: "footer.peers" },
      { view: "companies", labelKey: "footer.companies" },
      { view: "assistant", labelKey: "footer.assistant" },
      { view: "saved", labelKey: "footer.saved" },
    ],
  },
  {
    headingKey: "footer.learn",
    links: [
      { view: "learn", labelKey: "footer.learnPath" },
      { view: "docs", labelKey: "footer.docs" },
      { view: "sources", labelKey: "footer.method" },
    ],
  },
  {
    headingKey: "footer.company",
    links: [
      { view: "about", labelKey: "footer.about" },
      { view: "sources", labelKey: "footer.sources" },
    ],
  },
  {
    headingKey: "footer.legal",
    links: [
      { view: "legal-privacy", labelKey: "footer.privacy" },
      { view: "legal-terms", labelKey: "footer.terms" },
      { view: "legal-disclosures", labelKey: "footer.disclosures" },
    ],
  },
];

/** Footer: brand, link columns, educational notice, sign-off line.
 * Product identity only — no project/team identity (standing rule). */
export function AppFooter({ onNavigate }: { onNavigate: (view: View) => void }) {
  const { t } = useTranslation();
  return (
    <footer className="app-footer">
      <div className="app-footer-inner">
        <div className="footer-grid">
          <div>
            <LeafMark size={30} />
            <p className="brand-wordmark" style={{ fontSize: 18, marginTop: 8 }}>
              {t("brand.name")}
            </p>
            <p className="muted small">{t("brand.motto")}</p>
            <p className="muted small">{t("app.educationalNotice")}</p>
          </div>
          {COLUMNS.map((column) => (
            <nav key={column.headingKey} className="footer-col" aria-label={t(column.headingKey)}>
              <h2>{t(column.headingKey)}</h2>
              <ul>
                {column.links.map((link) => (
                  <li key={`${link.view}-${link.labelKey}`}>
                    <button type="button" onClick={() => onNavigate(link.view)}>
                      {t(link.labelKey)}
                    </button>
                  </li>
                ))}
              </ul>
            </nav>
          ))}
        </div>
        <p className="muted small" style={{ marginTop: 22 }}>
          {t("footer.educational")}
        </p>
        <p className="sign-off">— {t("brand.signOff")} —</p>
      </div>
    </footer>
  );
}
