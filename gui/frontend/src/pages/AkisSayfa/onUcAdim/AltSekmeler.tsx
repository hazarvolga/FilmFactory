import { Fragment, useRef, type KeyboardEvent, type ReactNode } from 'react';

export interface AltSekmeItem {
  id: string;
  ad: string;
  /** True ise bu sekmeden önce ince bir dikey grup ayırıcısı çizilir. */
  ayirici?: boolean;
  /** Canlı toplu öneri durumu: çalışırken nefes alan altın, bitince yumuşak yeşil arka plan. */
  yukleme?: 'calisiyor' | 'tamam' | 'hata';
}

interface Props {
  altlar: ReadonlyArray<AltSekmeItem>;
  seciliAlt: string;
  onSec: (altId: string) => void;
  /** Sekmelerin denetlediği panel (orta kolonun aracı). */
  panelId?: string;
  /** Sekme satırının en sağında gösterilen ek eylem (örn. Kilidi geri kapat). */
  sag?: ReactNode;
}

/** Çok altlı adımın orta kolon sekmeleri (`role="tablist"`); ←/→ Home/End sekme değiştirir. Yalnız seçim yapar. */
export function AltSekmeler({ altlar, seciliAlt, onSec, panelId, sag }: Props) {
  const kok = useRef<HTMLDivElement>(null);
  const tus = (e: KeyboardEvent<HTMLDivElement>) => {
    const i = altlar.findIndex((a) => a.id === seciliAlt);
    const j = { ArrowRight: Math.min(i + 1, altlar.length - 1), ArrowLeft: Math.max(i - 1, 0), Home: 0, End: altlar.length - 1 }[e.key];
    if (j === undefined || i < 0) return;
    e.preventDefault();
    onSec(altlar[j].id);
    requestAnimationFrame(() => kok.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[j]?.focus());
  };
  return (
    <div className="akis-altsekmeler-satir">
      <div className="akis-altsekmeler" role="tablist" aria-label="Bu adımın bölümleri" ref={kok} onKeyDown={tus}>
        {altlar.map((a) => {
          const secili = a.id === seciliAlt;
          const sinif = `akis-altsekme${a.yukleme ? ` durum-${a.yukleme}` : ''}`;
          return (
            <Fragment key={a.id}>
              {a.ayirici && <span className="akis-altsekme-ayirici" aria-hidden="true" />}
              <button type="button" role="tab" className={sinif} aria-selected={secili} aria-controls={panelId}
                aria-busy={a.yukleme === 'calisiyor' || undefined}
                tabIndex={secili ? 0 : -1} onClick={() => onSec(a.id)}>{a.ad}</button>
            </Fragment>
          );
        })}
      </div>
      {sag && <div className="akis-altsekmeler-sag">{sag}</div>}
    </div>
  );
}
