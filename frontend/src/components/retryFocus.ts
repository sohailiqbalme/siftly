/**
 * Keyboard-focus preservation across a Retry.
 *
 * Clicking Retry usually unmounts the error state (loading skeleton,
 * then fresh content or a fresh error), which drops focus to <body>
 * and loses the keyboard user's place. Screens mark the region the
 * retry reloads with `data-retry-focus="<key>"` and `tabIndex={-1}`
 * (its heading, in every state: loading, error and loaded). After a
 * retry click this watches for that region: whenever focus has been
 * dropped to <body> and a same-key region exists, focus moves to it.
 * If the user deliberately focuses something else, watching stops —
 * focus is never yanked away from a place the user chose.
 */
export function focusAfterRetry(key: string): void {
  if (typeof document === "undefined" || typeof MutationObserver === "undefined") return;
  const escaped =
    typeof CSS !== "undefined" && typeof CSS.escape === "function"
      ? CSS.escape(key)
      : key.replace(/["\\]/g, "\\$&");
  const selector = `[data-retry-focus="${escaped}"]`;
  let observer: MutationObserver | null = null;
  // Bounded watch: a retry that never resolves must not watch forever.
  const timer = window.setTimeout(() => stop(), 35_000);
  function stop(): void {
    observer?.disconnect();
    observer = null;
    window.clearTimeout(timer);
  }
  const tryFocus = (): boolean => {
    const active = document.activeElement;
    if (active !== null && active !== document.body) {
      // Focus is somewhere deliberate (or already on the region).
      if (active.matches?.(selector)) return false;
      stop();
      return true;
    }
    const target = document.querySelector<HTMLElement>(selector);
    if (target) target.focus({ preventScroll: true });
    return false;
  };
  observer = new MutationObserver(() => {
    tryFocus();
  });
  observer.observe(document.body, { childList: true, subtree: true });
  // The region may already be in its next state synchronously.
  window.requestAnimationFrame(() => {
    tryFocus();
  });
}
