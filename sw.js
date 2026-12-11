/* Master Sets offline helper.
   Keeps the app (index.html) and its card data (cards.json) on the phone so it opens without internet,
   and serves card pictures that were saved with "Save pictures offline". */
const APP = 'ms-app-v23';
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

  if (url.origin === self.location.origin) {
    const key = url.pathname.endsWith('/') ? './' : req;
    const live = url.pathname.endsWith('/') || /\.(html|json)$/.test(url.pathname);
    e.respondWith(caches.open(APP).then(async cache => {
      const stored = await cache.match(key, { ignoreSearch: true });
      /* always ask GitHub for the newest copy (skipping the browser's own cache) and keep it for offline use */
      const fresh = fetch(req, { cache: 'no-cache' }).then(res => {
        if (res.ok) cache.put(key, res.clone());
        return res.ok ? res : null;
      }).catch(() => null);
      if (!stored) return (await fresh) || cache.match('./index.html') || Response.error();
      if (!live) { e.waitUntil(fresh); return stored; }
      /* the app and the card data: use the newest copy when there is internet (wait up to 4 seconds),
         otherwise the copy saved on the phone */
      const timeout = new Promise(r => setTimeout(() => r(null), 4000));
      const got = await Promise.race([fresh, timeout]);
      if (!got) e.waitUntil(fresh);
      return got || stored;
    }));
    return;
  }

  /* card pictures saved for offline use */
  if (req.destination === 'image') {
    e.respondWith(caches.open(PICS).then(c => c.match(req.url)).then(hit => hit || fetch(req)));
  }
});
