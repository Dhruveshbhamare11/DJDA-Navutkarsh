import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

/**
 * Vite configuration for IntentFit frontend.
 * Proxies API calls to Person 2's local FastAPI server during development.
 */
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/route": "http://127.0.0.1:8000",
      "/answer": "http://127.0.0.1:8000",
      "/feedback": "http://127.0.0.1:8000",
      "/intents": "http://127.0.0.1:8000",
      "/rushhour": "http://127.0.0.1:8000",
      "/health": "http://127.0.0.1:8000",
      "/why": "http://127.0.0.1:8000",
      "/flip": "http://127.0.0.1:8000",
      "/safemode": "http://127.0.0.1:8000",
      "/protection": "http://127.0.0.1:8000",
      "/rameshtest": "http://127.0.0.1:8000",
      "/rbichecklist": "http://127.0.0.1:8000",
      "/cases": "http://127.0.0.1:8000",
      "/case": "http://127.0.0.1:8000",
      "/upload": "http://127.0.0.1:8000",
      "/features": "http://127.0.0.1:8000",
      "/transcribe": "http://127.0.0.1:8000"
    }
  },
  test: {
    environment: "jsdom"
  }
});
