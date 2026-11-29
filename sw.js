// TT Coach 3D – Service Worker: App offline verfügbar + Dateien über „Teilen“ empfangen.
const CACHE = "tt-technik-v3";   // v2 (15.11.): eigene Seiten zuerst aus dem Netz → Updates kommen sofort an
const DATEIEN = ["./", "index.html", "manifest.webmanifest", "icon.svg", "icon-192.png", "icon-512.png",
  "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js",
  "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/controls/OrbitControls.js"];
self.addEventListener("install", e => e.waitUntil(caches.open(CACHE).then(c => c.addAll(DATEIEN)).then(() => self.skipWaiting())));
self.addEventListener("activate", e => e.waitUntil(
  caches.keys().then(k => Promise.all(k.filter(n => n !== CACHE && n !== "tt-geteilt").map(n => caches.delete(n)))).then(() => self.clients.claim())));
self.addEventListener("fetch", e => {
  const url = new URL(e.request.url);
  if (e.request.method === "POST" && url.pathname.endsWith("/teilen-empfangen")) {
    e.respondWith((async () => {
      const form = await e.request.formData();
      const datei = form.get("datei");
      if (datei) await (await caches.open("tt-geteilt")).put("/geteilt", new Response(await datei.text()));
      return Response.redirect("./?geteilt=1", 303);
    })());
    return;
  }
  if (e.request.method !== "GET") return;
  if (url.origin === location.origin) {   // eigene Dateien: Netz zuerst, offline aus dem Speicher
    e.respondWith(fetch(e.request).then(antwort => {
      if (antwort.ok) { const kopie = antwort.clone(); caches.open(CACHE).then(c => c.put(e.request, kopie)); }
      return antwort;
    }).catch(() => caches.match(e.request)));
    return;
  }
  e.respondWith(caches.match(e.request).then(r => r || fetch(e.request).then(antwort => {
    if (antwort.ok && (url.origin === location.origin || url.hostname === "cdn.jsdelivr.net")) {
      const kopie = antwort.clone(); caches.open(CACHE).then(c => c.put(e.request, kopie));
    }
    return antwort;
  })));
});
