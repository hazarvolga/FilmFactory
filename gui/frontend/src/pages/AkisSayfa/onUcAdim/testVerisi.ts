import type { AkisSayfa, SayfaAdim } from '../../../lib/akisSayfa';
import type { UretimDurum } from '../../../lib/uretimDurum';
import type { GuiStage } from '../../../types';
import { birlesikAdimlar, URETIM_SEKMELERI } from '../adimModeli';

/** Testler için: gerçek workflow.json'daki 8 hazırlık adımı (kimlik, hedef sekmesi, onay). */
const GERCEK: ReadonlyArray<[string, string, string, boolean]> = [
  ['temel', 'Temel bilgiler', 'brief', false], ['anlatim', 'Anlatım', 'brief', false],
  ['gorsel_kurallar', 'Ton ve stil', 'mimari', true], ['sahneler', 'Sahneler', 'brief', false],
  ['kimlikler', 'Kadro ve mekânlar', 'mimari', false], ['senaryo', 'Senaryo', 'brief', false],
  ['gorsel_kimlik', 'Önizleme ve kilit', 'mimari', false], ['kapilar', 'Kapılar', 'brief', false],
];

export function hAdim(id: string, ad: string, sekme: string, durum: SayfaAdim['durum'] = 'sirada', onay = false): SayfaAdim {
  return { id, ad, aciklama: '', durum, ozet: `${ad} özeti`, bagli_adimlar: [], sert_kapi: id === 'kapilar', kilit: 'sirali', hedef: { sekme, alt: 'x' }, eylem: null, onay };
}

export function gercekSayfa(durumlar: Record<string, SayfaAdim['durum']> = {}, simdi: string | null = null, ek: SayfaAdim[] = []): AkisSayfa {
  return {
    adimlar: [...GERCEK.map(([id, ad, s, o]) => hAdim(id, ad, s, durumlar[id] ?? 'sirada', o)), ...ek],
    simdi, toplam: 8, yapilan: 0, kilit: { tumu_acik: false, kayitlar: [] },
  };
}

export function evreler(durumlar: Record<string, string> = {}): GuiStage[] {
  return URETIM_SEKMELERI.map((s, index) => ({ id: s.id, index, name: s.id, status: durumlar[s.id] ?? 'BEKLIYOR', meta: '' }));
}

export const birlesik = (s: AkisSayfa, st?: GuiStage[]) => birlesikAdimlar(s, st);

export function udYap(ek: Partial<UretimDurum> = {}): UretimDurum {
  return {
    muzik_modu: 'music_first', muzik_modu_kayitli: false,
    kilit_1: { durum: 'yok', zaman: null, not: null, kaynak: null }, kilit_2: { durum: 'yok', zaman: null, not: null, kaynak: null },
    look_dna: { var: false, kilitli: false, uyari_sayisi: 0 }, niyet_bayat: [], tahta_sayisi: 0, animatik_sayisi: 0,
    maketli_cue_sayisi: 0, take_sayisi: 0, klip_sayisi: 0, tema_bayat: [], miks: 'yok', lisans: 'yok', hatalar: [], ...ek,
  };
}
