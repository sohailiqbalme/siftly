import { useEffect } from "react";
import { useTranslation } from "react-i18next";
import { getTextDirection, normalizeLanguage } from "@siftly/i18n";
import { AuthWorkspace } from "./features/auth/AuthWorkspace";

export default function App() {
  const { t, i18n } = useTranslation();
  const activeLanguage = normalizeLanguage(i18n.language);

  useEffect(() => {
    document.documentElement.dir = getTextDirection(activeLanguage);
    document.documentElement.lang = activeLanguage;
  }, [activeLanguage]);

  const switchLanguage = () => {
    const nextLanguage = activeLanguage === "en" ? "ur" : "en";
    document.documentElement.dir = getTextDirection(nextLanguage);
    document.documentElement.lang = nextLanguage;
    void i18n.changeLanguage(nextLanguage);
  };

  return (
    <main>
      <header>
        <h1>{t("app.title")}</h1>
        <p>{t("app.subtitle")}</p>
        <button type="button" onClick={switchLanguage}>
          {t("app.switchLanguage")}
        </button>
      </header>
      <AuthWorkspace />
    </main>
  );
}
