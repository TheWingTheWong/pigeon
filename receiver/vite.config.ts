import { rmSync } from "node:fs";
import { resolve } from "node:path";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

function offlinePrecacheSwPlugin(): Plugin {
  return {
    name: "pigeon-offline-precache-sw",
    apply: "build",
    enforce: "post",
    buildStart() {
      // Remove stale hashed assets while preserving deploy metadata (.vercel, vercel.json)
      rmSync(resolve(__dirname, "dist/assets"), { recursive: true, force: true });
    },
    generateBundle(_options, bundle) {
      const assets = Object.keys(bundle)
        .filter((f) => !f.endsWith(".map") && f !== "sw.js")
        .map((f) => `/${f}`);
      const urls = Array.from(
        new Set(["/", "/r", "/index.html", "/manifest.webmanifest", "/icon.svg", ...assets])
      );
      const cacheName = `pigeon-receiver-v3-${Date.now().toString(36)}`;
      const swSource = `const CACHE_NAME = ${JSON.stringify(cacheName)};
const PRECACHE_URLS = ${JSON.stringify(urls, null, 2)};

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PRECACHE_URLS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  // Serve cached index.html for navigation requests (/ or /r#PGN1:...) offline
  if (event.request.mode === "navigate") {
    event.respondWith(
      caches.match("/index.html").then((cached) => cached || fetch(event.request))
    );
    return;
  }

  // Strict CacheFirst for all precached assets
  event.respondWith(
    caches.match(event.request).then((cached) => {
      if (cached) return cached;
      return fetch(event.request).then((response) => {
        if (response && response.status === 200 && response.type === "basic") {
          const clone = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, clone));
        }
        return response;
      });
    })
  );
});
`;
      this.emitFile({
        type: "asset",
        fileName: "sw.js",
        source: swSource,
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), offlinePrecacheSwPlugin()],
  resolve: {
    alias: {
      "@pigeon/codec": resolve(__dirname, "../codec/ts/src/index.ts"),
      "@pigeon/render": resolve(__dirname, "../render/src/index.ts"),
    },
  },
  build: {
    target: "es2022",
    emptyOutDir: false,
    sourcemap: false,
    cssCodeSplit: false,
    rollupOptions: {
      output: {
        manualChunks: undefined,
      },
    },
  },
});
