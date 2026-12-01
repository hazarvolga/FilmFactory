import type { Adim13Kimlik } from '../../onUcAdim/adim13';
import type { KolonBaglami, KolonTanimi } from '../kolonTipleri';
import type { Kaynak, KolonVerisi } from '../useKolonVerisi';
import { cekimKolonlari } from './cekim';
import { dailiesKolonlari } from './dailies';
import { kurguKolonlari } from './kurgu';
import { masterKolonlari } from './master';
import { animatikKolonlari, skorKolonlari } from './muzikIkiye';
import { sesKolonlari } from './ses';
import { storyboardKolonlari } from './storyboard';
import { teslimKolonlari } from './teslim';

/** Üç kolona oturan üretim adımları (13 adım kimliği). Animatik ve Skor aynı BesteciView'in iki örneğidir (R15). */
export type UretimAdimi = Extract<Adim13Kimlik, 'storyboard' | 'animatik' | 'cekim' | 'dailies' | 'kurgu' | 'skor' | 'ses' | 'master' | 'teslim'>;

export interface KolonTanimKaydi {
  /** Orta kolonun bölge adı ("<ad>: bu adımın işi"). */
  adimAd: string;
  kaynaklar: ReadonlyArray<Kaynak>;
  tanim: (v: KolonVerisi, b: KolonBaglami) => KolonTanimi;
}

/** Her kayıt plan listesini okur: plan seçici ve çekmece her ekrandan açılır. */
export const KOLON_TANIMLARI: Record<UretimAdimi, KolonTanimKaydi> = {
  storyboard: { adimAd: 'Storyboard', kaynaklar: ['storyboard', 'intent', 'lookDna'], tanim: storyboardKolonlari },
  animatik: { adimAd: 'Animatik', kaynaklar: ['storyboard', 'music'], tanim: animatikKolonlari },
  cekim: { adimAd: 'Çekim', kaynaklar: ['storyboard', 'dailies', 'approvals', 'pickup', 'intent'], tanim: cekimKolonlari },
  dailies: { adimAd: 'Dailies', kaynaklar: ['storyboard', 'dailies', 'queue'], tanim: dailiesKolonlari },
  kurgu: { adimAd: 'Kurgu', kaynaklar: ['storyboard', 'dailies', 'edit', 'pickup'], tanim: kurguKolonlari },
  skor: { adimAd: 'Skor', kaynaklar: ['storyboard', 'edit', 'approvals', 'music'], tanim: skorKolonlari },
  ses: { adimAd: 'Ses & miks', kaynaklar: ['storyboard', 'music', 'audio', 'edit'], tanim: sesKolonlari },
  master: { adimAd: 'Master', kaynaklar: ['storyboard', 'edit', 'master'], tanim: masterKolonlari },
  teslim: { adimAd: 'Teslim', kaynaklar: ['storyboard', 'master'], tanim: teslimKolonlari },
};

/** Eski sekme adı → üretim adımı (`besteci` tek başına verildiğinde Skor; sayfa her zaman adımı açıkça geçirir). */
export const SEKME_ADIMI: Record<string, UretimAdimi> = {
  storyboard: 'storyboard', besteci: 'skor', ses: 'ses', cekim: 'cekim', dailies: 'dailies', kurgu: 'kurgu', master: 'master', lisans: 'teslim',
};
