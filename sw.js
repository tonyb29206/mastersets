/* Master Sets offline helper.
   Keeps the app (index.html) and its card data (cards.json) on the phone so it opens without internet,
   and serves card pictures that were saved with "Save pictures offline". */
const APP = 'ms-app-v10';
const PICS = 'ms-pics';
const SHELL = ['./', './index.html', './cards.json', './jspdf.umd.min.js'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(APP).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k.startsWith('ms-app-') && k !== APP).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  /* the app's own files: answer from the phone right away, refresh the stored copy in the background.
     A new version you upload shows up the next time the app is opened. */
  if (url.origin === self.location.origin) {
    e.respondWith(caches.open(APP).then(async cache => {
      const key = url.pathname.endsWith('/') ? './' : req;
      const stored = await cache.match(key, { ignoreSearch: true });
      const fresh = fetch(req).then(res => {
        if (res.ok) cache.put(key, res.clone());
        return res;
      }).catch(() => null);
      if (stored) { e.waitUntil(fresh); return stored; }
      return (await fresh) || cache.match('./index.html') || Response.error();
    }));
    return;
  }

  /* card pictures saved for offline use */
  if (req.destination === 'image') {
    e.respondWith(caches.open(PICS).then(c => c.match(req.url)).then(hit => hit || fetch(req)));
  }
});
