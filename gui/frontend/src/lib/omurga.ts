import { ApiError, apiFetch } from '../api';

/** Omurga (A1–A5): `/api/projects/{slug}/adimlar` yanıtı. Durumlar sunucuda hesaplanır; burada yalnız okunur. */
export type OmurgaDurum =
  | 'bekliyor' | 'sirada' | 'kaldi' | 'gecti' | 'onay_bekliyor' | 'onayli' | 'bayat' | 'tanimsiz' | 'uygulanmaz';

export interface OmurgaOneri { eylem: string; hedef_adim: string | null }

export interface OmurgaDogrulayici { ad: string; durum: string; neden: string | null; oneri: OmurgaOneri | null }

export interface OmurgaAdim {
  id: string;
  ad: string;
  no: number | null;
  ekran: string | null;
  tur: 'adim' | 'karar';
  durum: OmurgaDurum;
  neden: string;
  karar: string | null;
  dogrulandi: boolean;
  sira_disi: boolean;
  oneri: OmurgaOneri | null;
  dogrulayicilar: OmurgaDogrulayici[];
}

export interface Omurga {
  kararlar: { id: string; ad: string }[];
  adimlar: OmurgaAdim[];
  siradaki: string | null;
  kosu: { hedef_karar: string | null; kalan: number };
  bitti: boolean;
  ozet: string;
  hatalar: string[];
  /** Karar kipi (Faz B): otomatik = onay bekleyen kararlar pilotu durdurmaz, uyari olur. Eski sunucuda yok. */
  kip?: KararKipi;
}

export type KararKipi = 'otomatik' | 'yonetmen';

export interface KayitsizOneri { tur: string | null; ad: string; neden?: string; sahneler?: (number | string)[] }

/** Eski sunucuda uç yok (404): özellik yok sayılır, hata gösterilmez. */
export const ucYok = (e: unknown) => e instanceof ApiError && e.status === 404;

const TAMAM = new Set<OmurgaDurum>(['gecti', 'onayli']);
const BITMIS = new Set<OmurgaDurum>(['gecti', 'onayli', 'uygulanmaz']);
const KARAR_BEKLIYOR = new Set<OmurgaDurum>(['onay_bekliyor', 'bayat']);

/**
 * Omurga ekran numarası (spec §3.2, 1–12) → bugünkü 13 adımlık şeridin kimliği. Look (3) bugün Senaryo & Look
 * masasında; kararlar şeridin kapılarına gider (Karar A için ayrı kapı yok: panelin kendi ekranı açılır).
 */
const EKRAN_SERIT: Record<number, string> = {
  1: 'brief', 2: 'senaryo', 3: 'senaryo', 4: 'sureklilik', 5: 'storyboard', 6: 'animatik',
  7: 'cekim', 8: 'dailies', 9: 'kurgu', 10: 'ses', 11: 'master', 12: 'teslim',
};
const KARAR_SERIT: Record<string, string> = { k1: 'kilit-1', k2: 'kilit-2', k3: 'teslim' };

/** Adımın açılacağı şerit kimliği; bilinmiyorsa null (düğme gösterilmez). */
export function seritHedefi(o: Omurga, adimId: string | null | undefined): string | null {
  if (!adimId) return null;
  if (KARAR_SERIT[adimId]) return KARAR_SERIT[adimId];
  const a = o.adimlar.find((x) => x.id === adimId);
  return a?.no != null ? EKRAN_SERIT[a.no] ?? null : null;
}

export interface KosuOzeti { karar: { id: string; ad: string } | null; biten: number; toplam: number }

/** Sıradaki karara giden koşu: önceki karardan sonra bu karara kadar (karar hariç) adımların kaçı bitti. */
export function kosuOzeti(o: Omurga): KosuOzeti {
  const hedef = o.kosu.hedef_karar ?? o.kararlar.find((k) => !TAMAM.has(o.adimlar.find((a) => a.id === k.id)?.durum ?? 'bekliyor'))?.id ?? null;
  if (!hedef) return { karar: null, biten: 0, toplam: 0 };
  const son = o.adimlar.findIndex((a) => a.id === hedef);
  let bas = son;
  while (bas > 0 && o.adimlar[bas - 1].tur !== 'karar') bas -= 1;
  const aralik = o.adimlar.slice(bas, son).filter((a) => a.tur === 'adim');
  return {
    karar: o.kararlar.find((k) => k.id === hedef) ?? null,
    biten: aralik.filter((a) => BITMIS.has(a.durum)).length,
    toplam: aralik.length,
  };
}

