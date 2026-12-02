import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import type { Scene, Story } from '../../lib/story';
import { sekanslaraAyir } from './sekanslar';

interface Props { slug: string; refreshTick: number }

const hataMetni = (e: unknown) => (e instanceof Error ? e.message : 'Sahneler okunamadı.');

/** Senaryo adımının "Sekanslar" sekmesi: sahneleri perdeye göre gruplar. Yalnız okur; onay ya da yazma yoktur. */
export function SekanslarGorunumu({ slug, refreshTick }: Props) {
  const [sahneler, setSahneler] = useState<Scene[] | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  useEffect(() => {
    let iptal = false;
    setHata(null);
    apiFetch<Story>(`/api/projects/${slug}/story`)
      .then((s) => { if (!iptal) setSahneler(s.sahneler ?? []); })
      .catch((e: unknown) => { if (!iptal) setHata(hataMetni(e)); });
    return () => { iptal = true; };
  }, [slug, refreshTick]);

  if (hata) return <p className="akis-hata" role="alert">Sekanslar okunamadı: {hata}</p>;
  if (sahneler === null) return <p role="status">Yükleniyor…</p>;
  if (sahneler.length === 0) return <p className="akis-not">Henüz sahne yok. Sekanslar, Sinopsis ve Sahneler yazıldıktan sonra burada görünür.</p>;
  const sekanslar = sekanslaraAyir(sahneler);
  return (
    <div className="akis-sekanslar" data-testid="akis-sekanslar">
      {sekanslar.length < 2 && <p className="akis-not">Bu filmin sahneleri tek perdede; ayrı sekans ayrımı yok.</p>}
      {sekanslar.map((k) => (
        <section key={k.anahtar || 'yok'} className="akis-sekans" aria-label={`Sekans ${k.no}`}>
          <h3 className="akis-sekans-baslik">
            Sekans {k.no}
            <span className="akis-sekans-ozet">{k.anahtar ? ` · perde ${k.anahtar}` : ' · perde belirtilmemiş'} · {k.sahneler.length} sahne{k.toplamSn > 0 ? ` · ${Math.round(k.toplamSn * 10) / 10} sn` : ''}</span>
          </h3>
          <ol className="akis-sekans-liste">
            {k.sahneler.map((s) => (
              <li key={s.id}>
                <span className="akis-sekans-no">{s.no}</span>
                <span className="akis-sekans-ad">{s.baslik}</span>
                <span className="akis-sekans-yer">{[s.mekan, s.saat].filter(Boolean).join(' · ')}</span>
                {typeof s.sure_sn === 'number' && <span className="akis-sekans-sure">{s.sure_sn} sn</span>}
              </li>
            ))}
          </ol>
        </section>
      ))}
    </div>
  );
}
