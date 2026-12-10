/**
 * Number formatting for the v3 screens. Every number is set in the display
 * face with tabular figures (see index.css `.number`). Values are formatted
 * with en-US digits in both languages so a figure reads the same in
 * English and Urdu.
 */

const plain = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const oneDecimal = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});
const grouped = new Intl.NumberFormat("en-US");
const zeroDecimals = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
});
const twoDecimals = new Intl.NumberFormat("en-US", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

/** A plain number, e.g. a P/E ratio. */
export function formatNumber(value: number, decimals = 1): string {
  if (decimals === 1) return oneDecimal.format(value);
  if (decimals === 0) return zeroDecimals.format(value);
  if (decimals === 2) return twoDecimals.format(value);
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(value);
}

/** A price, e.g. $123.45. */
export function formatPrice(value: number): string {
  return `$${plain.format(value)}`;
}

/**
 * A market cap in millions of dollars, e.g. $987,654M for 987654.
 */
export function formatMarketCapMillions(value: number): string {
  return `$${grouped.format(value)}M`;
}

/** A percent, e.g. a growth rate. */
export function formatPercent(value: number): string {
  return `${oneDecimal.format(value)}%`;
}
