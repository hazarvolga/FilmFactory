import { createContext, useContext, type MutableRefObject } from 'react';

/**
 * "Devam →" geçmeden önce sorulur: görünen gömülü formun bekleyen kaydı (kaydedilmemiş değişiklik varsa; başarıda true),
 * yoksa null. Kayıt yokken geçiş beklemeden olur; kayıt başarısızsa geçilmez.
 */
export type DevamOncesi = () => (() => Promise<boolean>) | null;

/** Çalışma alanının tek kaydı: AdimIcerigi görünen örneğin kaydedicisini buraya bağlar, alt eylem çağırır. */
export const DevamKaydiBaglami = createContext<MutableRefObject<DevamOncesi | null> | null>(null);

export function useDevamKaydi(): MutableRefObject<DevamOncesi | null> | null {
  return useContext(DevamKaydiBaglami);
}
