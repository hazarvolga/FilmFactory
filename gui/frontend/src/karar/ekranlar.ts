import type { OmurgaAdim } from './api';

export interface EkranDurumu {
  no: number;
  ad: string;
  durum: 'bitti' | 'simdi' | 'gelecek' | 'bayat';
  oran: number;
  neden: string | null;
}

export const BITMIS_DURUMLAR = new Set(['gecti', 'onayli', 'uygulanmaz']);

function ekranSayisi(ekranlar: Record<string, string>): number {
  const n = Object.keys(ekranlar).length;
  return n > 0 ? n : 12;
}

export function ekranOzeti(
  adimlar: OmurgaAdim[],
  ekranlar: Record<string, string>,
  simdiki: string | null,
): EkranDurumu[] {
  const toplam = ekranSayisi(ekranlar);
  const simdiIdx = simdiki ? adimlar.findIndex((a) => a.id === simdiki) : -1;
  const hepsiBitmis =
    adimlar.length > 0 && adimlar.every((a) => BITMIS_DURUMLAR.has(a.durum));

  if (simdiki === null && hepsiBitmis) {
    return Array.from({ length: toplam }, (_, i) => {
      const no = i + 1;
      return {
        no,
        ad: ekranlar[String(no)] ?? String(no),
        durum: 'bitti',
        oran: 1,
        neden: null,
      };
    });
  }

  let simdikiEkran: number;
  if (simdiIdx >= 0) {
    simdikiEkran = adimlar[simdiIdx].ekran;
  } else {
    const ilkBekleyen = adimlar.find((a) => !BITMIS_DURUMLAR.has(a.durum));
    simdikiEkran = ilkBekleyen ? ilkBekleyen.ekran : 1;
  }

  const simdikiEkranAdi = ekranlar[String(simdikiEkran)] ?? String(simdikiEkran);

  return Array.from({ length: toplam }, (_, i) => {
    const no = i + 1;
    const ad = ekranlar[String(no)] ?? String(no);

    const buEkran = adimlar.filter((a) => a.ekran === no);
    if (no === simdikiEkran) {
      const bitmis = buEkran.filter((a) => BITMIS_DURUMLAR.has(a.durum)).length;
      const oran = buEkran.length > 0 ? bitmis / buEkran.length : 0;
      return { no, ad, durum: 'simdi', oran, neden: null };
    }

    const bayat = buEkran.find((a) => a.durum === 'bayat');
    if (bayat) return { no, ad, durum: 'bayat', oran: 0, neden: bayat.neden || 'Çıktı güncellenmeli.' };
    if (buEkran.length && buEkran.every((a) => BITMIS_DURUMLAR.has(a.durum))) {
      return { no, ad, durum: 'bitti', oran: 1, neden: null };
    }
    return {
      no,
      ad,
      durum: 'gelecek',
      oran: 0,
      neden: `Önce ${simdikiEkranAdi} tamamlanmalı`,
    };
  });
}

export function durumSatiri(
  adimlar: OmurgaAdim[],
  ekranlar: Record<string, string>,
  simdiki: string | null,
  gozdeki: number | null,
): string {
  const toplamEkran = ekranSayisi(ekranlar);
  const simdiIdx = simdiki ? adimlar.findIndex((a) => a.id === simdiki) : -1;

  if (gozdeki !== null) {
    const gozdekiAdi = ekranlar[String(gozdeki)] ?? String(gozdeki);
    if (simdiIdx >= 0) {
      return `Ekran ${gozdeki}: ${gozdekiAdi} (geçmiş). Pilot duraklatıldı, adım ${simdiIdx + 1} / ${adimlar.length} bekliyor.`;
    }
    return `Ekran ${gozdeki}: ${gozdekiAdi} (geçmiş). Tüm adımlar tamamlandı.`;
  }

  if (simdiIdx >= 0) {
    const adim = adimlar[simdiIdx];
    const ekranAdi = ekranlar[String(adim.ekran)] ?? String(adim.ekran);
    return `Ekran ${adim.ekran} / ${toplamEkran}: ${ekranAdi}. Adım ${simdiIdx + 1} / ${adimlar.length}: ${adim.ad}`;
  }

  if (adimlar.length > 0 && adimlar.every((a) => BITMIS_DURUMLAR.has(a.durum))) {
    return `Tüm ekranlar tamamlandı (${adimlar.length} / ${adimlar.length}).`;
  }

  return '';
}


/** Başlık veya sonraki eylem için, engeli en erken çözebilecek gerçek girdi. */
export function engelHedefi(adim: OmurgaAdim, adimlar: OmurgaAdim[]): OmurgaAdim {
  const girisler = new Set(adim.girdiler ?? []);
  const engel = adimlar.find((a) => girisler.has(a.id) && !BITMIS_DURUMLAR.has(a.durum));
  return engel ? engelHedefi(engel, adimlar) : adim;
}
