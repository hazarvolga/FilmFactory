import { useEffect, useState, type JSX } from 'react';
import { isleriOku, kuyrukOku, type IsOzeti, type KuyrukVerisi } from '../api';

export function IsKuyruguSekmesi(): JSX.Element {
  const [kuyruk, setKuyruk] = useState<KuyrukVerisi | null>(null);
  const [isler, setIsler] = useState<IsOzeti[] | null>(null);
  const [yuklendi, setYuklendi] = useState(false);

  useEffect(() => {
    let iptal = false;
    void Promise.allSettled([kuyrukOku(), isleriOku()]).then(([k, i]) => {
      if (iptal) return;
      setKuyruk(k.status === 'fulfilled' ? k.value : null);
      setIsler(i.status === 'fulfilled' ? i.value : null);
      setYuklendi(true);
    });
    return () => {
      iptal = true;
    };
  }, []);

  if (!yuklendi) return <p className="hub-ozet-bos">Yükleniyor…</p>;
  if (kuyruk === null && isler === null) {
    return <p className="hub-ozet-bos">Kuyruk bilgisi alınamadı.</p>;
  }
  const calisan = (isler ?? []).filter((i) => i.status === 'running');
  return (
    <div className="hub-ozet-kuyruk-sekmesi">
      <section aria-label="Çalışan işler">
        <h3>Çalışan işler</h3>
        {calisan.length === 0 ? (
          <p className="hub-ozet-bos">Çalışan iş yok.</p>
        ) : (
          <ul className="hub-ozet-isler">
            {calisan.map((i) => (
              <li key={i.job_id}>{i.command_label}</li>
            ))}
          </ul>
        )}
      </section>
      <section aria-label="Çekim kuyruğu">
        <h3>Çekim kuyruğu</h3>
        {(kuyruk?.items ?? []).length === 0 ? (
          <p className="hub-ozet-bos">Kuyruk boş.</p>
        ) : (
          <ul className="hub-ozet-kuyruk">
            {(kuyruk?.items ?? []).map((k, i) => (
              <li key={k.id ?? i}>{[k.shot ?? k.id, k.durum].filter(Boolean).join(' · ')}</li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
