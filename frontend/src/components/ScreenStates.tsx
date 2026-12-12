import { focusAfterRetry } from "./retryFocus";

/**
 * Shared screen states (brief section 7). Every screen defines all five:
 * loading (skeleton), empty, error / not available (fail closed, with
 * Retry), offline (banner), rate-limited / locked. All visible strings
 * are passed in translated by the screen, so these components hold no
 * user-facing text of their own.
 */

/** Loading: skeleton panels in the shape of the real content. The label
 * is translated by the caller when it has one; it stays optional with
 * the plain "Loading" default so screens without a label keep working. */
export function LoadingSkeleton({ lines, label = "Loading" }: { lines: number; label?: string }) {
  return (
    <div role="status" aria-label={label} className="stack">
      {Array.from({ length: lines }, (_, index) => (
        <div key={index} className="skeleton" />
      ))}
    </div>
  );
}

/** Empty: a plain sentence plus one action. */
export function EmptyState({
  message,
  actionLabel,
  onAction,
}: {
  message: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  return (
    <div className="panel">
      <p role="status">{message}</p>
      {actionLabel && onAction ? (
        <button type="button" onClick={onAction}>
          {actionLabel}
        </button>
      ) : null}
    </div>
  );
}

/**
 * Error / not available (fail closed): a plain sentence, the request id in
 * small print, and a Retry button. Never a guessed number, never a stale
 * number without its date, never a silent blank.
 */
export function ErrorState({
  message,
  requestId,
  retryLabel,
  onRetry,
  retryFocusKey,
}: {
  message: string;
  requestId?: string;
  retryLabel?: string;
  onRetry?: () => void;
  /** Key of the region this retry reloads (data-retry-focus), so
   * keyboard focus lands there instead of dropping to <body>. */
  retryFocusKey?: string;
}) {
  return (
    <div className="panel">
      <p role="alert">{message}</p>
      {requestId && requestId !== "-" ? (
        <p>
          <small>{requestId}</small>
        </p>
      ) : null}
      {retryLabel && onRetry ? (
        <button
          type="button"
          onClick={() => {
            onRetry();
            if (retryFocusKey) focusAfterRetry(retryFocusKey);
          }}
        >
          {retryLabel}
        </button>
      ) : null}
    </div>
  );
}

/** Offline: banner at the top of the screen. */
export function OfflineBanner({ message }: { message: string }) {
  return (
    <p role="status" className="offline-banner">
      {message}
    </p>
  );
}

/** Rate-limited / locked: the backend's message, shown as-is. */
export function RateLimitedState({ message }: { message: string }) {
  return (
    <div className="panel">
      <p role="alert">{message}</p>
    </div>
  );
}
