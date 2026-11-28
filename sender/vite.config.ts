import { resolve } from "node:path";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@pigeon/codec": resolve(__dirname, "../codec/ts/src/index.ts"),
      "@pigeon/render": resolve(__dirname, "../render/src/index.ts"),
    },
  },
  build: {
    target: "es2022",
    sourcemap: false,
  },
});
