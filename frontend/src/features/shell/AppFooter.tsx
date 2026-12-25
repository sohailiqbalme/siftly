import type { MouseEvent } from "react";
import { useTranslation } from "react-i18next";
import { normalizeLanguage } from "@siftly/i18n";
import type { ThemeMode } from "../../theme/tokens";
import { BrandMark } from "./BrandMark";
import { NavSvg } from "./NavSvg";
import { hashForView, type View } from "./views";

function FooterLink({
  label,
  view,
  surfaceSlug,
  onNavigate,
  onOpenSurface,
}: {
  label: string;
  view: View;
  surfaceSlug?: string;
  onNavigate: (view: View) => void;
  onOpenSurface?: (slug: string) => void;
}) {
  const href = hashForView(view, surfaceSlug ?? null);
  const handleClick = (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) {
      return;
    }
    event.preventDefault();
    if (view === "workspace" && onOpenSurface) {
      onOpenSurface(surfaceSlug ?? "");
    } else {
      onNavigate(view);
    }
  };
  return (
    <a href={href} className="footer-nav-link" onClick={handleClick}>
      {label}
    </a>
  );
}

/**
 * FE-06 Footer:
 * - "marketing" variant on Landing: concave midnight band (#080908), faint SIFTLY
 *   watermark, indigo glow, "What will you check?" closing action, 3 link columns,
 *   language/theme/coverage controls, and Back to top.
 * - "compact" variant inside research/app views: single clean reference band without
 *   the giant watermark or repeated marketing pitch.
 */
export function AppFooter({
  onNavigate,
  onOpenSurface,
  onExplore,
  variant = "compact",
  theme,
  onToggleTheme,
}: {
  onNavigate: (view: View) => void;
  onOpenSurface?: (slug: string) => void;
  onExplore?: () => void;
  variant?: "marketing" | "compact";
  theme?: ThemeMode;
  onToggleTheme?: () => void;
}) {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);

  const scrollToTop = () => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  if (variant === "compact") {
    return (
      <footer className="compact-footer">
        <div className="compact-footer-inner">
          <div className="compact-footer-brand">
            <BrandMark size={28} onHome={() => onNavigate("landing")} />
            <span className="muted small">{t("shell.compactFooterNote")}</span>
          </div>
          <nav className="compact-footer-links" aria-label={t("footer.legal")}>
            <FooterLink
              label={t("footer.sources")}
              view="sources"
              onNavigate={onNavigate}
              onOpenSurface={onOpenSurface}
            />
            <FooterLink
              label={t("footer.docs")}
              view="docs"
              onNavigate={onNavigate}
              onOpenSurface={onOpenSurface}
            />
            <FooterLink
              label={t("footer.about")}
              view="about"
              onNavigate={onNavigate}
              onOpenSurface={onOpenSurface}
            />
            <FooterLink
              label={t("footer.privacy")}
              view="legal-privacy"
              onNavigate={onNavigate}
              onOpenSurface={onOpenSurface}
            />
            <FooterLink
              label={t("footer.terms")}
              view="legal-terms"
              onNavigate={onNavigate}
              onOpenSurface={onOpenSurface}
            />
            <FooterLink
              label={t("footer.disclosures")}
              view="legal-disclosures"
              onNavigate={onNavigate}
              onOpenSurface={onOpenSurface}
            />
            <FooterLink
              label={t("footer.contact")}
              view="workspace"
              surfaceSlug="contact-support"
              onNavigate={onNavigate}
              onOpenSurface={onOpenSurface}
            />
          </nav>
        </div>
      </footer>
    );
  }

  return (
    <footer className="marketing-footer">
      <div className="closing-band">
        <div className="footer-watermark" aria-hidden="true">
          SIFTLY
        </div>
        <div className="in spread closing-inner">
          <h2>
            {t("cover.fe06ClosingPrefix")} <em>{t("cover.fe06ClosingEmphasis")}</em>
          </h2>
          <button
            type="button"
            className="primary-cta"
            onClick={() => (onExplore ? onExplore() : onNavigate("search"))}
          >
            <span>{t("cover.fe06ExploreSiftly")}</span>
            <NavSvg name="arrow-up-right" size={18} />
          </button>
        </div>
      </div>

      <div className="in footer-links">
        <div className="footer-brand-col">
          <BrandMark size={39} onHome={() => onNavigate("landing")} />
          <p>{t("footer.educationalTagline")}</p>
          <p className="small">{t("app.educationalNotice")}</p>
        </div>

        <nav aria-label={t("footer.researchCol")}>
          <p className="mono footer-col-heading">{t("footer.researchCol")}</p>
          <ul className="footer-col-list">
            <li>
              <FooterLink
                label={t("nav.pakistanCol")}
                view="workspace"
                surfaceSlug="psx-overview"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("nav.unitedStatesCol")}
                view="market"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("footer.peers")}
                view="peers"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("footer.companies")}
                view="companies"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
          </ul>
        </nav>

        <nav aria-label={t("footer.learn")}>
          <p className="mono footer-col-heading">{t("footer.learn")}</p>
          <ul className="footer-col-list">
            <li>
              <FooterLink
                label={t("cover.fe06SecondaryCta")}
                view="docs"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("footer.sources")}
                view="sources"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("footer.learnPath")}
                view="learn"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("nav.workspace")}
                view="workspace"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
          </ul>
        </nav>

        <nav aria-label={t("footer.siftlyCol")}>
          <p className="mono footer-col-heading">{t("footer.siftlyCol")}</p>
          <ul className="footer-col-list">
            <li>
              <FooterLink
                label={t("footer.about")}
                view="about"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("footer.privacy")}
                view="legal-privacy"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("footer.terms")}
                view="legal-terms"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("footer.disclosures")}
                view="legal-disclosures"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
            <li>
              <FooterLink
                label={t("footer.contact")}
                view="workspace"
                surfaceSlug="contact-support"
                onNavigate={onNavigate}
                onOpenSurface={onOpenSurface}
              />
            </li>
          </ul>
        </nav>
      </div>

      <div className="in footer-bottom tiny">
        <span>{t("footer.copyright")}</span>
        <div className="footer-bottom-actions">
          <button
            type="button"
            className="footer-utility-btn"
            onClick={() => void i18n.changeLanguage(activeLanguage === "en" ? "ur" : "en")}
          >
            {activeLanguage === "en" ? t("shell.languageUr") : t("shell.languageEn")}
          </button>
          {onToggleTheme && theme ? (
            <button type="button" className="footer-utility-btn" onClick={onToggleTheme}>
              {theme === "dark" ? t("common.themeLight") : t("common.themeDark")}
            </button>
          ) : null}
          <FooterLink
            label={t("footer.sourceCoverage")}
            view="sources"
            onNavigate={onNavigate}
            onOpenSurface={onOpenSurface}
          />
          <button type="button" className="footer-utility-btn" onClick={scrollToTop}>
            {t("footer.backToTop")} ↑
          </button>
        </div>
      </div>
    </footer>
  );
}
