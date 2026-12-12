import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import { resources } from "@siftly/i18n";

/**
 * Initialise the shared i18next instance with the EN/UR bundles from
 * @siftly/i18n. Web and mobile call this once at startup (tests call it
 * before rendering); repeat calls return the already-initialised
 * instance unchanged, so a later call never resets the language the
 * user or a test has switched to. The bundles themselves stay in
 * @siftly/i18n — this file only wires them into i18next.
 */
export function initI18n(): typeof i18n {
  if (!i18n.isInitialized) {
    void i18n.use(initReactI18next).init({
      resources,
      lng: "en",
      fallbackLng: "en",
      interpolation: { escapeValue: false },
    });
  }
  return i18n;
}
