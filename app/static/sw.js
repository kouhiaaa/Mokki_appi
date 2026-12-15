// Minimal service worker: just enough presence for "Add to Home Screen"
// eligibility. No offline caching strategy in v1 — every fetch falls
// straight through to the network.
self.addEventListener("install", (event) => {
  self.skipWaiting();
});

self.addEventListener("fetch", (event) => {
  event.respondWith(fetch(event.request));
});
