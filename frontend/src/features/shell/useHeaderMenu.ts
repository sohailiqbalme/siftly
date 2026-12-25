import { useCallback, useEffect, useRef, useState } from "react";
import type { NavGroupKey } from "./menuData";

export type MenuKey = NavGroupKey;

/**
 * Shared disclosure controller for the desktop header mega-menu:
 * - 135ms mouse hover intent before opening
 * - 200ms leave delay so traversing the 8px gap stays open
 * - Click pins an open menu or toggles an already-pinned one
 * - ArrowDown enters the panel, Escape closes and restores focus
 * - Outside pointer/focus closes; stale timers cancel on rapid motion
 */
export function useHeaderMenu() {
  const [active, setActive] = useState<MenuKey | null>(null);
  const activeRef = useRef<MenuKey | null>(null);
  const timer = useRef<number | undefined>(undefined);
  const pinned = useRef(false);
  const trigger = useRef<HTMLButtonElement | null>(null);
  const root = useRef<HTMLElement | null>(null);
  const panel = useRef<HTMLDivElement | null>(null);

  const cancel = useCallback(() => {
    if (timer.current !== undefined) {
      window.clearTimeout(timer.current);
      timer.current = undefined;
    }
  }, []);

  const close = useCallback(
    (restore = false) => {
      cancel();
      pinned.current = false;
      activeRef.current = null;
      setActive(null);
      if (restore) {
        trigger.current?.focus();
      }
    },
    [cancel],
  );

  const open = useCallback(
    (key: MenuKey, el: HTMLButtonElement | null, pin: boolean) => {
      cancel();
      if (el) trigger.current = el;
      pinned.current = pin;
      activeRef.current = key;
      setActive(key);
    },
    [cancel],
  );

  const leave = useCallback(() => {
    cancel();
    if (!pinned.current && !panel.current?.contains(document.activeElement)) {
      timer.current = window.setTimeout(() => close(false), 200);
    }
  }, [cancel, close]);

  useEffect(() => {
    const onOutside = (event: Event) => {
      if (root.current && !root.current.contains(event.target as Node)) {
        close(false);
      }
    };
    const onResize = () => {
      if (window.innerWidth <= 930) {
        close(false);
      }
    };
    const onEscape = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape" && activeRef.current !== null) {
        close(true);
      }
    };
    document.addEventListener("pointerdown", onOutside);
    document.addEventListener("focusin", onOutside);
    document.addEventListener("keydown", onEscape);
    window.addEventListener("resize", onResize);
    return () => {
      cancel();
      document.removeEventListener("pointerdown", onOutside);
      document.removeEventListener("focusin", onOutside);
      document.removeEventListener("keydown", onEscape);
      window.removeEventListener("resize", onResize);
    };
  }, [cancel, close]);

  function bindings(key: MenuKey) {
    return {
      "aria-expanded": active === key,
      "aria-controls": "primary-disclosure",
      onPointerEnter(event: React.PointerEvent<HTMLButtonElement>) {
        cancel();
        if (event.pointerType !== "mouse" || pinned.current) return;
        const el = event.currentTarget;
        timer.current = window.setTimeout(() => open(key, el, false), 135);
      },
      onPointerLeave: cancel,
      onClick(event: React.MouseEvent<HTMLButtonElement>) {
        if (active === key && pinned.current) {
          close(true);
        } else {
          open(key, event.currentTarget, true);
        }
      },
      onKeyDown(event: React.KeyboardEvent<HTMLButtonElement>) {
        if (event.key !== "ArrowDown") return;
        event.preventDefault();
        open(key, event.currentTarget, true);
        requestAnimationFrame(() => {
          panel.current?.querySelector<HTMLElement>("a[href], button:not(:disabled)")?.focus();
        });
      },
    };
  }

  return { active, root, panel, bindings, open, close, cancel, leave };
}
