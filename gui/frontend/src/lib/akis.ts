export type AkisDurum = 'yapildi' | 'simdi' | 'kilitli';

/** Adımın gideceği yer: workspace sekmesi + (varsa) o sekmedeki alt sekme. */
export interface AkisHedef { sekme: string; alt: string; hikaye_sekmesi?: string }

export interface AkisAdim {
  id: string; ad: string; grup: string; durum: AkisDurum; ozet: string; neden: string; eylem: string;
  hedef: AkisHedef; kilit_nedeni: string; bayat: boolean;
  /** Yönetmenin açık onayını isteyen adım (ör. Ton ve stil). */
  onay?: boolean; onay_eylem?: string;
}

export interface Akis {
  film: string; adimlar: AkisAdim[]; simdi: string | null; sonra: string | null; bitti: boolean;
  ilerleme: { yapildi: number; toplam: number };
  sonraki_ekran: { sekme: string; ad: string };
}

/** Sonraki ekrana (akış bitince) gitmek için hedef. */
export const sonrakiHedef = (a: Akis): AkisHedef => ({ sekme: a.sonraki_ekran.sekme, alt: '' });
