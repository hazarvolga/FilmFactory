export type Dna = Record<string, unknown>;

export interface LookDnaState {
  dna: Dna;
  var: boolean;
  kilitli: boolean;
  uyarilar: string[];
  sablon: Dna;
}

export interface DnaField { group: string; key: string; label: string; placeholder: string }

export const DNA_FIELDS: DnaField[] = [
  { group: 'yonetmen_dili', key: 'kamera_mizaci', label: 'Kamera mizacı', placeholder: 'örn. sabit, nefes alan el kamerası' },
  { group: 'yonetmen_dili', key: 'kurgu_ritmi', label: 'Kurgu ritmi', placeholder: 'örn. yavaş, uzun planlar' },
  { group: 'yonetmen_dili', key: 'alan_derinligi', label: 'Alan derinliği', placeholder: 'örn. sığ, arka plan yumuşak' },
  { group: 'dp_lens_kilidi', key: 'en_boy_orani', label: 'En-boy oranı', placeholder: '2.39:1' },
  { group: 'dp_lens_kilidi', key: 'kamera_hareket_siniri', label: 'Kamera hareket sınırı', placeholder: 'örn. yalnız yavaş itme' },
  { group: 'dp_lens_kilidi', key: 'renk_notrlugu', label: 'Renk nötrlüğü', placeholder: 'örn. nötr, LUT yok' },
  { group: 'isik_profili', key: 'ana_yon', label: 'Işığın ana yönü', placeholder: 'örn. soldan yan ışık' },
  { group: 'isik_profili', key: 'kontrast_duzeyi', label: 'Kontrast', placeholder: 'örn. orta-yüksek' },
  { group: 'isik_profili', key: 'sicaklik_tanim', label: 'Renk sıcaklığı', placeholder: 'örn. soğuk gölge, sıcak vurgu' },
  { group: 'isik_profili', key: 'golge_sertligi', label: 'Gölge sertliği', placeholder: 'örn. yumuşak' },
];

export function readField(dna: Dna, f: DnaField): string {
  const g = dna[f.group];
  const v = g && typeof g === 'object' ? (g as Dna)[f.key] : '';
  return typeof v === 'string' ? v : '';
}

/** Değişmez: yeni bir DNA nesnesi döndürür, girdiyi değiştirmez. */
export function writeField(dna: Dna, f: DnaField, value: string): Dna {
  const g = dna[f.group] && typeof dna[f.group] === 'object' ? (dna[f.group] as Dna) : {};
  return { ...dna, [f.group]: { ...g, [f.key]: value } };
}
