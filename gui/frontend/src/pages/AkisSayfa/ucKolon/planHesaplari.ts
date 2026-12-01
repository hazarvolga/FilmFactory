import type { DailiesData, DailiesGroup, PickupKaydi, PickupListesi } from '../../../types';

/** Bekleyen pickup: bir sonraki çekim koşusuna sunucunun kendiliğinden eklediği durumlar (`cekim_kuyrugu.py`). */
const BEKLEYEN_PICKUP = new Set(['acik', 'planlandi']);

function gruplar(dailies: DailiesData | undefined): DailiesGroup[] {
  return Array.isArray(dailies?.groups) ? dailies.groups : [];
}

function takeler(g: DailiesGroup) {
  return Array.isArray(g.takes) ? g.takes : [];
}

/** Planın seçili take'i var mı (oy SECILDI ya da sunucunun bildirdiği `selected_take`). */
export function seciliVar(g: DailiesGroup): boolean {
  return Boolean(g.selected_take) || takeler(g).some((t) => (t.karar ?? '').toUpperCase() === 'SECILDI');
}

/**
 * Çekim'e dönen planlar: take'i olan, hiç SECILDI'si olmayan ve en az bir RED'i olan planlar.
 * Yeni kayıt yok; `GET /dailies`'ten türetilir (spec R11). Plan sırası korunur.
 */
export function yenidenCekilecekler(dailies: DailiesData | undefined): string[] {
  return gruplar(dailies)
    .filter((g) => takeler(g).length > 0 && !seciliVar(g) && takeler(g).some((t) => (t.karar ?? '').toUpperCase() === 'RED'))
    .map((g) => g.shot_id);
}

export function bekleyenPickuplar(p: PickupListesi | undefined): PickupKaydi[] {
  const liste = Array.isArray(p?.pickups) ? p.pickups : [];
  return liste.filter((k) => BEKLEYEN_PICKUP.has(k.durum));
}

export function planTakeSayisi(dailies: DailiesData | undefined): Record<string, number> {
  return Object.fromEntries(gruplar(dailies).map((g) => [g.shot_id, takeler(g).length]));
}
