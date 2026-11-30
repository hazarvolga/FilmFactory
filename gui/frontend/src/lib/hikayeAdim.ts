import { aspectFromBrief, parseBrief } from './brief';
import { parseSureSn, turSecimi } from './briefTemel';
import type { Story } from './story';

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
