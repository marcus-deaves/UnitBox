/* UnitBox service worker: cache the app shell so the home-screen
   app opens instantly; tool runs always go to the network (the
   server is the computer).
   Strategy: versioned assets (vendor libraries, fonts) are
   cache-first — the CACHE name is bumped on every deploy, so a
   cached copy is current by construction. The shell documents
   (HTML/CSS/JS) are stale-while-revalidate: open instantly from
   cache, refresh in the background for next time. Only successful
   same-origin GET responses are ever cached, so a transient error
   during a server restart can't poison the shell. */
const CACHE = "unitbox-shell-v19";
const SHELL = ["/", "/index.html", "/app.css", "/app.js",
               "/manifest.webmanifest", "/icon-192.png",
               "/vendor/echarts.min.js", "/vendor/lucide.min.js",
               "/fonts/fonts.css", "/fonts/space-grotesk.woff2",
               "/fonts/jetbrains-mono.woff2"];
const VERSIONED = ["/vendor/", "/fonts/"];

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
  if (event.request.method !== "GET" ||
      url.origin !== self.location.origin ||
      url.pathname.startsWith("/api/")) return;  // live data only
  const cacheable = (response) =>
    response.ok && response.type === "basic";
  if (VERSIONED.some((p) => url.pathname.startsWith(p))) {
    event.respondWith(
      caches.match(event.request).then((hit) => hit || fetch(event.request)
        .then((response) => {
          if (cacheable(response)) {
            const copy = response.clone();
            caches.open(CACHE).then((cache) =>
              cache.put(event.request, copy));
          }
          return response;
        })));
    return;
  }
  event.respondWith(
    caches.match(event.request).then((hit) => {
      const refresh = fetch(event.request).then((response) => {
        if (cacheable(response)) {
          const copy = response.clone();
          caches.open(CACHE).then((cache) =>
            cache.put(event.request, copy));
        }
        return response;
      }).catch(() => hit);
      return hit || refresh;
    }));
});
