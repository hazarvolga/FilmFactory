import type { EditOverview } from '../types';

type Export = EditOverview['exports'][number];

/** Önizlenen kurgu çıktısı mevcut kurguya ait değilse (bayat) ya da hangi kurgudan geldiği kanıtlanamıyorsa kısa uyarı; eşleşiyorsa null. */
export function miksUyari(e: Pick<Export, 'miks_durum' | 'miks_neden'> | undefined): string | null {
  if (!e?.miks_durum || e.miks_durum === 'tamam') return null;
  const ek = e.miks_neden ? `: ${e.miks_neden}` : '';
  return e.miks_durum === 'bayat'
    ? `Bu çıktı mevcut kurguya ait değil${ek}`
    : `Bu çıktının hangi kurgudan geldiği kanıtlanamıyor${ek}`;
}
