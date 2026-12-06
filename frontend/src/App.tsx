import { useTranslation } from "react-i18next";

export default function App() {
  const { t, i18n } = useTranslation();
  const switchLanguage = () => {
    void i18n.changeLanguage(i18n.language === "en" ? "ur" : "en");
  };
  return (
    <main>
      <h1>{t("app.title")}</h1>
      <p>{t("app.subtitle")}</p>
      <button type="button" onClick={switchLanguage}>
        {t("app.switchLanguage")}
      </button>
    </main>
  );
}
