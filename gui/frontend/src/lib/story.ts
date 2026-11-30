export type Durum = 'yok' | 'taslak' | 'onayli' | 'bayat';
export type Tur = 'karakter' | 'mekan' | 'saat' | 'nesne';

export interface Suggestion { tur: Tur; ad: string; neden?: string; sahneler?: number[] }
export interface Scene {
  id: string; no: number; baslik: string; ozet?: string; slugline?: string; mekan?: string; saat?: string;
  karakterler?: string[]; nesneler?: string[]; olay?: string; replik?: { kim: string; soz: string }[];
  ses?: { ortam: string; muzik: string; efekt: string }; sure_sn?: number; planlar?: string[]; detay?: boolean;
  perde?: number | string; kaynak?: string; yeni_oneriler?: Suggestion[];
}
export interface Stage { durum: Durum; sahne: number; detayli: number; model: string; zaman: string; onay: { not: string; zaman: string; kaynak?: 'yonetmen' | 'otomatik' } | null; kaynak: string }
/** Senaryodan öner'in kaydettiği iz (00_brief/oneri_kaynak.json): hangi senaryo özetinden, ne zaman. */
export interface OneriKaynak { hash: string; zaman: string; tur?: string }
export interface Story {
  anlatim: { var: boolean; karakter: number };
  sinopsis: { durum: Durum; model: string; zaman: string; onay: { not: string; zaman: string; kaynak?: 'yonetmen' | 'otomatik' } | null; karakter: number };
  senaryo: Stage;
  sinopsis_metin: string;
  sahneler: Scene[];
  yeni_oneriler: Suggestion[];
  /** Şimdiki senaryo (yoksa sinopsis + anlatım) özeti; öneri izinden farklıysa öneriler bayattır. */
  senaryo_hash?: string;
  oneri_kaynak?: OneriKaynak | null;
}
export interface Links {
  sayilar: Record<string, number>;
  eksik_kayit: Suggestion[];
  kullanilmayan: Record<string, string[]>;
  planlar_sahnesiz: string[];
  sahne_planisiz: string[];
  sahne_sessiz: string[];
  detaysiz: string[];
}
export const DURUM_ETIKET: Record<Durum, string> = { yok: 'Henüz yok', taslak: 'Taslak', onayli: 'Onaylı', bayat: 'Bayat' };
export const durumClass = (d: Durum) => (d === 'onayli' ? 'st-locked' : d === 'taslak' ? 'st-pending' : d === 'bayat' ? 'st-stale' : '');
