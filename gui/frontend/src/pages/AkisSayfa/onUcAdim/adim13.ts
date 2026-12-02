import type { BirlesikAdim } from '../adimModeli';

/** Hazar'ın 13 adım / 4 faz / 2 kilit modeli (spec §6.1). Bugünkü birleşik adımların üstünde saf yeniden gruplama. */
export type Faz4 = 'gelistirme' | 'on_produksiyon' | 'produksiyon' | 'post';
export type Adim13Kimlik =
  | 'brief' | 'senaryo' | 'look' | 'sureklilik' | 'storyboard' | 'animatik' | 'kilit-1'
  | 'cekim' | 'dailies' | 'kurgu' | 'kilit-2' | 'skor' | 'ses' | 'master' | 'teslim';

export interface Adim13 {
  /** Şerit kimliği; kapsanmayan sunucu adımında o adımın kendi kimliği. */
  id: Adim13Kimlik | string;
  /** 1–13; kapılarda ve kapsanmayan adımda null. */
  no: number | null;
  ad: string;
  /** Kapılarda null. */
  faz: Faz4 | null;
  kapi: boolean;
  /** Var olan alt adımlar (birleşik kimlikler); çok altlı adımda orta kolonda alt sekme olur. */
  altlar: string[];
  /** Adım seçilince açılacak alt adım: ilk bitmemiş hazırlık alt adımı, yoksa ilki. */
  varsayilanAlt: string | null;
  /** Brief: "Bölge ve lisans" alt sekmesinin açtığı birleşik adım (`kapilar`); yoksa null. */
  bolgeAlti?: string | null;
  /** Senaryo: salt okunur "Sekanslar" alt sekmesi var (sahneler perdeye göre gruplanır). */
  sekansAlti?: boolean;
}

type Tanim = Omit<Adim13, 'altlar' | 'varsayilanAlt' | 'bolgeAlti' | 'sekansAlti'> & { altAdaylar: string[] };

export const ADIM13_TANIMI: ReadonlyArray<Tanim> = [
  // Brief: Bölge ve lisans (bolgeAlti, ilk sekme) + Temel bilgiler. Anlatım hikâye zincirinin ilk halkasıdır: Senaryo'da.
  { id: 'brief', no: 1, ad: 'Başlangıç', faz: 'gelistirme', kapi: false, altAdaylar: ['temel'] },
  { id: 'senaryo', no: 2, ad: 'Senaryo', faz: 'gelistirme', kapi: false, altAdaylar: ['anlatim', 'sahneler', 'senaryo'] },
  { id: 'look', no: 3, ad: 'Look', faz: 'on_produksiyon', kapi: false, altAdaylar: ['gorsel_kurallar'] },
  { id: 'sureklilik', no: 4, ad: 'Süreklilik', faz: 'on_produksiyon', kapi: false, altAdaylar: ['kimlikler', 'gorsel_kimlik'] },
  { id: 'storyboard', no: 5, ad: 'Storyboard', faz: 'on_produksiyon', kapi: false, altAdaylar: ['uretim:storyboard'] },
  { id: 'animatik', no: 6, ad: 'Animatik', faz: 'on_produksiyon', kapi: false, altAdaylar: ['uretim:besteci'] },
  { id: 'kilit-1', no: null, ad: 'Ön prodüksiyon onayı', faz: null, kapi: true, altAdaylar: ['kapilar'] },
  { id: 'cekim', no: 7, ad: 'Çekim', faz: 'produksiyon', kapi: false, altAdaylar: ['uretim:cekim'] },
  { id: 'dailies', no: 8, ad: 'Dailies', faz: 'produksiyon', kapi: false, altAdaylar: ['uretim:dailies'] },
  { id: 'kurgu', no: 9, ad: 'Kurgu', faz: 'produksiyon', kapi: false, altAdaylar: ['uretim:kurgu'] },
  { id: 'kilit-2', no: null, ad: 'Picture lock', faz: null, kapi: true, altAdaylar: [] },
  { id: 'skor', no: 10, ad: 'Skor', faz: 'post', kapi: false, altAdaylar: ['uretim:besteci'] },
  { id: 'ses', no: 11, ad: 'Ses & miks', faz: 'post', kapi: false, altAdaylar: ['uretim:ses'] },
  { id: 'master', no: 12, ad: 'Master', faz: 'post', kapi: false, altAdaylar: ['uretim:master'] },
  { id: 'teslim', no: 13, ad: 'Teslim', faz: 'post', kapi: false, altAdaylar: ['uretim:lisans'] },
];

export const FAZ_ADLARI: Record<Faz4, string> = {
  gelistirme: 'Geliştirme', on_produksiyon: 'Ön prodüksiyon', produksiyon: 'Prodüksiyon', post: 'Post',
};

const KAPSANAN = new Set(ADIM13_TANIMI.flatMap((t) => t.altAdaylar));

