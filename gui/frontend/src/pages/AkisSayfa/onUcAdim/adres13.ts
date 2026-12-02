import type { LookSekme } from '../../../components/LookSekmeleri';
import { AKIS_VARSAYILAN } from '../../../hooks/useRoute';
import type { AkisSayfa } from '../../../lib/akisSayfa';
import { URETIM_SEKMELERI, type BirlesikAdim } from '../adimModeli';
import { pilotHedefi } from '../pilotYonlendir';
import { kapsayan, type Adim13 } from './adim13';
import type { AdimDurumu } from './durumTipleri';

/** Seçim: adımlardan biri ve (varsa) orta kolonda açık alt adım. `alt` birleşik kimliktir; Brief bölge sekmesi `bolge`. */
export interface Secim13 { adim: string; alt: string | null }

/** Brief'in "Bölge ve lisans" alt sekmesinin adresi ve alt kimliği (aynı `kapilar` formunu açar). */
export const BOLGE_ALTI = 'bolge';

/** Senaryo & Look adımının ilk sekmesi "Müzik sırası" (Music-First / Picture-First): sunucuda adımı yok, kendi ucuna yazar. */
export const MUZIK_ALTI = 'muzik';

/** Senaryo & Look adımının salt okunur "Sekanslar" alt sekmesinin adresi ve alt kimliği (sunucuda karşılığı yok). */
export const SEKANS_ALTI = 'sekanslar';

/** Senaryo & Look adımında tek şeride yükseltilen 5 Look bölümü (`gorsel_kurallar` adımının alt sekmeleri). */
export const LOOK_ALTLARI: ReadonlyArray<{ id: string; sekme: LookSekme; ad: string }> = [
  { id: 'look:anayasa', sekme: 'anayasa', ad: 'Anayasa' },
  { id: 'look:kurallar', sekme: 'kurallar', ad: 'Kurallar & Ses' },
  { id: 'look:yasak', sekme: 'yasak', ad: 'Yasaklar' },
  { id: 'look:cekim', sekme: 'cekim', ad: 'Çekim dili' },
  { id: 'look:dna', sekme: 'dna', ad: 'Look DNA' },
];
export const LOOK_ILK_ALT = LOOK_ALTLARI[0].id;
export const lookSekmesi = (alt: string | null): LookSekme | null =>
  LOOK_ALTLARI.find((l) => l.id === alt)?.sekme ?? null;

const VARSAYILAN_ESLERI = new Set([AKIS_VARSAYILAN, 'akis', '']);
const URETIM = new Set<string>(URETIM_SEKMELERI.map((s) => s.id));
const ESKI_ADLAR: Record<string, string> = { lisans: 'teslim', sureklilik: 'sureklilik' };

function adimSecimi(a: Adim13 | undefined, alt?: string | null): Secim13 | null {
  if (!a) return null;
  return { adim: a.id, alt: alt !== undefined ? alt : a.varsayilanAlt };
}

const bul = (id: string, a13: ReadonlyArray<Adim13>) => a13.find((a) => a.id === id);

/** `besteci` kuralı (spec §6.4): 5 Storyboard "onaylı" değilse Animatik, onaylıysa Skor. */
export function besteciAdimi(durumlar: Record<string, AdimDurumu>): 'animatik' | 'skor' {
  return durumlar.storyboard?.durum === 'onayli' ? 'skor' : 'animatik';
}

function uretimHedefi(sekme: string, a13: ReadonlyArray<Adim13>, durumlar: Record<string, AdimDurumu>): Secim13 | null {
  if (sekme === 'besteci') return adimSecimi(bul(besteciAdimi(durumlar), a13));
  return adimSecimi(bul(sekme === 'lisans' ? 'teslim' : sekme, a13));
}

/**
 * Adresin seçtirdiği adım ve alt sekme (spec §6.4); varsayılan ya da çözülemeyen adreste null. Salt hesaplamadır.
 * Sıra önemlidir: `senaryo` hem adım hem alt kimliğidir (alt kazanır); `brief` adresi eski sekme kuralıyla çözülür.
 */
