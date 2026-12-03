import { useCallback, useRef, useState, type JSX, type ReactNode } from 'react';
import { BesteciView } from '../../components/BesteciView';
import { MasterTeslimView } from '../../components/MasterTeslimView';
import { SesMiksView } from '../../components/SesMiksView';
import { EskiUyum } from '../eskiUyum';

interface Props {
  slug: string;
  onDegisti?: () => void;
}

/** Eski görünümlerin efektleri `notify` kimliğine bağlı: kararlı bir bildirim işlevi ve ortak bildirim satırı verir. */
function EskiSarmal({ onDegisti, children }: { onDegisti?: () => void; children: (bildir: (m: string) => void) => ReactNode }): JSX.Element {
  const [bildirim, setBildirim] = useState<string | null>(null);
  const onDegistiRef = useRef(onDegisti);
  onDegistiRef.current = onDegisti;
  const bildir = useCallback((m: string) => {
    setBildirim(m);
    onDegistiRef.current?.();
  }, []);
  return (
    <>
      {bildirim && (
        <div className="uyari-kutu ok-kutu" role="status">
          {bildirim}
        </div>
      )}
      <EskiUyum>{children(bildir)}</EskiUyum>
    </>
  );
}

/** K10.1, K10.2: cue düzenleme, dalga formu, repaint, müzik istemi, MX_tam, VO bandı; miks planı, seslendirme işleme, ses zaman şeridi. */
export function SkorSesEskiGorunum({ slug, onDegisti }: Props): JSX.Element {
  return (
    <EskiSarmal onDegisti={onDegisti}>
      {(bildir) => (
        <>
          <BesteciView slug={slug} notify={bildir} asama="skor" />
          <SesMiksView slug={slug} notify={bildir} />
        </>
      )}
    </EskiSarmal>
  );
}

/** K11.1: akıcılaştırma, conform ve export, Colab kartı, kaba kurgu uyarısı, cam gibi master. */
export function MasterEskiGorunum({ slug, onDegisti }: Props): JSX.Element {
  return (
    <EskiSarmal onDegisti={onDegisti}>
      {(bildir) => <MasterTeslimView slug={slug} mode="master" notify={bildir} />}
    </EskiSarmal>
  );
}

/** K12.1: lisans raporu, Sosyal Merkez profilleri ve planlanan zaman. */
export function TeslimEskiGorunum({ slug, onDegisti }: Props): JSX.Element {
  return (
    <EskiSarmal onDegisti={onDegisti}>
      {(bildir) => <MasterTeslimView slug={slug} mode="lisans" notify={bildir} />}
    </EskiSarmal>
  );
}
