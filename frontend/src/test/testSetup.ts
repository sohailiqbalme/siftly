const jsdomWindow = (globalThis as { jsdom?: { window?: { localStorage?: Storage } } }).jsdom
  ?.window;

if (jsdomWindow?.localStorage) {
  Object.defineProperty(globalThis, "localStorage", {
    configurable: true,
    enumerable: true,
    writable: true,
    value: jsdomWindow.localStorage,
  });
}
