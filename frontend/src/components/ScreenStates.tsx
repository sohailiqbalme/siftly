import { useEffect, useState } from "react";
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
 * the plain "Loading" default so screens without a label keep working.
 * aria-busy + role="status" tell assistive tech the region is loading;
 * the decorative bars themselves are hidden from it. */
export function LoadingSkeleton({ lines, label = "Loading" }: { lines: number; label?: string }) {
  return (
    <div role="status" aria-busy="true" aria-label={label} className="stack">
      {Array.from({ length: lines }, (_, index) => (
        <div key={index} className="skeleton" aria-hidden="true" />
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

/** The slice of an ApiError these states need to spot a 429. Structural,
 * so callers can pass the error itself without this file importing the
 * API client. */
export interface RateLimitInfo {
  status?: number;
  code?: string;
  retryAfterSeconds?: number | null;
}

function isRateLimited(error: RateLimitInfo | null | undefined): boolean {
  return error?.status === 429 || error?.code === "rate_limited";
}

/** Seconds left of a server-asked wait, ticking down once a second.
 * Zero when there is no wait (or it has passed), so Retry re-enables
 * itself instead of letting the user hammer a rate-limited backend. */
function useRetryCountdown(retryAfterSeconds: number | null | undefined): number {
  const [remaining, setRemaining] = useState(() =>
    retryAfterSeconds && retryAfterSeconds > 0 ? Math.ceil(retryAfterSeconds) : 0,
  );
  useEffect(() => {
    if (remaining <= 0) return;
    const timer = window.setTimeout(() => setRemaining((left) => Math.max(0, left - 1)), 1000);
    return () => window.clearTimeout(timer);
  }, [remaining]);
  return remaining;
}

interface RetryWaitProps {
  /** The error behind this state; a 429 turns on the wait handling. */
  error?: RateLimitInfo | null;
  /** Seconds to wait before retrying (overrides error.retryAfterSeconds). */
  retryAfterSeconds?: number | null;
  /** Translated "wait N seconds" line, given the seconds left. */
  waitMessage?: (seconds: number) => string;
  /** Translated "Retry in N seconds" button label while waiting. */
  retryInLabel?: (seconds: number) => string;
}

/**
 * Error / not available (fail closed): a plain sentence, the request id in
 * small print, and a Retry button. Never a guessed number, never a stale
 * number without its date, never a silent blank.
 *
 * When the error is a 429, the state also shows how long to wait and
 * keeps Retry disabled until that wait has passed.
 */
export function ErrorState({
  message,
  requestId,
  retryLabel,
  onRetry,
  retryFocusKey,
  error,
  retryAfterSeconds,
  waitMessage,
  retryInLabel,
}: {
  message: string;
  requestId?: string;
  retryLabel?: string;
  onRetry?: () => void;
  /** Key of the region this retry reloads (data-retry-focus), so
   * keyboard focus lands there instead of dropping to <body>. */
  retryFocusKey?: string;
} & RetryWaitProps) {
  const rateLimited = isRateLimited(error);
  const waitSeconds = rateLimited ? (retryAfterSeconds ?? error?.retryAfterSeconds) : null;
  const remaining = useRetryCountdown(waitSeconds);
  const waiting = remaining > 0;
  return (
    <div className="panel">
      <p role="alert">{message}</p>
      {rateLimited && waiting && waitMessage ? <p role="status">{waitMessage(remaining)}</p> : null}
      {requestId && requestId !== "-" ? (
        <p>
          <small>{requestId}</small>
        </p>
      ) : null}
      {retryLabel && onRetry ? (
        <button
          type="button"
          disabled={waiting}
          onClick={() => {
            onRetry();
            if (retryFocusKey) focusAfterRetry(retryFocusKey);
          }}
        >
          {waiting && retryInLabel ? retryInLabel(remaining) : retryLabel}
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

/** Rate-limited / locked: the backend's message, shown as-is, plus the
 * exact wait when the server sent one. Retry (when offered) stays
 * disabled until the wait has passed. */
export function RateLimitedState({
  message,
  retryLabel,
  onRetry,
  error,
  retryAfterSeconds,
  waitMessage,
  retryInLabel,
}: {
  message: string;
  retryLabel?: string;
  onRetry?: () => void;
} & RetryWaitProps) {
  const waitSeconds = retryAfterSeconds ?? error?.retryAfterSeconds;
  const remaining = useRetryCountdown(waitSeconds);
  const waiting = remaining > 0;
  return (
    <div className="panel">
      <p role="alert">{message}</p>
      {waiting && waitMessage ? <p role="status">{waitMessage(remaining)}</p> : null}
      {retryLabel && onRetry ? (
        <button type="button" disabled={waiting} onClick={onRetry}>
          {waiting && retryInLabel ? retryInLabel(remaining) : retryLabel}
        </button>
      ) : null}
    </div>
  );
}
