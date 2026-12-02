import { createContext, useContext, useMemo, useState, type ReactNode } from 'react';

/**
 * Başlık satırındaki yan kolon özetleri yuvası: UcKolon'un iki daraltma düğmesi buraya (portal) çizilir, böylece
 * adım adı, önceki/sonraki adım özetleri, kilit ve durum tek satırda durur. Sağlayıcı yoksa düğmeler yerinde kalır.
 */
interface BaslikYuvasi {
  yuva: HTMLElement | null;
  setYuva: (el: HTMLElement | null) => void;
}

const BaslikYuvasiBaglami = createContext<BaslikYuvasi | null>(null);

export function BaslikYuvasiSaglayici({ children }: { children: ReactNode }) {
  const [yuva, setYuva] = useState<HTMLElement | null>(null);
  const deger = useMemo(() => ({ yuva, setYuva }), [yuva]);
  return <BaslikYuvasiBaglami.Provider value={deger}>{children}</BaslikYuvasiBaglami.Provider>;
}

export function useBaslikYuvasi(): BaslikYuvasi | null {
  return useContext(BaslikYuvasiBaglami);
}
