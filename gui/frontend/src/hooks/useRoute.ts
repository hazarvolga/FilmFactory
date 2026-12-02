import { useCallback, useEffect, useState } from 'react';

export type Route =
  | { page: 'kurulum' }
  | { page: 'pano' }
  | { page: 'projeler' }
  | { page: 'film'; slug: string; stage: string };

/** Film adresinin varsayılan aşaması: akış tek sayfa, ilk açık adım (şema: pages/AkisSayfa/adresHedefi.ts). */
export const AKIS_VARSAYILAN = 'akis2';

export interface GitSecenegi {
  /** Geçmişe yeni kayıt eklemeden adresi değiştirir (yönlendirme ve otomatik ilerleme için). */
  yerine?: boolean;
}

/** Bozuk yüzde dizisi (`%ZZ`) uygulamayı düşürmesin: çözülemeyen parça olduğu gibi kalır. */
function guvenliCoz(parca: string): string {
  try {
    return decodeURIComponent(parca);
  } catch {
    return parca;
  }
}

export function parseHash(hash: string): Route {
  const parts = hash.replace(/^#\/?/, '').split('/').filter(Boolean).map(guvenliCoz);
  if (parts[0] === 'kurulum') return { page: 'kurulum' };
  if (parts[0] === 'projeler') return { page: 'projeler' };
  if (parts[0] === 'film' && parts[1]) return { page: 'film', slug: parts[1], stage: parts[2] || AKIS_VARSAYILAN };
  return { page: 'pano' };
}

export function routeHash(route: Route): string {
  if (route.page === 'film') return `#/film/${encodeURIComponent(route.slug)}/${encodeURIComponent(route.stage)}`;
  return `#/${route.page}`;
}

/** Hash-based routing: back/forward work and every screen has a shareable local address. */
export function useRoute(): [Route, (r: Route, secenek?: GitSecenegi) => void] {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  useEffect(() => {
    const onHash = () => {
      const hash = window.location.hash;
      const next = parseHash(hash);
      if (next.page === 'film' && /^#\/?film\/[^/]+\/*$/.test(hash)) {
        window.history.replaceState(window.history.state, '', routeHash(next));
      }
      setRoute(next);
    };
    onHash();
    window.addEventListener('hashchange', onHash);
    return () => window.removeEventListener('hashchange', onHash);
  }, []);
  const go = useCallback((r: Route, secenek?: GitSecenegi) => {
    const next = routeHash(r);
    if (window.location.hash === next) {
      setRoute(r);
    } else if (secenek?.yerine) {
      // replaceState hashchange olayı çıkarmaz: rota burada güncellenir.
      window.history.replaceState(window.history.state, '', next);
      setRoute(r);
    } else {
      window.location.hash = next;
    }
  }, []);
  return [route, go];
}
