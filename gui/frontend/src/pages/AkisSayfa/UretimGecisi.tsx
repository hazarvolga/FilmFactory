import { useEffect, useId, useRef, useState } from 'react';

export interface UretimEkrani { id: string; ad: string }

interface Props {
  slug: string;
  ekranlar: UretimEkrani[];
}

/** Üst çubukta açılır menü: yalnız üretim ekranlarına bağlantı verir; hiçbir kapıyı atlatmaz, istek göndermez. */
export function UretimGecisi({ slug, ekranlar }: Props) {
  const [acik, setAcik] = useState(false);
  const kap = useRef<HTMLDivElement>(null);
  const dugme = useRef<HTMLButtonElement>(null);
  const listeId = useId();

  useEffect(() => {
    if (!acik) return;
    const disTik = (e: MouseEvent) => {
      if (kap.current && !kap.current.contains(e.target as Node)) setAcik(false);
    };
    document.addEventListener('mousedown', disTik);
    return () => document.removeEventListener('mousedown', disTik);
  }, [acik]);

  if (ekranlar.length === 0) return null;
  const kapat = () => { setAcik(false); dugme.current?.focus(); };

  return (
    <div className="akis-uretim" ref={kap} onKeyDown={(e) => { if (e.key === 'Escape' && acik) { e.stopPropagation(); kapat(); } }}>
      <button type="button" ref={dugme} className="akis-dugme akis-dugme-kucuk" aria-expanded={acik} aria-controls={listeId}
        onClick={() => setAcik((a) => !a)}>Üretim ekranları</button>
      <ul id={listeId} className="akis-uretim-liste" hidden={!acik}>
        {ekranlar.map((e) => (
          <li key={e.id}>
            <a href={`#/film/${encodeURIComponent(slug)}/${e.id}`} onClick={() => setAcik(false)}>{e.ad}</a>
          </li>
        ))}
      </ul>
    </div>
  );
}
