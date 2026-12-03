import type { OmurgaAdim } from '../api';
import { BITMIS_DURUMLAR } from '../ekranlar';

export type AkisGrupAdi = 'Hazırlık' | 'Prodüksiyon' | 'Post ve teslim';

export interface AkisSatiri {
  ad: string;
  durum: 'bitti' | 'simdi' | 'bekliyor' | 'bayat';
  ozet: string;
}

export type KilitDurum = 'onayli' | 'acik' | 'bilinmiyor';

const GRUPLAR: ReadonlyArray<{ ad: AkisGrupAdi; ekranlar: readonly string[] }> = [
  { ad: 'Hazırlık', ekranlar: ['Başlangıç', 'Hikâye', 'Storyboard', 'Animatik'] },
  { ad: 'Prodüksiyon', ekranlar: ['Çekim', 'Dailies', 'Kurgu'] },
  { ad: 'Post ve teslim', ekranlar: ['Skor ve ses', 'Master', 'Teslim'] },
];

/** Ayrı satır olmayan, Hikâye satırına katılan aşamalar (ekranlar.ts HIKAYEYE_KATILAN ile aynı kural). */
const HIKAYEYE_KATILAN: Readonly<Record<string, string>> = { Look: 'Hikâye', Kimlikler: 'Hikâye' };

function satirAdinaCevir(ekranAdi: string): string {
  return HIKAYEYE_KATILAN[ekranAdi] ?? ekranAdi;
}

function adimlarByAd(adimlar: OmurgaAdim[], ekranlar: Record<string, string>): Map<string, OmurgaAdim[]> {
  const harita = new Map<string, OmurgaAdim[]>();
  for (const a of adimlar) {
    const ham = ekranlar[String(a.ekran)];
    if (!ham) continue;
    const ad = satirAdinaCevir(ham);
    harita.set(ad, [...(harita.get(ad) ?? []), a]);
  }
  return harita;
}

function satirDurumu(adimlar: OmurgaAdim[]): 'bitti' | 'bayat' | 'acik' {
  if (adimlar.some((a) => a.durum === 'bayat')) return 'bayat';
  if (adimlar.length > 0 && adimlar.every((a) => BITMIS_DURUMLAR.has(a.durum))) return 'bitti';
  return 'acik';
}

export function akisGruplari(
  adimlar: OmurgaAdim[],
  ekranlar: Record<string, string>,
): { ad: AkisGrupAdi; satirlar: AkisSatiri[] }[] {
  const gorunenAdlar = new Set(Object.values(ekranlar).map(satirAdinaCevir));
  const byAd = adimlarByAd(adimlar, ekranlar);
  let simdiVerildi = false;
  return GRUPLAR.map((g) => ({
    ad: g.ad,
    satirlar: g.ekranlar
      .filter((ad) => gorunenAdlar.has(ad))
      .map((ad): AkisSatiri => {
        const buAdimlar = byAd.get(ad) ?? [];
        const d = satirDurumu(buAdimlar);
        if (d === 'bayat') {
          const neden = buAdimlar.find((a) => a.durum === 'bayat')?.neden?.trim();
          return { ad, durum: 'bayat', ozet: neden || 'Çıktı güncellenmeli.' };
        }
        if (d === 'bitti') return { ad, durum: 'bitti', ozet: `${buAdimlar.length} / ${buAdimlar.length} adım` };
        if (buAdimlar.length === 0) return { ad, durum: 'bekliyor', ozet: '' };
        const bitmis = buAdimlar.filter((a) => BITMIS_DURUMLAR.has(a.durum)).length;
        const durum = simdiVerildi ? 'bekliyor' : 'simdi';
        simdiVerildi = true;
        return { ad, durum, ozet: `${bitmis} / ${buAdimlar.length} adım` };
      }),
  }));
}

function kilitOf(adimlar: OmurgaAdim[], id: string): KilitDurum {
  const a = adimlar.find((x) => x.id === id);
  if (!a) return 'bilinmiyor';
  return a.durum === 'gecti' || a.durum === 'onayli' ? 'onayli' : 'acik';
}

export function kilitDurumu(adimlar: OmurgaAdim[]): { onProduksiyon: KilitDurum; goruntu: KilitDurum } {
  return { onProduksiyon: kilitOf(adimlar, 'k1'), goruntu: kilitOf(adimlar, 'k2') };
}
