import { useEffect, useMemo, useState } from 'react';
import type { AkisSayfa } from '../../lib/akisSayfa';
import type { UretimDurum } from '../../lib/uretimDurum';
import type { GuiStage } from '../../types';
import { birlesikAdimlar, type BirlesikAdim } from './adimModeli';
import { adimlar13, sekansGosterilir, type Adim13 } from './onUcAdim/adim13';
import { adresHedefi13, BOLGE_ALTI, LOOK_ILK_ALT, lookSekmesi, MUZIK_ALTI, SEKANS_ALTI, ilkAcikAdim13, kanonikAdres13 } from './onUcAdim/adres13';
import { durumlar13, type AdimDurumu } from './onUcAdim/durum13';

/** Çözülmüş seçim: 13 adımdan biri, açık alt sekme ve o sekmenin birleşik adımı (K2'de yok). */
export interface CozulmusSecim {
  adim: Adim13;
  alt: string | null;
  /** Orta kolonun aracı: alt sekmenin birleşik adımı; Brief bölge sekmesinde `kapilar`. */
  birlesik: BirlesikAdim | null;
  /** Kanonik adres (seçim anahtarı). */
  anahtar: string;
}

export interface AdimSecimi {
  birlesik: BirlesikAdim[];
  a13: Adim13[];
  durumlar: Record<string, AdimDurumu>;
  /** Etkin seçim; veri yokken null. */
  secim: CozulmusSecim | null;
  /** Seçim anahtarı: herhangi bir adres (`adresHedefi13` ile çözülür); null → ilk açık adım. */
  setSecili: (anahtar: string | null) => void;
  /** İlk seçim üretim durumları için bekliyor (en çok `BEKLEME_ZAMAN_ASIMI_MS`): çalışma alanı yer tutucu gösterir. */
  secimBekliyor: boolean;
  /**
   * Üretim durumları bekleniyor (state yükleniyor, rehberden bağımsız; zaman aşımına kadar). Çözümü aşama/onay durumuna
   * bağlı adresler (`besteci`) bu sürede uygulanmaz (`useAdresSecimi`).
   */
  durumBekleniyor: boolean;
}

export const BEKLEME_ZAMAN_ASIMI_MS = 4000;

interface Model { birlesik: BirlesikAdim[]; a13: Adim13[]; durumlar: Record<string, AdimDurumu> }

function coz(anahtar: string | null, m: Model, veri: AkisSayfa): CozulmusSecim | null {
  const h = anahtar === null ? null : adresHedefi13(anahtar, m.a13, m.birlesik, veri, m.durumlar);
  const s = h ?? ilkAcikAdim13(m.a13, m.birlesik, m.durumlar, veri);
  const adim = s ? m.a13.find((a) => a.id === s.adim) : undefined;
  if (!s || !adim) return null;
  const alt = s.alt === 'gorsel_kurallar' ? LOOK_ILK_ALT : s.alt;
  const birlesikId = alt === BOLGE_ALTI ? adim.bolgeAlti ?? null
    : alt === SEKANS_ALTI || alt === MUZIK_ALTI ? null
    : lookSekmesi(alt) ? 'gorsel_kurallar' : alt;
  return { adim, alt, birlesik: m.birlesik.find((b) => b.id === birlesikId) ?? null, anahtar: kanonikAdres13({ adim: s.adim, alt }) };
}

/**
 * 13 adımlık model ve seçim. Seçim ilk veride ilk açık adımla sabitlenir; arka plan yenilemesi onu oynatmaz.
 * Seçili anahtar artık çözülmüyorsa (ör. sunucu adımı kaldırdı) ilk açık adıma düşülür. `stagesBekleniyor`: rehber
 * bitmiş ama üretim durumları gelmemişse sabitleme en çok 4 sn beklenir. Yalnız seçimdir: istek göndermez.
 */
export function useAdimSecimi(slug: string, veri: AkisSayfa | null, stages: GuiStage[] | undefined, stagesBekleniyor: boolean, ud: UretimDurum | null): AdimSecimi {
  const [secili, setSecili] = useState<string | null>(null);
  useEffect(() => { setSecili(null); }, [slug]);
  const model = useMemo<Model>(() => {
    const birlesik = veri ? birlesikAdimlar(veri, stages) : [];
    const a13 = adimlar13(birlesik, { sekans: sekansGosterilir(veri?.film_tur) });
    return { birlesik, a13, durumlar: durumlar13(a13, birlesik, ud) };
  }, [veri, stages, ud]);
  const cozulen = veri && secili !== null ? coz(secili, model, veri) : null;
  const secim = cozulen ?? (veri ? coz(null, model, veri) : null);
  const [zamanAsimi, setZamanAsimi] = useState(false);
  useEffect(() => { setZamanAsimi(false); }, [slug]);
  // Durumlar (state) bekleniyor: rehberden bağımsız; zaman aşımı bu durumda hep işler.
  const durumBekleniyor = stagesBekleniyor && veri !== null && !zamanAsimi;
  // İlk seçimin bekletilmesi yalnız rehber bitmişken (açılış adımı üretim durumuna bağlı).
  const bekle = durumBekleniyor && veri !== null && veri.simdi === null;
  const secimBekliyor = bekle && secili === null;
  useEffect(() => {
    if (!durumBekleniyor) return;
    const t = setTimeout(() => setZamanAsimi(true), BEKLEME_ZAMAN_ASIMI_MS);
    return () => clearTimeout(t);
  }, [durumBekleniyor]);

  const ilk = veri ? coz(null, model, veri)?.anahtar ?? null : null;
  useEffect(() => {
    if (veri && secili === null && !bekle && ilk) setSecili(ilk);
  }, [veri, secili, ilk, bekle]);

  return { ...model, secim, setSecili, secimBekliyor, durumBekleniyor };
}
