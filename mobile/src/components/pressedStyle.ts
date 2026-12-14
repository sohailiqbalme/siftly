/** Shared pressed feedback for the main buttons: a plain opacity dip
 * while the finger is down, so every Pressable answers the same way. */
export function pressedStyle(pressed: boolean): { opacity: number } | null {
  return pressed ? { opacity: 0.7 } : null;
}
