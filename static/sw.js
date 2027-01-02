/* UnitBox service worker: cache the app shell so the home-screen
   app opens instantly; tool runs always go to the network (the Pi
   is the computer). */
const CACHE = "unitbox-shell-v17";
const SHELL = ["/", "/index.html", "/app.css", "/app.js",
               "/manifest.webmanifest", "/icon-192.png",
               "/vendor/echarts.min.js", "/vendor/lucide.min.js",
               "/fonts/fonts.css", "/fonts/space-grotesk.woff2",
               "/fonts/jetbrains-mono.woff2"];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(SHELL))
      .then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(
      keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (url.pathname.startsWith("/api/")) return;  // live data only
  event.respondWith(
    fetch(event.request)
      .then((response) => {
        const copy = response.clone();
        caches.open(CACHE).then((cache) => cache.put(event.request, copy));
        return response;
      })
      .catch(() => caches.match(event.request)));
});
