import { createContext, useContext, type CSSProperties, type ReactNode } from 'react';

/** Ekran başlığının seviyesi: tek başına sayfada 1, akış sayfasına gömülüyken 2 (sayfanın h1'i üst çubukta). */
export const BaslikSeviyesi = createContext<1 | 2>(1);

interface Props { className?: string; style?: CSSProperties; children: ReactNode }

/** Üretim ekranlarının başlığı: gömülüyken h2 olur, sayfada tek h1 kalır. */
export function ViewTitle({ className = 'view-title', style, children }: Props) {
  const seviye = useContext(BaslikSeviyesi);
  return seviye === 1
    ? <h1 className={className} style={style}>{children}</h1>
    : <h2 className={className} style={style}>{children}</h2>;
}
