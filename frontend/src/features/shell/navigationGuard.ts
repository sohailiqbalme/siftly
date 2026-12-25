/** One navigation decision point for unsaved work.
 *
 * A screen with a dirty draft registers a guard. App consults it
 * before unmounting anything — sidebar, footer, top bar, palette,
 * bottom menu and programmatic navigation all pass through here —
 * so no entry point can silently discard a draft. The guard shows
 * its own keep-editing/discard dialog and returns true when it has
 * intercepted; discard runs the supplied proceed callback once.
 * Mandatory sign-out and session expiry bypass the guard in App.
 */

export type NavigationGuard = (destinationHash: string, proceed: () => void) => boolean;

let activeGuard: NavigationGuard | null = null;
let allowedHash: string | null = null;

export function registerNavigationGuard(guard: NavigationGuard): () => void {
  activeGuard = guard;
  return () => {
    if (activeGuard === guard) activeGuard = null;
  };
}

export function clearNavigationGuard(): void {
  activeGuard = null;
}

/** Ask the guard about leaving for `destinationHash`. Returns true
 * when the guard intercepted and will call `proceed` on discard. */
export function requestNavigation(destinationHash: string, proceed: () => void): boolean {
  if (!activeGuard) return false;
  return activeGuard(destinationHash, proceed);
}

export function isNavigationGuarded(): boolean {
  return activeGuard !== null;
}

/** The next hashchange to this destination was already approved by
 * a discard decision; App must not re-block it. */
export function allowNextNavigation(destinationHash: string): void {
  allowedHash = destinationHash;
}

export function consumeAllowedNavigation(destinationHash: string): boolean {
  if (allowedHash !== destinationHash) return false;
  allowedHash = null;
  return true;
}

/** Monotonic index stamped into history.state for the entry the app
 * is currently showing. A dirty screen's Back/Forward guard compares
 * the destination entry's index with this to restore its own entry
 * with history.back()/forward() instead of pushing a duplicate or
 * rewriting (and trapping) the destination entry. */
let currentHistoryIndex: number | null = null;

export function noteHistoryIndex(index: number): void {
  currentHistoryIndex = index;
}

export function getHistoryIndex(): number | null {
  return currentHistoryIndex;
}

export function historyIndexOf(state: unknown): number | null {
  if (state && typeof state === "object" && "siftlyIdx" in state) {
    const value = (state as { siftlyIdx?: unknown }).siftlyIdx;
    return typeof value === "number" ? value : null;
  }
  return null;
}
