/** Spec §12 / durum modeli: beş durum. Fail-closed: gerçek sinyal yoksa onaylı/kilitli/eskimiş üretilmez. */
export type Durum5 = 'bos' | 'oneri' | 'onayli' | 'kilitli' | 'eskimis';

export interface AdimDurumu {
  durum: Durum5;
  /** Görünen yazı: "boş", "atlandı", "öneri", "pilot önerisi", "onaylı", "tamam", "kilitli", "eskimiş", "bilinmiyor". */
  etiket: string;
  neden: string | null;
  /** Adımın kendi eskimişliği izlenmiyor (Animatik, Çekim, Dailies, Kurgu, Master; R6). */
  izlenmiyor: boolean;
}

export const durumYap = (durum: Durum5, etiket: string, neden: string | null = null, izlenmiyor = false): AdimDurumu =>
  ({ durum, etiket, neden, izlenmiyor });
