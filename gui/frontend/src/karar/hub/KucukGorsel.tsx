import { useEffect, useState } from 'react';

export function KucukGorsel({
  url,
  tur = 'resim',
  alt,
}: {
  url?: string | null;
  tur?: 'resim' | 'video';
  alt: string;
}) {
  const [bozuk, setBozuk] = useState(false);
  useEffect(() => setBozuk(false), [url]);

  if (!url || bozuk) {
    return <span className="hub-kucukgorsel hub-kucukgorsel--bos" aria-hidden="true" />;
  }
  return (
    <span className="hub-kucukgorsel">
      {tur === 'video' ? (
        <video src={`${url}#t=0.1`} preload="metadata" muted aria-label={alt} onError={() => setBozuk(true)} />
      ) : (
        <img src={url} alt={alt} loading="lazy" onError={() => setBozuk(true)} />
      )}
    </span>
  );
}
