import { useCallback, useRef, useState, type JSX } from 'react';
import { KurguView } from '../../components/KurguView';
import { EskiUyum } from '../eskiUyum';

interface Props {
  slug: string;
  onDegisti?: () => void;
}

/**
 * Eski Studio Kurgu görünümü olduğu gibi (K9.1, K9.2): zaman çizelgesi (V2, A1-A4, kırpma tutamakları, geri/ileri al,
 * yakınlaştırma, kısayollar), brief kurgu önerisi, geçiş stratejisi, renk kilidi, motion graphic bindirme, klip sesi.
 */
export function KurguEskiGorunum({ slug, onDegisti }: Props): JSX.Element {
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
      <EskiUyum>
        <KurguView slug={slug} notify={bildir} />
      </EskiUyum>
    </>
  );
}
