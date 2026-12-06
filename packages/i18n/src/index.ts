import en from "./en.json";
import ur from "./ur.json";

export { en, ur };
export { getTextDirection, isRtlLanguage, normalizeLanguage, type SupportedLanguage } from "./rtl";

export const resources = {
  en: { translation: en },
  ur: { translation: ur },
} as const;