function hedefSekme(a: BirlesikAdim): string | null {
  const h = a.hazirlik?.hedef;
  if (typeof h !== 'object' || h === null) return null;
  const s = (h as { sekme?: unknown }).sekme;
  return typeof s === 'string' ? s : null;
}

function varsayilan(altlar: string[], birlesik: ReadonlyArray<BirlesikAdim>): string | null {
  const acik = altlar.find((id) => {
    const b = birlesik.find((x) => x.id === id);
    return b?.hazirlik !== undefined && b.hazirlik.durum !== 'yapildi';
  });
  return acik ?? altlar[0] ?? null;
}

/** Kapsanmayan hazırlık adımı: `hedef.sekme` brief ise Geliştirme, değilse Ön prodüksiyon sonuna, kendi adıyla. */
function kapsanmayanlar(birlesik: ReadonlyArray<BirlesikAdim>, faz: Faz4): Adim13[] {
  return birlesik
    .filter((b) => b.faz === 'hazirlik' && !KAPSANAN.has(b.id))
    .filter((b) => (hedefSekme(b) === 'brief' ? 'gelistirme' : 'on_produksiyon') === faz)
    .map((b) => ({ id: b.id, no: null, ad: b.ad, faz, kapi: false, altlar: [b.id], varsayilanAlt: b.id }));
}

/**
 * 13 adım + 2 kapı (yalnız var olan alt adımlarla). Alt adımı hiç olmayan hazırlık adımı düşer (boş ekran olmaz);
 * kapılar her zaman vardır. Kapsanmayan sunucu adımı faz sonuna ayrı adım olarak eklenir, asla düşmez.
 */
export function adimlar13(birlesik: ReadonlyArray<BirlesikAdim>, secenek: { sekans?: boolean } = {}): Adim13[] {
  const var_ = new Set(birlesik.map((b) => b.id));
  const sonuc: Adim13[] = [];
  ADIM13_TANIMI.forEach((t, i) => {
    const { altAdaylar, ...geri } = t;
    const altlar = altAdaylar.filter((id) => var_.has(id));
    if (altlar.length > 0 || t.kapi) {
      const bolge = t.id === 'brief' && var_.has('kapilar') ? 'kapilar' : null;
      sonuc.push({ ...geri, altlar, varsayilanAlt: varsayilan(altlar, birlesik), ...(t.id === 'brief' ? { bolgeAlti: bolge } : {}), ...(t.id === 'senaryo' && secenek.sekans !== false ? { sekansAlti: true } : {}) });
    }
    const sonraki = ADIM13_TANIMI[i + 1];
    if (t.faz && sonraki?.faz !== t.faz) sonuc.push(...kapsanmayanlar(birlesik, t.faz));
  });
  return sonuc;
}

/** Alt adımı (birleşik kimlik) kapsayan ilk adım; `uretim:besteci` için Animatik (adres kuralı `adres13.ts`te). */
export function kapsayan(altId: string, a13: ReadonlyArray<Adim13>): Adim13 | null {
  return a13.find((a) => a.altlar.includes(altId)) ?? null;
}

/** Kolon başlıklarında, alt eylemde ve başlıkta tek ad: "7 Çekim", kapılarda "KİLİT 1". */
export function adim13Etiketi(a: Pick<Adim13, 'id' | 'no' | 'ad' | 'kapi'>): string {
  if (a.no !== null) return `${a.no} ${a.ad}`;
  if (a.kapi) return a.id === 'kilit-2' ? 'KİLİT 2' : 'KİLİT 1';
  return a.ad;
}

/**
 * Alt sekmenin ekrandaki adı: sunucudaki `sahneler` adımı sinopsisi yazar ve onaylatır, bu yüzden Senaryo adımında
 * "Sinopsis" görünür. Kimlik ve adres değişmez.
 */
const ALT_ETIKETI: Record<string, string> = { sahneler: 'Sinopsis', anlatim: 'Brief' };
const ALT_ACIKLAMASI: Record<string, string> = { sahneler: 'Anlatımdan yazılan kısa özet; onayınızdan sonra sahneler ona dayanır.' };
export const altEtiketi = (id: string, ad: string): string => ALT_ETIKETI[id] ?? ad;
export const altAciklamasi = (id: string | null): string | null => (id !== null ? ALT_ACIKLAMASI[id] ?? null : null);

/** Kısa formatlar: tek akışlı, sekans ayrımı yapay kalır; Senaryo adımında "Sekanslar" sekmesi gösterilmez. */
const KISA_FORMATLAR = new Set(['fragman', 'reklam', 'klip', 'sosyal medya']);
/** Brief türüne göre Sekanslar sekmesi gösterilir mi; tür bilinmiyorsa (eski film, boş satır) gösterilir. */
export function sekansGosterilir(tur?: string | null): boolean {
  const sade = (tur ?? '').toLocaleLowerCase('tr').replace(/\s+/g, ' ').trim();
  return !KISA_FORMATLAR.has(sade);
}
