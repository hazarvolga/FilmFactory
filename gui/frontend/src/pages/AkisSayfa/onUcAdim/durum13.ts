import type { SayfaAdim } from '../../../lib/akisSayfa';
import type { UretimDurum } from '../../../lib/uretimDurum';
import type { BirlesikAdim } from '../adimModeli';
import type { Adim13 } from './adim13';
import { durumYap, type AdimDurumu, type Durum5 } from './durumTipleri';
import { kapiDurumu } from './kapiDurumu';
import { uretimSinyali } from './uretimSinyali';

export type { AdimDurumu, Durum5 } from './durumTipleri';

/** Kısmi tamamlanmada "öneri" yalnız Senaryo ve Süreklilik'tedir; taslak çıktısı sayılan alt adım (Anlatım girdi, taslak değil). */
const ONERI_ALTI: Record<string, string> = { senaryo: 'sahneler', sureklilik: 'kimlikler' };

function hazirlikDurumu(adim: Adim13, alt: SayfaAdim[], ud: UretimDurum | null): AdimDurumu {
  const eski = alt.find((a) => a.durum === 'eskimis');
  if (eski) return durumYap('eskimis', 'eskimiş', `${eski.ad}: bir üst adım sonradan değişti`);
  const yapilan = alt.filter((a) => a.durum === 'yapildi');
  if (adim.id === 'sureklilik' && yapilan.some((a) => a.id === 'gorsel_kimlik')) return durumYap('kilitli', 'kilitli');
  if (yapilan.length === alt.length) {
    if (adim.id === 'senaryo' && ud?.look_dna?.kilitli === true) return durumYap('kilitli', 'kilitli', 'Look DNA kilitli');
    return durumYap('onayli', alt.some((a) => a.onay === true || a.id === 'senaryo') ? 'onaylı' : 'tamam');
  }
  // Kısmi tamamlanma yalnız Senaryo ve Süreklilik'te öneridir: taslak alt adımı yapıldı, sonrası değil (spec §12).
  const oneriAlti = ONERI_ALTI[adim.id];
  if (oneriAlti && yapilan.some((a) => a.id === oneriAlti)) return durumYap('oneri', 'öneri');
  return durumYap('bos', 'boş');
}

/**
 * Bir adımın beş durumu (saf). Hazırlık: `GET /akis-sayfa`; üretim: `gui_stages` + `uretim-durum` sinyalleri;
 * kapılar: `uretim-durum.kilit_1/2`. `ud === null` (uç yok ya da hata): kapılar "bilinmiyor", yeni sinyal yok.
 */
export function adimDurumu13(adim: Adim13, birlesik: ReadonlyArray<BirlesikAdim>, ud: UretimDurum | null): AdimDurumu {
  if (adim.kapi) return kapiDurumu(adim.id === 'kilit-2' ? 2 : 1, ud);
  const alt = adim.altlar.map((id) => birlesik.find((b) => b.id === id)).filter((b): b is BirlesikAdim => b !== undefined);
  const hazirlik = alt.map((b) => b.hazirlik).filter((h): h is SayfaAdim => h !== undefined);
  if (hazirlik.length > 0) return hazirlikDurumu(adim, hazirlik, ud);
  const u = alt[0]?.uretim;
  if (!u) return durumYap('bos', 'boş');
  return uretimSinyali(adim.id, u.durum, ud);
}

const CIKTILI = new Set<Durum5>(['oneri', 'onayli']);

/**
 * Kilitten türeyen eskimişlik (spec §7, R9): eskimiş kapının altındaki fazda çıktısı olan (öneri/onaylı) adımlar
 * eskimiş görünür, neden "KİLİT n eskidi: …". Kapsam bir sonraki kapıya ya da listenin sonuna kadar. Yeni nesne döner.
 */
export function kilittenEskime(a13: ReadonlyArray<Adim13>, durumlar: Record<string, AdimDurumu>): Record<string, AdimDurumu> {
  let etkin: { n: number; neden: string | null } | null = null;
  return a13.reduce<Record<string, AdimDurumu>>((acc, a) => {
    const d = durumlar[a.id];
    if (a.kapi) {
      etkin = d?.durum === 'eskimis' ? { n: a.id === 'kilit-2' ? 2 : 1, neden: d.neden } : null;
      return d ? { ...acc, [a.id]: d } : acc;
    }
    if (!d) return acc;
    const k = etkin as { n: number; neden: string | null } | null;
    if (k && CIKTILI.has(d.durum)) {
      return { ...acc, [a.id]: { ...d, durum: 'eskimis', etiket: 'eskimiş', neden: `KİLİT ${k.n} eskidi: ${k.neden ?? 'kilit değişti'}` } };
    }
    return { ...acc, [a.id]: d };
  }, {});
}

/** Bütün adımların durumu (kilitten eskime dahil). */
export function durumlar13(a13: ReadonlyArray<Adim13>, birlesik: ReadonlyArray<BirlesikAdim>, ud: UretimDurum | null): Record<string, AdimDurumu> {
  const ham = Object.fromEntries(a13.map((a) => [a.id, adimDurumu13(a, birlesik, ud)]));
  return kilittenEskime(a13, ham);
}
