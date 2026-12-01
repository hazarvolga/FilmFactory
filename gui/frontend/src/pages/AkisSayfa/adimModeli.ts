import type { AkisSayfa, SayfaAdim } from '../../lib/akisSayfa';
import { tabInfo, type TabStatus } from '../../lib/stages';
import type { GuiStage } from '../../types';

export type Faz = 'hazirlik' | 'uretim';
export type UretimDurum = 'tamam' | 'siradaki' | 'bekliyor' | 'atlandi' | 'bilinmiyor';

export interface BirlesikAdim {
  id: string;
  ad: string;
  faz: Faz;
  /** 1 tabanlı, birleşik listedeki yer. */
  sira: number;
  hazirlik?: SayfaAdim;
  uretim?: { sekme: string; durum: UretimDurum; etiket: string; ozet: string };
}

/** Kimlikler eski sekme adresleridir (`#/film/<slug>/<id>` bu adıma yönlenir); adlar eski sekme etiketleridir. */
export const URETIM_SEKMELERI: ReadonlyArray<{ id: 'storyboard' | 'besteci' | 'ses' | 'cekim' | 'dailies' | 'kurgu' | 'master' | 'lisans'; ad: string }> = [
  { id: 'storyboard', ad: 'Niyet & Storyboard' },
  { id: 'besteci', ad: 'Müzik' },
  { id: 'ses', ad: 'Ses & Miks' },
  { id: 'cekim', ad: 'Çekim' },
  { id: 'dailies', ad: 'Dailies' },
  { id: 'kurgu', ad: 'Kurgu' },
  { id: 'master', ad: '4K Master' },
  { id: 'lisans', ad: 'Lisans' },
];

const DURUM_ESLEME: Record<TabStatus, UretimDurum> = {
  done: 'tamam',
  next: 'siradaki',
  wait: 'bekliyor',
  skip: 'atlandi',
  unknown: 'bilinmiyor',
};

/** Önce hazırlık adımları (sunucu sırasıyla), sonra 8 üretim adımı. */
export function birlesikAdimlar(sayfa: AkisSayfa, stages: GuiStage[] | undefined): BirlesikAdim[] {
  const hazirlik: BirlesikAdim[] = sayfa.adimlar.map((a, i) => ({
    id: a.id, ad: a.ad, faz: 'hazirlik', sira: i + 1, hazirlik: a,
  }));
  const uretim: BirlesikAdim[] = URETIM_SEKMELERI.map((s, i) => {
    const bilgi = tabInfo(s.id, stages);
    return {
      id: `uretim:${s.id}`, ad: s.ad, faz: 'uretim', sira: hazirlik.length + i + 1,
      uretim: { sekme: s.id, durum: DURUM_ESLEME[bilgi.status], etiket: bilgi.label, ozet: bilgi.meta },
    };
  });
  return [...hazirlik, ...uretim];
}

/**
 * Açılışta açık duracak adım: listede bulunan hazırlık `simdi`si, yoksa ilk sıradaki üretim adımı,
 * ilk bekleyen, üretim durumları hiç bilinmiyorsa (gui_stages yok) ilk üretim adımı, hepsi tamamsa son adım.
 */
export function ilkAcikAdim(adimlar: ReadonlyArray<BirlesikAdim>, sayfa: AkisSayfa): string {
  if (sayfa.simdi && adimlar.some((a) => a.id === sayfa.simdi)) return sayfa.simdi;
  const siradaki = adimlar.find((a) => a.uretim?.durum === 'siradaki');
  if (siradaki) return siradaki.id;
  const bekliyor = adimlar.find((a) => a.uretim?.durum === 'bekliyor');
  if (bekliyor) return bekliyor.id;
  const uretim = adimlar.filter((a) => a.uretim);
  if (uretim.length && uretim.every((a) => a.uretim?.durum === 'bilinmiyor')) return uretim[0].id;
  return adimlar.length ? adimlar[adimlar.length - 1].id : '';
}
