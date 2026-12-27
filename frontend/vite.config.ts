import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// /api/health -> http://localhost:8000/health. API_TARGET: another backend (e2e tests).
const proxy = {
  "/api": {
    target: process.env.API_TARGET ?? "http://localhost:8000",
    changeOrigin: true,
    rewrite: (path: string) => path.replace(/^\/api/, ""),
  },
};

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
});
