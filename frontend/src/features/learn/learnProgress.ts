/** Learn progress lives on this device only (localStorage), like the
 * theme/language/watchlist preferences. There is no lesson-progress
 * endpoint, so nothing here is sent to the server or tied to an
 * account — the Learn page says so in plain words. */
const KEY = "siftly-learn-progress";

export function readLearnProgress(): string[] {
  try {
    const parsed: unknown = JSON.parse(window.localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(parsed)
      ? parsed.filter((item): item is string => typeof item === "string")
      : [];
  } catch {
    return [];
  }
}

export function writeLearnProgress(doneLessonIds: string[]): void {
  try {
    window.localStorage.setItem(KEY, JSON.stringify(doneLessonIds));
  } catch {
    // Private mode: progress simply does not persist on this device.
  }
}

export function clearLearnProgress(): void {
  try {
    window.localStorage.removeItem(KEY);
  } catch {
    // Private mode: nothing was stored.
  }
}
