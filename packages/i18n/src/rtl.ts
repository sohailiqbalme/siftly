export type SupportedLanguage = "en" | "ur";

export function normalizeLanguage(language: string | undefined): SupportedLanguage {
  return language === "ur" ? "ur" : "en";
}

export function isRtlLanguage(language: string | undefined): boolean {
  return normalizeLanguage(language) === "ur";
}

export function getTextDirection(language: string | undefined): "rtl" | "ltr" {
  return isRtlLanguage(language) ? "rtl" : "ltr";
}
