import type { AkisSayfa, SayfaAdim } from '../../../lib/akisSayfa';
import type { BirlesikAdim } from '../adimModeli';
import type { AdimBag } from '../ucKolon/kolonTipleri';
import { adim13Etiketi, type Adim13 } from './adim13';
import { adimAnahtari, adresHedefi13, kanonikAdres13, siradakiUretim13 } from './adres13';
import type { AdimDurumu } from './durumTipleri';

export interface Hedefler13 {
  onceki: AdimBag | null;
  sonraki: AdimBag | null;
  /** Hazırlık `simdi`si (listede varsa). */
  simdi: SayfaAdim | null;
  /** Geri dönülecek yer: hazırlık şimdisi, rehber bitmişse 13 sırasında ilk "sıradaki" üretim adımı; seçiliyse null. */
  donus: AdimBag | null;
  /** Rehber bitince sunucunun önerdiği ekran (`sonraki_ekran`); yalnız hazırlık/kapı adımında ve Devam'dan farklıysa. */
  ana: { id: string; etiket: string } | null;
}

interface Girdi {
  a13: ReadonlyArray<Adim13>;
  birlesik: ReadonlyArray<BirlesikAdim>;
  durumlar: Record<string, AdimDurumu>;
  veri: AkisSayfa;
  /** Seçili adım kimliği ve seçim anahtarı (kanonik adres). */
  adimId: string;
  anahtar: string;
  uretimSecili: boolean;
}

export const adimBagi = (a: Adim13): AdimBag => ({ id: adimAnahtari(a), ad: adim13Etiketi(a) });

function donusHedefi(g: Girdi, simdi: SayfaAdim | null): AdimBag | null {
  if (simdi) {
    const h = adresHedefi13(simdi.id, g.a13, g.birlesik, g.veri, g.durumlar);
    const id = kanonikAdres13(h);
    return h && id !== g.anahtar ? { id, ad: simdi.ad } : null;
  }
  const s = siradakiUretim13(g.a13, g.birlesik, g.durumlar);
  return s && s.id !== g.adimId ? { ...adimBagi(s), sirada: true } : null;
}

function anaHedefi(g: Girdi, sonraki: AdimBag | null): Hedefler13['ana'] {
  const se = g.veri.sonraki_ekran;
  if (g.veri.simdi !== null || g.uretimSecili || !se || typeof se.sekme !== 'string') return null;
  const h = adresHedefi13(se.sekme, g.a13, g.birlesik, g.veri, g.durumlar);
  if (!h) return null;
  const id = kanonikAdres13(h);
  return id === sonraki?.id || id === g.anahtar ? null : { id, etiket: se.ad ?? id };
}

/** Alt eylemin hedefleri (saf): 13 sırasında önceki/sonraki, dönüş ve rehber bitince ana eylem. */
export function hedefler13(g: Girdi): Hedefler13 {
  const i = g.a13.findIndex((a) => a.id === g.adimId);
  const simdi = g.veri.adimlar.find((a) => a.id === g.veri.simdi) ?? null;
  const onceki = i > 0 ? adimBagi(g.a13[i - 1]) : null;
  const sonraki = i >= 0 && i + 1 < g.a13.length ? adimBagi(g.a13[i + 1]) : null;
  return { onceki, sonraki, simdi, donus: donusHedefi(g, simdi), ana: anaHedefi(g, sonraki) };
}
