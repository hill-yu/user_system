import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig(({ command }) => ({
  plugins: [react()],
  base: command === "build" ? "/user-system/" : "/",
  server: {
    host: "127.0.0.1",
    port: 4174,
  },
  test: {
    environment: "jsdom",
    globals: true,
  },
}));