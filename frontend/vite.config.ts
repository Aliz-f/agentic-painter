import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Mock-only preview. No backend proxy until the integration phase.
export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5173, strictPort: true },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true },
});
