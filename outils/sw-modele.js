// Garde l'appli sur le téléphone pour qu'elle marche sans internet.
// Les sons sont trop nombreux pour tout prendre d'un coup : on garde ceux des consignes, ceux du niveau HSK
// en cours (téléchargés petit à petit), et tous ceux déjà écoutés.
// ⚠️ Petit Panda est à la même adresse internet : on ne touche qu'aux réserves « dragon-… » et « dragonsons-… ».
const VERSION = '__VERSION__';
const FICHIERS = __FICHIERS__;
// Les sons ont leur propre réserve : une mise à jour de l'appli ne les fait pas retélécharger.
const RESERVE_SONS = 'dragonsons-__VERSION_SONS__';
const SONS_NIVEAUX = __SONS_NIVEAUX__; // '0' = consignes, puis un groupe par niveau HSK
const adresseSon = s => new URL('sons/' + s + '.mp3', self.location).href;

const completerAppli = () => caches.open(VERSION).then(async c => {
  for (const f of FICHIERS) if (!(await c.match(f, { ignoreSearch: true }))) await c.add(new Request(f, { cache: 'reload' })).catch(() => {});
});
let tour = 0;
async function completerSons(niveau) {
  const mon = ++tour; // un nouveau niveau choisi remplace le téléchargement en cours
  const c = await caches.open(RESERVE_SONS);
  const deja = new Set((await c.keys()).map(r => r.url));
  const file = [...(SONS_NIVEAUX[0] || []), ...(SONS_NIVEAUX[niveau] || [])].map(adresseSon).filter(u => !deja.has(u));
  const ouvrier = async () => {
    while (file.length && mon === tour) await c.add(file.shift()).catch(() => {}); // un son raté sera repris à la prochaine ouverture
  };
  await Promise.all([1, 2, 3, 4].map(ouvrier));
}
self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(FICHIERS.map(f => new Request(f, { cache: 'reload' })))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  const vieille = k => (k.startsWith('dragon-') && k !== VERSION) || (k.startsWith('dragonsons-') && k !== RESERVE_SONS);
  e.waitUntil(caches.keys().then(cles => Promise.all(cles.filter(vieille).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
// L'appli demande de vérifier la réserve à chaque ouverture (si une autre appli l'a effacée, on la refait) et à chaque changement de leçon
self.addEventListener('message', e => {
  if (e.data === 'completer') e.waitUntil(completerAppli());
  else if (e.data && e.data.sonsNiveau) e.waitUntil(completerSons(e.data.sonsNiveau));
});
// Un son : la réserve d'abord, sinon internet, et on le garde pour la prochaine fois
async function chercherSon(url) {
  const c = await caches.open(RESERVE_SONS);
  const r = (await c.match(url)) || (await caches.match(url));
  if (r) return r;
  const n = await fetch(url);
  if (n.status === 200) await c.put(url, n.clone()).catch(() => {});
  return n;
}
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  if (e.request.mode === 'navigate') {
    e.respondWith(fetch(e.request, { cache: 'no-store' }).catch(() => caches.open(VERSION).then(c => c.match('index.html'))));
    return;
  }
  const plage = e.request.headers.get('range');
  const u = new URL(e.request.url), estSon = u.origin === self.location.origin && /\/sons\/[^/]+\.mp3$/.test(u.pathname);
  const trouve = estSon ? chercherSon(u.origin + u.pathname) : caches.open(VERSION).then(c => c.match(e.request, { ignoreSearch: true }));
  e.respondWith(trouve.then(async r => {
    if (!r) return fetch(e.request);
    if (!plage || r.status !== 200) return r;
    // Safari (iPhone) demande les sons par morceaux : on renvoie le morceau demandé.
    const buf = await r.arrayBuffer();
    const m = /bytes=(\d*)-(\d*)/.exec(plage) || [];
    const debut = Number(m[1] || 0), fin = m[2] ? Math.min(Number(m[2]), buf.byteLength - 1) : buf.byteLength - 1;
    return new Response(buf.slice(debut, fin + 1), { status: 206, headers: {
      'Content-Type': r.headers.get('Content-Type') || 'audio/mpeg',
      'Content-Range': `bytes ${debut}-${fin}/${buf.byteLength}`,
      'Content-Length': String(fin - debut + 1), 'Accept-Ranges': 'bytes' } });
  }));
});
