import { readFileSync } from "node:fs";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

// The SIL Open Font License asks that every copy of a font comes with its license. The text is
// taken unchanged from the font's own package and written next to the font files.
const fontLicenses = (): Plugin => ({
  name: "font-licenses",
  apply: "build",
  generateBundle() {
    for (const font of ["@fontsource/be-vietnam-pro", "@fontsource-variable/source-serif-4"]) {
      this.emitFile({
        type: "asset",
        fileName: `assets/${font.split("/")[1]}-LICENSE.txt`,
        source: readFileSync(new URL(`node_modules/${font}/LICENSE`, import.meta.url)),
      });
    }
  },
});

// /api/health -> http://localhost:8000/health. API_TARGET: another backend (e2e tests).
const proxy = {
  "/api": {
    target: process.env.API_TARGET ?? "http://localhost:8000",
    changeOrigin: true,
    rewrite: (path: string) => path.replace(/^\/api/, ""),
  },
};

export default defineConfig({
  plugins: [react(), fontLicenses()],
  // The production policy (infra/nginx/security-headers.conf) allows no data: fonts.
  build: { assetsInlineLimit: 0 },
  server: { port: 5173, proxy },
  preview: { port: 4173, proxy },
});