export function adresHedefi13(adres: string, a13: ReadonlyArray<Adim13>, birlesik: ReadonlyArray<BirlesikAdim>, sayfa: AkisSayfa, durumlar: Record<string, AdimDurumu>): Secim13 | null {
  if (VARSAYILAN_ESLERI.has(adres)) return null;
  if (adres === 'kapilar') return adimSecimi(bul('kilit-1', a13), birlesik.some((b) => b.id === 'kapilar') ? 'kapilar' : null);
  if (adres === BOLGE_ALTI) return bul('brief', a13)?.bolgeAlti ? { adim: 'brief', alt: BOLGE_ALTI } : null;
  if (adres === MUZIK_ALTI) return bul('senaryo', a13) ? { adim: 'senaryo', alt: MUZIK_ALTI } : null;
  if (adres === SEKANS_ALTI) return bul('senaryo', a13)?.sekansAlti ? { adim: 'senaryo', alt: SEKANS_ALTI } : null;
  if (lookSekmesi(adres) || adres === 'look' || adres === 'gorsel_kurallar') {
    const sen = bul('senaryo', a13);
    if (sen && birlesik.some((b) => b.id === 'gorsel_kurallar')) {
      return { adim: 'senaryo', alt: lookSekmesi(adres) ? adres : LOOK_ILK_ALT };
    }
  }
  const hazirlik = birlesik.find((b) => b.id === adres && b.faz === 'hazirlik');
  if (hazirlik) return adimSecimi(kapsayan(adres, a13) ?? undefined, adres);
  const sekme = adres.startsWith('uretim:') ? adres.slice('uretim:'.length) : adres;
  if (URETIM.has(sekme)) return uretimHedefi(sekme, a13, durumlar);
  if (adres === 'brief' || adres === 'mimari') {
    const id = pilotHedefi(adres, birlesik, sayfa);
    return id ? adresHedefi13(id, a13, birlesik, sayfa, durumlar) : null;
  }
  const eski = ESKI_ADLAR[adres];
  if (eski) { const a = bul(eski, a13); return adimSecimi(a, a?.altlar[0] ?? null); }
  return adimSecimi(bul(adres, a13));
}

/** Seçimin adres çubuğundaki biçimi: hazırlık alt adımı kendi kimliği; üretim adımı ve kapı adım kimliği; null → `akis2`. */
export function kanonikAdres13(h: Secim13 | null): string {
  if (!h) return AKIS_VARSAYILAN;
  const kapi = h.adim === 'kilit-1' || h.adim === 'kilit-2';
  if (h.alt && !kapi && !h.alt.startsWith('uretim:')) return h.alt;
  return h.adim;
}

/** Adımın kendi adresi (şerit tıklaması, Geri/Devam): varsayılan alt sekmesiyle. */
export function adimAnahtari(a: Adim13): string {
  const alt = a.varsayilanAlt === 'gorsel_kurallar' ? LOOK_ILK_ALT : a.varsayilanAlt;
  return kanonikAdres13({ adim: a.id, alt });
}

/** Otomatik pilotun eski sekme adı → 13 adım (aynı tablo); `akis`/`akis2` yalnız hazırlık şimdisine gider. */
export function pilotHedefi13(sekme: string, a13: ReadonlyArray<Adim13>, birlesik: ReadonlyArray<BirlesikAdim>, sayfa: AkisSayfa, durumlar: Record<string, AdimDurumu>): Secim13 | null {
  if (VARSAYILAN_ESLERI.has(sekme)) {
    return sayfa.simdi ? adresHedefi13(sayfa.simdi, a13, birlesik, sayfa, durumlar) : null;
  }
  return adresHedefi13(sekme, a13, birlesik, sayfa, durumlar);
}

/** Besteci kuralına uyan üretim adımları sırası (Animatik ya da Skor'dan yalnız biri aday). */
function uretimAdaylari(a13: ReadonlyArray<Adim13>, birlesik: ReadonlyArray<BirlesikAdim>, durumlar: Record<string, AdimDurumu>) {
  const besteci = besteciAdimi(durumlar);
  return a13
    .filter((a) => !(a.id === 'animatik' || a.id === 'skor') || a.id === besteci)
    .map((a) => ({ a, u: birlesik.find((b) => b.id === a.altlar[0])?.uretim }))
    .filter((x) => x.u !== undefined);
}

/**
 * Açılışta açık duracak adım (13 sırasıyla): hazırlık `simdi`si; yoksa ilk "sıradaki" üretim adımı, ilk bekleyen,
 * üretim durumları hiç bilinmiyorsa ilk üretim adımı; hepsi tamamsa son adım.
 */
export function ilkAcikAdim13(a13: ReadonlyArray<Adim13>, birlesik: ReadonlyArray<BirlesikAdim>, durumlar: Record<string, AdimDurumu>, sayfa: AkisSayfa): Secim13 | null {
  if (sayfa.simdi) {
    const h = adresHedefi13(sayfa.simdi, a13, birlesik, sayfa, durumlar);
    if (h) return h;
  }
  const aday = uretimAdaylari(a13, birlesik, durumlar);
  const sec = aday.find((x) => x.u?.durum === 'siradaki') ?? aday.find((x) => x.u?.durum === 'bekliyor')
    ?? (aday.length && aday.every((x) => x.u?.durum === 'bilinmiyor') ? aday[0] : undefined);
  if (sec) return adimSecimi(sec.a);
  return adimSecimi(a13[a13.length - 1]);
}

/** Rehber bitince "Sıradaki adıma dön" hedefi: 13 sırasıyla ilk "sıradaki" üretim adımı; yoksa null. */
export function siradakiUretim13(a13: ReadonlyArray<Adim13>, birlesik: ReadonlyArray<BirlesikAdim>, durumlar: Record<string, AdimDurumu>): Adim13 | null {
  return uretimAdaylari(a13, birlesik, durumlar).find((x) => x.u?.durum === 'siradaki')?.a ?? null;
}
