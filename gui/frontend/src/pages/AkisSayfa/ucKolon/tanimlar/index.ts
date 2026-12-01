import type { URETIM_SEKMELERI } from '../../adimModeli';
import type { KolonBaglami, KolonTanimi } from '../kolonTipleri';
import type { Kaynak, KolonVerisi } from '../useKolonVerisi';
import { cekimKolonlari } from './cekim';
import { dailiesKolonlari } from './dailies';

export type UretimSekme = (typeof URETIM_SEKMELERI)[number]['id'];

export interface KolonTanimKaydi {
  /** Orta kolonun bölge adı ("<ad>: bu adımın işi"). */
  adimAd: string;
  kaynaklar: ReadonlyArray<Kaynak>;
  tanim: (v: KolonVerisi, b: KolonBaglami) => KolonTanimi;
}

/** Üç kolona oturan üretim ekranları; kaydı olmayan sekme bugünkü gibi tek kolon çizilir. */
export const KOLON_TANIMLARI: Partial<Record<UretimSekme, KolonTanimKaydi>> = {
  cekim: { adimAd: 'Çekim', kaynaklar: ['storyboard', 'dailies', 'approvals', 'pickup', 'intent'], tanim: cekimKolonlari },
  dailies: { adimAd: 'Dailies', kaynaklar: ['storyboard', 'dailies', 'queue'], tanim: dailiesKolonlari },
};
