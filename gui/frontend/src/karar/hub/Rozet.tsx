import type { ReactNode } from 'react';

export type RozetDurum = 'hazir' | 'secili' | 'bekliyor' | 'hata';

const VARSAYILAN_METIN: Record<RozetDurum, string> = {
  hazir: 'Hazır',
  secili: 'Seçili',
  bekliyor: 'Bekliyor',
  hata: 'Hata',
};

export function Rozet({ durum, children }: { durum: RozetDurum; children?: ReactNode }) {
  return <span className={`hub-rozet hub-rozet--${durum}`}>{children ?? VARSAYILAN_METIN[durum]}</span>;
}
