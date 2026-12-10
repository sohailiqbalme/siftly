import react from "@vitejs/plugin-react";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, loadEnv } from "vite";

// The repo-root .env holds VITE_API_PROXY_TARGET; Vite only loads .env from
// frontend/ by default, so load the repo-root file explicitly. Under Compose
// the variable arrives as explicit environment instead (see
// docker-compose.yml) and takes precedence.
const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, repoRoot, "");
  const apiProxyTarget =
    process.env.VITE_API_PROXY_TARGET ?? env.VITE_API_PROXY_TARGET ?? "http://127.0.0.1:8000";

  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: {
        "/api": apiProxyTarget,
      },
    },
    build: {
      rollupOptions: {
        output: {
          // Recharts is imported only by the lazily-loaded company chart
          // (M-P3-11): keep it in its own chunk so it never lands in the
          // initial bundle.
          manualChunks: { recharts: ["recharts"] },
        },
      },
    },
  };
});
