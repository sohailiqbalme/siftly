import { normalizeLanguage } from "@siftly/i18n";

/**
 * Pick the degraded-search notice in the current language (BUG-02).
 * The backend search response carries the same notice twice —
 * `notice` in English and `notice_ur` in Urdu — saying what could
 * not be checked and that the results may be incomplete. Show the
 * current language's text, fall back to the other language when
 * that one is missing or blank, and return null when neither is
 * present so no empty banner renders.
 */
export function localizedSearchNotice(
  notice: string | null | undefined,
  noticeUr: string | null | undefined,
  language: string | undefined,
): string | null {
  const english = notice && notice.trim() !== "" ? notice : null;
  const urdu = noticeUr && noticeUr.trim() !== "" ? noticeUr : null;
  return normalizeLanguage(language) === "ur" ? (urdu ?? english) : (english ?? urdu);
}
