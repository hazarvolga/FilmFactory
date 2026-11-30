import { aspectFromBrief, parseBrief } from './brief';
import { parseSureSn, turSecimi } from './briefTemel';
import { DURUM_ETIKET, yapisalMi, type Durum, type Story } from './story';

export interface HikayeAdim { id: string; ad: string; durum: Durum | 'bos'; not: string }

/** Tek adım göstergesi: yalnız sunucunun zaten verdiği durumlar. Bağlantı için hikâye durumunda alan yok: durumsuz (bos). */
export function hikayeAdimlari(story: Story | null, anlatimVar: boolean): HikayeAdim[] {
  const yapisal = yapisalMi(story?.anlatim_tur?.tur);
  const sin = story?.sinopsis.durum ?? 'yok';
  const sen = story?.senaryo;
  const sahne = sen?.sahne ?? 0;
  return [
    { id: 'anlatim', ad: 'Anlatım', durum: anlatimVar || story?.anlatim.var ? 'onayli' : 'yok', not: anlatimVar || story?.anlatim.var ? 'Yazıldı' : DURUM_ETIKET.yok },
    yapisal
      ? { id: 'plan', ad: 'Plan listesi', durum: sahne > 0 ? 'taslak' : 'yok', not: sahne > 0 ? 'Aktarıldı' : DURUM_ETIKET.yok }
      : { id: 'sinopsis', ad: 'Sinopsis', durum: sin, not: DURUM_ETIKET[sin] },
    { id: 'sahneler', ad: 'Sahneler', durum: sahne > 0 ? 'taslak' : 'yok', not: sahne > 0 ? `${sahne} sahne` : DURUM_ETIKET.yok },
    { id: 'senaryo', ad: 'Senaryo', durum: sen?.durum ?? 'yok', not: DURUM_ETIKET[sen?.durum ?? 'yok'] },
    { id: 'baglanti', ad: 'Bağlantı', durum: 'bos', not: 'Kontroller sekmesinde' },
  ];
}

/** "Tür: Fragman · 60 sn · 21:9": Temel Bilgiler'den salt okunur bağlam satırı. Boş parçalar atlanır. */
export function hikayeBaglamSatiri(briefMd: string, projeEnBoy = ''): string {
  const tur = turSecimi(briefMd) || parseBrief(briefMd).find((r) => r.key === 'tur')?.value.trim() || '';
  const sureMetni = parseBrief(briefMd).find((r) => r.key === 'sure')?.value.trim() ?? '';
  const sn = parseSureSn(sureMetni);
  const sure = sn !== null ? `${Math.round(sn * 100) / 100} sn` : sureMetni;
  const enBoy = aspectFromBrief(briefMd) ?? projeEnBoy;
  return [tur && `Tür: ${tur}`, sure, enBoy].filter(Boolean).join(' · ');
}

/** Temel bilgiler, zincir üretildiğinden beri değişti mi? İki alan da metin ve farklıysa. Alan yoksa: hayır. */
export function temelBayatMi(story: Story | null): boolean {
  return typeof story?.temel_hash === 'string' && typeof story.temel_kaynak === 'string' && story.temel_hash !== story.temel_kaynak;
}

export type HikayeEylem = 'anlatim' | 'sinopsis' | 'senaryo' | 'baglanti' | 'mimari';
export interface Siradaki { cumle: string; etiket: string; eylem: HikayeEylem }

/** Sayfa başlığındaki tek durum cümlesi ve tek ana eylem. Hikâye durumu bilinmiyorsa eski davranış: görsel sürekliliğe geç. */
export function siradakiHikaye(story: Story | null, anlatimVar: boolean): Siradaki {
  const gecis: Siradaki = { cumle: 'Hikâye hazır. Sıradaki: görsel süreklilik.', etiket: 'Görsel sürekliliğe geç', eylem: 'mimari' };
  if (!story) return gecis;
  if (!anlatimVar && !story.anlatim.var) return { cumle: 'Önce filminizi anlatın.', etiket: 'Anlatıma git', eylem: 'anlatim' };
  const sahne = story.senaryo.sahne;
  if (sahne === 0) {
    return yapisalMi(story.anlatim_tur?.tur)
      ? { cumle: 'Plan listeniz sahnelere çevrilmeyi bekliyor.', etiket: 'Plan ve sahnelere çevir', eylem: 'sinopsis' }
      : { cumle: 'Sinopsis ve sahneler henüz yazılmadı.', etiket: 'Sinopsise git', eylem: 'sinopsis' };
  }
  if (story.senaryo.durum !== 'onayli') {
    return { cumle: `${sahne} sahne hazır. Sıradaki: senaryoyu inceleyip onaylamanız.`, etiket: 'Senaryoyu incele', eylem: 'senaryo' };
  }
  return gecis;
}
