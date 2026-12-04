import type { IsOzeti, KuyrukVerisi } from '../api';

/** Bekleyen kuyruk öğeleri + çalışan işler. Kaynaklardan biri bilinmiyorsa sayı da bilinmez (yanıltıcı 0 gösterilmez). */
export function isSirasi(kuyruk: KuyrukVerisi | null, isler: IsOzeti[] | null): number | null {
  if (kuyruk === null || isler === null) return null;
  const bekleyen = kuyruk.items.filter((i) => i.durum === 'bekliyor').length;
  const calisan = isler.filter((i) => i.status === 'running').length;
  return bekleyen + calisan;
}
