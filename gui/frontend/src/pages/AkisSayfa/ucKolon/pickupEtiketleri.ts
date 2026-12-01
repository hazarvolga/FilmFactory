/** Pickup kayıtlarının kimliklerini kullanıcı metnine çevirir (`_pickup.py` GECERLI_* değerleri); bilinmeyen değer olduğu gibi. */
const COVERAGE: Record<string, string> = {
  insert: 'Ayrıntı (insert)', reaction: 'Tepki', cutaway: 'Ara plan', alternate_angle: 'Başka açı',
  wild_line: 'Ayrı replik', ambience: 'Ortam sesi',
};
const ONCELIK: Record<string, string> = { blocker: 'Engelleyici', onemli: 'Önemli', polish: 'İnce ayar' };
const DURUM: Record<string, string> = { acik: 'açık', planlandi: 'planlandı', uretildi: 'üretildi', eklendi: 'eklendi', kabul: 'kabul' };

export const coverageAdi = (k: string): string => COVERAGE[k] ?? k;
export const oncelikAdi = (k: string): string => ONCELIK[k] ?? k;
export const pickupDurumAdi = (k: string): string => DURUM[k] ?? k;
