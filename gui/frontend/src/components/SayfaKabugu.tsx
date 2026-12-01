import type { CSSProperties, ReactNode } from 'react';

interface SayfaKabuguProps {
  baslik: ReactNode;
  aciklama?: ReactNode;
  eylemler?: ReactNode;
  /** Eylem satırının mevcut satır içi stili (DOM aynı kalsın diye). */
  eylemStili?: CSSProperties;
  children: ReactNode;
}

/** Pano, Projeler, Kurulum ortak iskeleti. Eski temadaki .page/.view-header
    yapısını aynen üretir; yeni yerleşim yalnız tema.css'te (.tema-yeni). */
export function SayfaKabugu({ baslik, aciklama, eylemler, eylemStili, children }: SayfaKabuguProps) {
  return (
    <div className="page">
      <header className="view-header">
        <div>
          <h1 className="view-title">{baslik}</h1>
          {aciklama !== undefined && <p className="view-subtitle">{aciklama}</p>}
        </div>
        {eylemler !== undefined && <div className="actions-row" style={eylemStili}>{eylemler}</div>}
      </header>
      {children}
    </div>
  );
}
