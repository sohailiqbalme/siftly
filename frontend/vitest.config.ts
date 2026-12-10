import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    include: ["src/**/*.{test,spec}.?(c|m)[jt]s?(x)"],
    environmentOptions: {
      jsdom: {
        url: "http://localhost",
      },
    },
    globals: true,
    setupFiles: ["./src/test/testSetup.ts"],
    coverage: {
      provider: "v8",
      reporter: ["text", "html"],
      // Brief section 10: at least 80% line coverage on the frontend.
      thresholds: { lines: 80 },
    },
  },
});
