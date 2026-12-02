import { mediaUrl } from '../api';
/** Cast (characters, locations, times of day): entries in continuity.json are plain text or an object. */
export type Json = Record<string, unknown>;
export type CastGroup = 'characters' | 'locations' | 'objects' | 'time_of_day';

export type CandidateKind = 'aday' | 'revize' | 'storyboard' | 'foto' | 'turetilmis' | 'iskeletten';
export type Guvence = 'yuksek' | 'orta' | 'dusuk';
export interface Candidate {
  rel_path: string; name: string; revize: boolean; kind: CandidateKind;
  /** Üretim yolu rozeti (yan dosyadan): yapı güvencesi, kamera açısı, denetim iki kez tutmadıysa kontrol_gerekli. */
  yol?: string; aci?: string; guvence?: Guvence; kontrol_gerekli?: boolean;
}
export interface CastData {
  adaylar: Record<CastGroup, Record<string, Candidate[]>>;
  /** Sunucu alanları (formun kopyası bilmez): gerçekçilik kritik rozeti ve 3D GLB bilgisi buradan okunur. */
  objects?: {
    id: string;
    kritik: boolean;
    tur: string;
    glb_rel_path?: string | null;
    glb_previews?: string[];
    cutout_url?: string | null;
    blender_cikis_var?: boolean;
  }[];
  characters?: {
    id: string;
    tur: string;
    tur_acik: boolean;
    glb_rel_path?: string | null;
    glb_previews?: string[];
    cutout_url?: string | null;
    blender_cikis_var?: boolean;
  }[];
  locations?: {
    id: string;
    glb_rel_path?: string | null;
    glb_previews?: string[];
    cutout_url?: string | null;
    blender_cikis_var?: boolean;
    kaynak_nesne?: string | null;
    bolge?: string | null;
  }[];
}

/** Gerçekçilik kritik nesne: kaynak adayı (Commons künyesi), yapı kartı maddesi ve panel verisi. */
export interface SourceCandidate {
  dosya: string; baslik: string; sayfa_url: string; yazar: string; lisans: string; lisans_url: string;
  puan: number; gerekce: string; durum: 'aday' | 'secili';
}
export interface StructureItem { ad: string; deger: string }
export interface SkeletonInfo {
  aile: string; alt_tur: string; param: Record<string, number | string>; referans_yolu: string;
  sinirlar: Record<string, [number, number]>; secenekler: Record<string, string[]>; hazir: { ok: boolean; neden: string };
}
export const GUVENCE_ETIKET: Record<Guvence, string> = { yuksek: 'yapı güvencesi yüksek', orta: 'yapı güvencesi orta', dusuk: 'yapı güvencesiz' };
export const YOL_ETIKET: Record<string, string> = {
  otomatik: 'Otomatik (iskelet varsa iskelet)', iskelet: 'İskelet + boyama', sahne: 'Sahne karesi', pano: '3 görünümlü pano',
};
export interface EngineeringField { id: string; soru: string; var: boolean }
export interface EngineeringInfo { alt_tur: string; ad: string; alanlar: EngineeringField[] }
export interface RealismData {
  kritik: boolean; tur: string; kritik_kaynak: string; kaynak_secili: string | null; kaynak_secim: string; kaynak_yok: string;
  /** İngilizce tarifin kelime sayısı: kısa tarif (< 25) referansın maket gibi çıkmasının ana nedeni. */
  tarif_kelime: number;
  yapi_karti: { ogeler: StructureItem[]; kaynak: string };
  /** Tür tablosundaki mühendislik alanları ve yapı kartında hangilerinin bulunduğu (tablo dışı nesnede null). */
  muhendislik: EngineeringInfo | null;
  /** Kural tabanlı iskelet ureticisi olan nesnede referans yolu ve parametreler (yoksa null). */
  iskelet: SkeletonInfo | null;
  kaynaklar: SourceCandidate[];
}
export interface EnrichSuggestion { oneri: string; kelime: number; onceki_kelime: number }
export const KISA_TARIF_KELIME = 25;
/** Yapı kartının en fazla madde sayısı (sunucudaki MAKS_OGE ile aynı). */
export const MAKS_KART_OGE = 8;
export const TUR_ETIKET: Record<string, string> = {
  insan: 'insan', hayvan: 'hayvan', yaratik: 'yaratık', tasit: 'taşıt', yapi: 'yapı', silah: 'silah', donem_esya: 'dönem eşyası', urun: 'ürün', arac_gerec: 'araç gereç', diger: 'diğer',
};

