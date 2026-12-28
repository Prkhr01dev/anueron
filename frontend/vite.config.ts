import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

/** Sarvam's SDK prints the call's ticket and every caption to the console (SECURITY S4, D3). */
function silenceSarvam(): Plugin {
  return {
    name: "silence-sarvam",
    transform: {
      filter: { id: /@sarvam\/voice-agents-sdk\/.*\.js/ },
      handler: (code) => ({
        code: `const console = { log() {}, warn() {}, error() {} };${code}`,
        map: null,
      }),
    },
  };
}

// The browser's own Host and Origin pass through, because the API checks Origin.
const proxy = { "/api": { target: "http://localhost:8000", ws: true } };

/** The same as `SECURITY_HEADERS` in backend/app/core/middleware.py. A test compares them. */
export const SECURITY_HEADERS = {
  "Content-Security-Policy":
    "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
  "Referrer-Policy": "same-origin",
  "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
  "X-Content-Type-Options": "nosniff",
};

export default defineConfig({
  plugins: [react(), tailwindcss(), silenceSarvam()],
  // Pre-bundling would skip the plugin above.
  optimizeDeps: { exclude: ["@sarvam/voice-agents-sdk"] },
  // The production CSP allows no `data:` assets.
  build: { assetsInlineLimit: 0 },
  server: { port: 5173, strictPort: true, proxy },
  // The built app under the headers that FastAPI sends. Same port, as the API knows one origin.
  preview: {
    port: 5173,
    strictPort: true,
    proxy,
    headers: SECURITY_HEADERS,
  },
});
