import { useCallback, useEffect, useState } from 'react';
import { varsayilanAkisAsamasi } from '../lib/akisGorunum';

export type Route =
  | { page: 'kurulum' }
  | { page: 'pano' }
  | { page: 'projeler' }
  | { page: 'film'; slug: string; stage: string };

/** Akış tek sayfa (yeni görünüm). Aşamasız film adresinde varsayılan, tercih 'eski' ise eski 'akis'. */
export const AKIS_YENI_STAGE = 'akis2';

export function parseHash(hash: string): Route {
  const parts = hash.replace(/^#\/?/, '').split('/').filter(Boolean).map(decodeURIComponent);
  if (parts[0] === 'kurulum') return { page: 'kurulum' };
  if (parts[0] === 'projeler') return { page: 'projeler' };
  if (parts[0] === 'film' && parts[1]) return { page: 'film', slug: parts[1], stage: parts[2] || varsayilanAkisAsamasi() };
  return { page: 'pano' };
}

export function routeHash(route: Route): string {
  if (route.page === 'film') return `#/film/${encodeURIComponent(route.slug)}/${encodeURIComponent(route.stage)}`;
  return `#/${route.page}`;
}

/** Hash-based routing: back/forward work and every screen has a shareable local address. */
export function useRoute(): [Route, (r: Route) => void] {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  useEffect(() => {
    const onHash = () => setRoute(parseHash(window.location.hash));
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  const go = useCallback((r: Route) => {
    const next = routeHash(r);
    if (window.location.hash !== next) window.location.hash = next;
    else setRoute(r);
  }, []);
  return [route, go];
}
