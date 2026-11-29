const hashes = new Map([
  ['top', '/'], ['home', '/'], ['overview', '/'],
  ['about', '/about'], ['problem', '/about'], ['solution', '/solution'],
  ['workflow', '/workflow'], ['how-it-works', '/workflow'], ['features', '/features'],
  ['map', '/map'], ['rainfall-map', '/map'], ['forecast', '/forecast'],
  ['outlook', '/forecast'], ['analytics', '/forecast'], ['history', '/history'],
  ['report', '/report'], ['model-report-card', '/report'], ['impact', '/impact'], ['account', '/account'],
]);

const destinationHashes = new Map([
  ['/', 'top'], ['/about', 'problem'], ['/solution', 'solution'], ['/workflow', 'workflow'],
  ['/features', 'features'], ['/map', 'map'], ['/forecast', 'forecast'], ['/history', 'history'],
  ['/report', 'report'], ['/impact', 'impact'], ['/account', 'account'],
]);

function canonicalPath(path: string) {
  const clean = path.startsWith('/') ? path : '/' + path;
  return clean.replace(/\/+$/, '') || '/';
}

/** Known hash views take precedence. Ordinary document anchors leave the direct page intact. */
export function resolveHybridPath(location: { pathname: string; hash: string }) {
  const resolved = routeHash(location.hash);
  return resolved ?? canonicalPath(location.pathname);
}

function routeHash(hash: string) {
  const slug = hash.slice(1).split('?')[0].replace(/^\/+|\/+$/g, '').toLowerCase();
  return hashes.get(slug);
}

export function resolveHybridSearch(location: { search: string; hash: string }) {
  const fragmentQuery = routeHash(location.hash) && location.hash.indexOf('?');
  const params = new URLSearchParams(typeof fragmentQuery === 'number' && fragmentQuery >= 0
    ? location.hash.slice(fragmentQuery + 1) : '');
  const direct = new URLSearchParams(location.search);
  for (const key of new Set(direct.keys())) {
    params.delete(key);
    for (const value of direct.getAll(key)) params.append(key, value);
  }
  return params;
}

export function hybridHref(path: string) {
  const url = new URL(path.startsWith('#') ? '/' + path : path, 'https://hydropulse.invalid');
  if (url.hash && !routeHash(url.hash)) return url.pathname + url.search + url.hash;
  const direct = resolveHybridPath(url);
  const hash = destinationHashes.get(direct);
  if (!hash) return direct + url.search;
  const query = resolveHybridSearch(url).toString();
  return '/' + (query ? '?' + query : '') + '#' + hash;
}
