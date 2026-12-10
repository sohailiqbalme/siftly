/**
 * Number-line math (brief section 3, "number-line atlas"). Pure functions
 * only — no rendering, no side effects. Every metric is a horizontal
 * number line: peer dots, the viewed company as a larger dot, an amber
 * line at the peer median, a faint band for the full peer range, and a
 * five-year trail behind the company's dot.
 */

/** Median of the given values. Null when there are no values. */
export function median(values: number[]): number | null {
  if (values.length === 0) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  if (sorted.length % 2 === 1) return sorted[middle];
  return (sorted[middle - 1] + sorted[middle]) / 2;
}

/** Full peer range (min/max). Null when there are no values. */
export function range(values: number[]): { min: number; max: number } | null {
  if (values.length === 0) return null;
  return { min: Math.min(...values), max: Math.max(...values) };
}

/**
 * Position of a value on the line, 0–1, clamped. When min and max are the
 * same the value sits in the middle.
 */
export function position(value: number, min: number, max: number): number {
  if (min === max) return 0.5;
  return Math.min(1, Math.max(0, (value - min) / (max - min)));
}

/** The last five values of a history, oldest first. Shorter histories are
 * padded at the front with null so the trail always has five slots. */
export function lastFive(values: (number | null)[]): (number | null)[] {
  const tail = values.slice(-5);
  while (tail.length < 5) tail.unshift(null);
  return tail;
}

/** True when a peer comparison has enough peers (MIN_PEERS = 3). */
export function hasEnoughPeers(peerCount: number): boolean {
  return peerCount >= 3;
}
