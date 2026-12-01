/// <reference types="vitest/config" />
import path from "node:path";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// adres backendu (API_URL pozwala uruchomic druga kopie na innym porcie)
const api = process.env.API_URL ?? "http://localhost:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: { "@": path.resolve(import.meta.dirname, "src") },
  },
  server: {
    port: Number(process.env.PORT ?? 5173),
    // zapytania /api ida do backendu FastAPI
    proxy: {
      "/api": api,
      // gra w czasie rzeczywistym (socket.io, websocket)
      "/ws": { target: api, ws: true },
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
  },
});
