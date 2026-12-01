import type { URETIM_SEKMELERI } from '../../adimModeli';
import type { KolonBaglami, KolonTanimi } from '../kolonTipleri';
import type { Kaynak, KolonVerisi } from '../useKolonVerisi';
import { cekimKolonlari } from './cekim';
import { dailiesKolonlari } from './dailies';
import { kurguKolonlari } from './kurgu';
import { masterKolonlari } from './master';
import { muzikKolonlari } from './muzik';
import { sesKolonlari } from './ses';
import { storyboardKolonlari } from './storyboard';
import { teslimKolonlari } from './teslim';

export type UretimSekme = (typeof URETIM_SEKMELERI)[number]['id'];

export interface KolonTanimKaydi {
  /** Orta kolonun bölge adı ("<ad>: bu adımın işi"). */
  adimAd: string;
  kaynaklar: ReadonlyArray<Kaynak>;
  tanim: (v: KolonVerisi, b: KolonBaglami) => KolonTanimi;
}

/** Üç kolona oturan üretim ekranları (her kayıt plan listesini okur: plan seçici ve çekmece her ekrandan). */
export const KOLON_TANIMLARI: Partial<Record<UretimSekme, KolonTanimKaydi>> = {
  storyboard: { adimAd: 'Niyet & Storyboard', kaynaklar: ['storyboard', 'intent', 'lookDna'], tanim: storyboardKolonlari },
  besteci: { adimAd: 'Müzik', kaynaklar: ['storyboard', 'edit', 'approvals', 'music'], tanim: muzikKolonlari },
  ses: { adimAd: 'Ses & Miks', kaynaklar: ['storyboard', 'music', 'audio', 'edit'], tanim: sesKolonlari },
  cekim: { adimAd: 'Çekim', kaynaklar: ['storyboard', 'dailies', 'approvals', 'pickup', 'intent'], tanim: cekimKolonlari },
  dailies: { adimAd: 'Dailies', kaynaklar: ['storyboard', 'dailies', 'queue'], tanim: dailiesKolonlari },
  kurgu: { adimAd: 'Kurgu', kaynaklar: ['storyboard', 'dailies', 'edit', 'pickup'], tanim: kurguKolonlari },
  master: { adimAd: '4K Master', kaynaklar: ['storyboard', 'edit', 'master'], tanim: masterKolonlari },
  lisans: { adimAd: 'Lisans', kaynaklar: ['storyboard', 'master'], tanim: teslimKolonlari },
};
