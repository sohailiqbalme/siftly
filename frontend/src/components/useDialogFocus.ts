import { useEffect, useRef, type RefObject } from "react";

const FOCUSABLE_SELECTOR = [
  "a[href]",
  "button:not([disabled])",
  "input:not([disabled]):not([type='hidden'])",
  "select:not([disabled])",
  "textarea:not([disabled])",
  "[tabindex]:not([tabindex='-1'])",
].join(", ");

function focusableElements(container: HTMLElement): HTMLElement[] {
  return Array.from(container.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR)).filter(
    (element) => element.tabIndex >= 0 && element.closest("[hidden]") === null,
  );
}

/**
 * Focus behaviour for one modal dialog: on open, remember the element
 * that opened it and move focus inside (the given initial element, else
 * the first focusable element, else the dialog itself); Tab and
 * Shift+Tab cycle inside; Escape closes; on close, focus returns to
 * the opener when it is still on the page. Attach the returned ref to
 * the dialog element (give it tabIndex={-1} so it can take focus when
 * it has no focusable children).
 */
export function useDialogFocus<T extends HTMLElement>(
  onClose: () => void,
  options?: {
    /** Pass false while the dialog is not rendered (conditional dialogs). */
    open?: boolean;
    /** Element to focus on open instead of the first focusable one. */
    initialFocusRef?: RefObject<HTMLElement | null>;
  },
): RefObject<T | null> {
  const dialogRef = useRef<T>(null);
  const onCloseRef = useRef(onClose);
  const initialFocusRef = options?.initialFocusRef;
  const open = options?.open ?? true;

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) return;
    const dialog = dialogRef.current;
    if (!dialog) return;
    const opener =
      document.activeElement instanceof HTMLElement && document.activeElement !== document.body
        ? document.activeElement
        : null;

    const initial = initialFocusRef?.current;
    if (initial && dialog.contains(initial)) {
      initial.focus();
    } else {
      (focusableElements(dialog)[0] ?? dialog).focus();
    }

    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        event.stopPropagation();
        onCloseRef.current();
        return;
      }
      if (event.key !== "Tab") return;
      const focusable = focusableElements(dialog);
      if (focusable.length === 0) {
        event.preventDefault();
        dialog.focus();
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const active = document.activeElement;
      if (event.shiftKey) {
        if (active === first || !dialog.contains(active)) {
          event.preventDefault();
          last.focus();
        }
      } else if (active === last || !dialog.contains(active)) {
        event.preventDefault();
        first.focus();
      }
    };

    document.addEventListener("keydown", onKeyDown, true);
    return () => {
      document.removeEventListener("keydown", onKeyDown, true);
      if (opener && opener.isConnected && !opener.hasAttribute("disabled")) {
        opener.focus();
      }
    };
  }, [open, initialFocusRef]);

  return dialogRef;
}