export const kalanAdimlar = (o: Omurga): OmurgaAdim[] => o.adimlar.filter((a) => a.durum === 'kaldi');

/**
 * Sıradaki karar yönetmenden söz bekliyorsa (onay bekliyor ya da bayat) o karar; yoksa null. Sırası gelmemiş bir
 * kararı (Karar A verilmeden K1) göstermez: ilk bitmemiş karar beklemiyorsa önündeki adımlar bitmemiştir.
 */
export function bekleyenKarar(o: Omurga): OmurgaAdim | null {
  const ilk = o.adimlar.find((a) => a.tur === 'karar' && !TAMAM.has(a.durum));
  return ilk && KARAR_BEKLIYOR.has(ilk.durum) ? ilk : null;
}

/** Kararın "Şuraya dön" seçenekleri: o karara bağlı (karar alanı bu karar olan) adımlar, ekran sırasıyla tekil. */
export function donusSecenekleri(o: Omurga, kararId: string): { id: string; ad: string; serit: string }[] {
  const gorulen = new Set<string>();
  return o.adimlar
    .filter((a) => a.tur === 'adim' && a.karar === kararId)
    .flatMap((a) => {
      const serit = seritHedefi(o, a.id);
      if (!serit || gorulen.has(a.id)) return [];
      gorulen.add(a.id);
      return [{ id: a.id, ad: a.ad, serit }];
    });
}

/** Sunucu yanıtı beklenen biçimde mi (dış veri: güvenilmez)? */
export function omurgaGecerli(x: unknown): x is Omurga {
  if (typeof x !== 'object' || x === null) return false;
  const o = x as Record<string, unknown>;
  const kosu = o.kosu as Record<string, unknown> | null | undefined;
  return Array.isArray(o.adimlar) && Array.isArray(o.kararlar) && typeof kosu === 'object' && kosu !== null
    && o.adimlar.every((a) => typeof a === 'object' && a !== null && typeof (a as { id?: unknown }).id === 'string');
}

const omurgaHam = (slug: string) => apiFetch<unknown>(`/api/projects/${encodeURIComponent(slug)}/adimlar`);

/** Omurgayı okur; biçim bozuksa null (panel gizlenir, sayfa çökmez). */
export async function omurgaOku(slug: string): Promise<Omurga | null> {
  const veri = await omurgaHam(slug);
  return omurgaGecerli(veri) ? veri : null;
}

export const kipDegistir = (slug: string, kip: KararKipi) =>
  apiFetch<Omurga>(`/api/projects/${encodeURIComponent(slug)}/kip`, { method: 'POST', body: JSON.stringify({ kip }) });

export const kararVer = (slug: string, karar: string, note: string) =>
  apiFetch<Omurga>(`/api/projects/${encodeURIComponent(slug)}/kararlar/${encodeURIComponent(karar)}`, {
    method: 'POST', body: JSON.stringify({ note }),
  });

const kayitsizHam = (slug: string) =>
  apiFetch<{ oneriler?: unknown }>(`/api/projects/${encodeURIComponent(slug)}/kayitsiz-oneriler`);

/** Kayıtsız öneriler; biçim bozuksa boş liste. */
export async function kayitsizOneriler(slug: string): Promise<KayitsizOneri[]> {
  const veri = await kayitsizHam(slug);
  return Array.isArray(veri?.oneriler)
    ? veri.oneriler.filter((o): o is KayitsizOneri => typeof o === 'object' && o !== null && typeof (o as { ad?: unknown }).ad === 'string')
    : [];
}

export const oneriYokSay = (slug: string, o: Pick<KayitsizOneri, 'ad' | 'tur'>) =>
  apiFetch<{ oneriler: KayitsizOneri[] }>(`/api/projects/${encodeURIComponent(slug)}/kayitsiz-oneriler/yok-say`, {
    method: 'POST', body: JSON.stringify({ ad: o.ad, tur: o.tur ?? null }),
  });
