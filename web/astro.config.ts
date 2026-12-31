import { defineConfig, fontProviders } from "astro/config";

const api = "http://localhost:8000";

export default defineConfig({
  fonts: [
    {
      provider: fontProviders.fontsource(),
      name: "Mali",
      cssVariable: "--font-mali",
      weights: [700],
      styles: ["normal"],
      fallbacks: ["cursive"],
    },
    {
      provider: fontProviders.fontsource(),
      name: "Andika",
      cssVariable: "--font-andika",
      weights: [400, 700],
      styles: ["normal"],
      fallbacks: ["sans-serif"],
    },
    {
      provider: fontProviders.fontsource(),
      name: "M PLUS 1 Code",
      cssVariable: "--font-mplus-code",
      weights: [500],
      styles: ["normal"],
      fallbacks: ["monospace"],
    },
  ],
  vite: {
    // The Content-Security-Policy of firebase.json refuses inline scripts.
    build: { assetsInlineLimit: (file) => (file.endsWith(".js") ? false : undefined) },
    server: { proxy: { "/v1": api, "/auth": api, "/docs": api, "/openapi.json": api } },
  },
});
