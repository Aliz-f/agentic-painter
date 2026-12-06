import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

// Local-only same-origin proxy. Compose wiring is Phase 13.
const proxy = { "/api": { target: "http://127.0.0.1:8000", changeOrigin: true } };
export default defineConfig(({mode}) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  const mock = (process.env.VITE_STUDIO_MODE ?? env.VITE_STUDIO_MODE) === "mock";
  const entry = fileURLToPath(new URL(mock ? "./src/MockApp.tsx" : "./src/RestApp.tsx", import.meta.url));
  return {
    plugins: [react()],
    resolve: { alias: {"@studio-mode": entry} },
    server: { host: "127.0.0.1", port: 5173, strictPort: true, proxy },
    preview: { host: "127.0.0.1", port: 4173, strictPort: true, proxy },
  };
});
