import { useEffect, useRef } from 'react';

/**
 * İş bitişi (true → false) ve refreshTick değişimi: best-effort ek okuma. Bu tetikler, işin on_finish
 * adımı bitmeden de ateşlenebilir; sayfa dosyalardan canlı hesaplandığı için zararsızdır. Kalanı
 * odak/görünürlük okumaları ve 5 sn'lik canlı yenileme kapsar. Okuma arka plan verisidir (kirli formda
 * bekletilir); karar/otomatik ilerleme yapmaz, refreshTick'i artırmaz.
 */
export function useCanliYenileme(isCalisiyor: boolean, refreshTick: number, yenile: () => Promise<unknown>): void {
  const sonCalisiyor = useRef(isCalisiyor);
  useEffect(() => {
    if (sonCalisiyor.current && !isCalisiyor) void yenile();
    sonCalisiyor.current = isCalisiyor;
  }, [isCalisiyor, yenile]);
  const sonTick = useRef(refreshTick);
  useEffect(() => {
    if (sonTick.current === refreshTick) return;
    sonTick.current = refreshTick;
    void yenile();
  }, [refreshTick, yenile]);
}
