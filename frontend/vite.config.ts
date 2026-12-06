import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Only the server process sees this flag; no VITE_* credentials or browser URLs.
// Container exposure is restricted by Compose's explicit loopback port binding.
export function localServerOptions(container = process.env.PAINTER_CONTAINER === "1") {
  const host = container ? "0.0.0.0" : "127.0.0.1";
  const proxy = { "/api": { target: container ? "http://backend:8000" : "http://127.0.0.1:8000", changeOrigin: true } };
  return {
    server: { host, port: 5173, strictPort: true, proxy },
    preview: { host, port: container ? 5173 : 4173, strictPort: true, proxy },
  };
}

export default defineConfig({
  plugins: [react()],
  ...localServerOptions(),
});
