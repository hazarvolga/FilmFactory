import { useCallback, useRef, useState, type JSX } from 'react';
import { DailiesView } from '../../components/DailiesView';
import { EskiUyum } from '../eskiUyum';

interface Props {
  slug: string;
  aspect?: string;
  onDegisti?: () => void;
}

/**
 * Eski Studio Dailies görünümü olduğu gibi (K8.1): harici take yükle, uzun klibi sahnelere böl (partiler), take sil,
 * izledim, oy, RED gerekçesi, kurtarma planı, ölçüm sütunları, Finder, oynat. Eski görünüm kendi verisini okur.
 */
export function DailiesEskiGorunum({ slug, aspect, onDegisti }: Props): JSX.Element {
  const [bildirim, setBildirim] = useState<string | null>(null);
  const onDegistiRef = useRef(onDegisti);
  onDegistiRef.current = onDegisti;
  // Eski görünümün yükleme efekti `notify` kimliğine bağlı: kararlı kalmalı.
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
        <DailiesView slug={slug} aspect={aspect} notify={bildir} />
      </EskiUyum>
    </>
  );
}
