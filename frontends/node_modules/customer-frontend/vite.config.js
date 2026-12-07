import path from "path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  publicDir: path.resolve(__dirname, "../../shared_media"),
  resolve: {
    alias: {
      "@shared": path.resolve(__dirname, "../shared_ui"),
    },
  },
  server: {
    port: 5176,
    fs: { allow: [path.resolve(__dirname, "../..")] },
    proxy: {
      "/api": { target: "http://127.0.0.1:8003", changeOrigin: true },
      "/ws": { target: "ws://127.0.0.1:8003", ws: true },
    },
  },
});
