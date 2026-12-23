/**
 * @siftly/shared: platform-independent logic used by both the web app
 * (frontend/) and the mobile app (mobile/), so it exists exactly once.
 * One file, one job, grouped by feature: api/ (backend payload parsing
 * and source-status derivation), formatting/ (locale date formatting),
 * i18n/ (i18next initialisation with the @siftly/i18n EN/UR bundles).
 * Anything that renders, or that only one platform needs, stays in that
 * platform's own src/.
 */
export {
  KNOWN_MACRO_REASON_CODES,
  normalizeMacroReasonCode,
  parseMacroPayload,
  type BackendMacroPayload,
  type MacroData,
  type MacroIndicator,
  type MacroUnavailable,
} from "./api/macroPayload";
export {
  sourceConfigFromHealth,
  sourceStatusFor,
  type SourceConfigValue,
  type SourceStatus,
} from "./api/sourceStatus";
export { localizedSearchNotice } from "./api/searchNotice";
export { formatIsoDate } from "./formatting/formatDate";
export { initI18n } from "./i18n/initI18n";
