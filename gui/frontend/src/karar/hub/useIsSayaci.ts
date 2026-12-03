import { useEffect, useState } from 'react';
import { isleriOku, kuyrukOku } from '../api';
import { isSirasi } from './isSayaci';

/** Üst şeritteki "N iş sırada" sayısı. İki uç da düşerse null (sayaç gizlenir). */
export function useIsSayaci(aralikMs = 10_000): number | null {
  const [sayi, setSayi] = useState<number | null>(null);

  useEffect(() => {
    let iptal = false;

    const oku = async () => {
      const [k, i] = await Promise.allSettled([kuyrukOku(), isleriOku()]);
      if (iptal) return;
      setSayi(
        isSirasi(
          k.status === 'fulfilled' ? k.value : null,
          i.status === 'fulfilled' ? i.value : null,
        ),
      );
    };

    void oku();
    const zamanlayici = setInterval(() => void oku(), aralikMs);
    return () => {
      iptal = true;
      clearInterval(zamanlayici);
    };
  }, [aralikMs]);

  return sayi;
}
