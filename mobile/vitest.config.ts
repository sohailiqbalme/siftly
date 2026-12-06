import path from "node:path";
import { defineConfig } from "vitest/config";

export default defineConfig({
  esbuild: {
    jsx: "automatic",
  },
  resolve: {
    alias: {
      "react-native": path.resolve(__dirname, "src/test/reactNativeMock.tsx"),
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
  },
});
