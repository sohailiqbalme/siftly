import { useTranslation } from "react-i18next";
import { Icon } from "../../components/Icon";
import type { UserProfile } from "../auth/authClient";

/** Public cover page (FR-20): project info, how it works, limits and the
 * educational notice. Deep analysis stays behind login. */
export function CoverPage({
  user,
  onGoToLogin,
  onGoToSearch,
}: {
  user?: UserProfile | null;
  onGoToLogin: () => void;
  onGoToSearch: () => void;
}) {
  const { t } = useTranslation();
  const steps = t("cover.howSteps", { returnObjects: true }) as unknown as string[];
  return (
    <section aria-label={t("cover.heading")}>
      <h2>{t("cover.heading")}</h2>
      <p>{t("app.subtitle")}</p>

      <h3>{t("cover.projectHeading")}</h3>
      <p>{t("cover.projectText")}</p>

      <h3>{t("cover.whatHeading")}</h3>
      <p>{t("cover.whatText")}</p>

      <h3>{t("cover.howHeading")}</h3>
      <ol>
        {steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>

      <h3>{t("cover.limitsHeading")}</h3>
      <p>{t("cover.limitsText")}</p>
      <p role="note">{t("app.educationalNotice")}</p>

      {user ? (
        <>
          <h3>{t("cover.loginHeading")}</h3>
          <p>{t("cover.signedInText", { name: user.name })}</p>
          <button type="button" onClick={onGoToSearch}>
            <Icon name="search" /> {t("nav.search")}
          </button>
        </>
      ) : (
        <>
          <h3>{t("cover.loginHeading")}</h3>
          <p>{t("cover.loginText")}</p>
          <button type="button" onClick={onGoToLogin}>
            <Icon name="user" /> {t("auth.signIn")}
          </button>
        </>
      )}
    </section>
  );
}
