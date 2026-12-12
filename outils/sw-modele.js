// Garde l'appli et tous ses sons sur le téléphone pour qu'elle marche sans internet.
// ⚠️ Petit Panda est à la même adresse internet : on ne touche qu'aux réserves « dragon-… ».
const VERSION = '__VERSION__';
const FICHIERS = __FICHIERS__;
const completer = () => caches.open(VERSION).then(async c => {
  for (const f of FICHIERS) if (!(await c.match(f, { ignoreSearch: true }))) await c.add(new Request(f, { cache: 'reload' })).catch(() => {});
});
self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(FICHIERS.map(f => new Request(f, { cache: 'reload' })))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(cles => Promise.all(cles.filter(k => k.startsWith('dragon-') && k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
// L'appli demande de vérifier la réserve à chaque ouverture (si une autre appli l'a effacée, on la refait)
self.addEventListener('message', e => { if (e.data === 'completer') e.waitUntil(completer()); });
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  if (e.request.mode === 'navigate') {
    e.respondWith(fetch(e.request, { cache: 'no-store' }).catch(() => caches.open(VERSION).then(c => c.match('index.html'))));
    return;
  }
  const plage = e.request.headers.get('range');
  e.respondWith(caches.open(VERSION).then(c => c.match(e.request, { ignoreSearch: true })).then(async r => {
    if (!r) return fetch(e.request);
    if (!plage) return r;
    // Safari (iPhone) demande les sons par morceaux : on renvoie le morceau demandé.
    const buf = await r.arrayBuffer();
    const m = /bytes=(\d*)-(\d*)/.exec(plage) || [];
    const debut = Number(m[1] || 0), fin = m[2] ? Number(m[2]) : buf.byteLength - 1;
    return new Response(buf.slice(debut, fin + 1), { status: 206, headers: {
      'Content-Type': r.headers.get('Content-Type') || 'audio/mpeg',
      'Content-Range': `bytes ${debut}-${fin}/${buf.byteLength}`,
      'Content-Length': String(fin - debut + 1), 'Accept-Ranges': 'bytes' } });
  }));
});