export const dict = (v: unknown): Json =>
  v && typeof v === 'object' ? { ...(v as Json) } : typeof v === 'string' && v ? { description: v } : {};

export const trOf = (v: unknown): string => String(dict(v).tr ?? '');
export const enOf = (v: unknown): string => {
  const d = dict(v);
  return String(d.description ?? d.lock_tokens ?? d.tarif ?? '');
};
export const refOf = (v: unknown): string | null => String(dict(v).ref || '') || null;

/** New entry value with `patch` applied; the English text keeps the key the skill already reads. */
export function patchEntry(v: unknown, patch: { tr?: string; en?: string; ref?: string | null }): unknown {
  const d = dict(v);
  if (patch.tr !== undefined) d.tr = patch.tr;
  if (patch.en !== undefined) {
    const key = 'lock_tokens' in d && !('description' in d) ? 'lock_tokens' : 'description';
    d[key] = patch.en;
  }
  if (patch.ref === null) { delete d.ref; delete d.stres; } else if (patch.ref) d.ref = patch.ref;
  return d;
}

/** Display name: the Turkish text before the first colon when it is short ("AMAT kalyonu: ..."), else the id. */
export function titleOf(id: string, v: unknown): string {
  const t = trOf(v);
  const i = t.indexOf(':');
  return i > 0 && i <= 40 ? t.slice(0, i).trim() : id.replace(/_/g, ' ');
}

const TR = { ç: 'c', ğ: 'g', ı: 'i', ö: 'o', ş: 's', ü: 'u', â: 'a', î: 'i', û: 'u' } as Record<string, string>;
export function slugify(name: string): string {
  return name.toLowerCase().replace(/[çğıöşüâîû]/g, (c) => TR[c] || c).replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 40);
}

export function uniqueId(base: string, taken: string[]): string {
  const root = base || 'yeni';
  if (!taken.includes(root)) return root;
  let n = 2;
  while (taken.includes(`${root}_${n}`)) n += 1;
  return `${root}_${n}`;
}

export const KARAKTER_TURLERI = ['insan', 'hayvan', 'yaratik'] as const;

const ADAY_ETIKET: Record<string, string> = { aday: 'Aday', revize: 'Revize', storyboard: 'Storyboard', foto: 'Fotoğraf', turetilmis: 'Kaynaktan', iskeletten: 'İskeletten' };

/** Lightbox görselleri: önce kilitli referans (varsa), sonra tüm adaylar (kilitli olan tekrar edilmez), varsa 3B kesim. */
export function lightboxItems(
  slug: string,
  ref: string | null,
  candidates: Candidate[],
  cutoutUrl?: string | null,
): { src: string; caption: string }[] {
  const items = ref ? [{ src: mediaUrl(slug, ref), caption: 'Kilitli referans' }] : [];
  for (const c of candidates) {
    if (c.rel_path === ref) continue;
    items.push({ src: mediaUrl(slug, c.rel_path), caption: `${ADAY_ETIKET[c.kind] || 'Aday'} · ${c.name}` });
  }
  if (cutoutUrl) {
    const src = cutoutUrl.startsWith('/') ? cutoutUrl : mediaUrl(slug, cutoutUrl);
    items.push({ src, caption: '3B kesim (.cutout.png)' });
  }
  return items;
}
