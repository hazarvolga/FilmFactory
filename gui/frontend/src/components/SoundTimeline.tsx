import type { SoundTimeline as Timeline } from '../types';

const SERITLER: { rol: string; ad: string }[] = [
  { rol: 'music', ad: 'Müzik' },
  { rol: 'effects', ad: 'Efekt' },
  { rol: 'ambience', ad: 'Ortam' },
];

/** Kurgu zaman çizelgesindeki ses şeridi: müzik, efekt ve ortam yerleşimleri, şerit başına bir satır. */
export function SoundTimeline({ timeline }: { timeline: Timeline }) {
  const layers = timeline.katmanlar;
  const total = Math.max(timeline.toplam_sn, 1);
  const pct = (n: number) => `${Math.min(100, Math.max(0, (n / total) * 100))}%`;
  return (
    <section className="panel">
      <div className="panel-title"><span>Ses zaman çizelgesi ({layers.length} yerleşim · {timeline.toplam_sn.toFixed(1)} sn)</span></div>
      <p className="hint">Kurgudaki ses şeridi (edit.json). Pilot, görüntüdeki olaylara bağlı efektleri ve ortamı buraya yerleştirir (çubuğun üstüne gelince olay açıklaması görünür); müzik başlangıçtan sona sürer. Dosyası bulunmayan yerleşim kırmızı çizgili görünür.</p>
      {layers.length === 0 && <p className="hint">Kurguda henüz ses yerleşimi yok: müziği seçin ve "Ses Efekti ve Ortam" adımını çalıştırın.</p>}
      {layers.length > 0 && SERITLER.map(({ rol, ad }) => {
        const rows = layers.filter((l) => l.rol === rol);
        if (rows.length === 0) return null;
        return (
          <div key={rol} className="tl-lane">
            <span className="tl-label">{ad} ({rows.length})</span>
            <div className="tl-track">
              {rows.map((l, i) => (
                <span
                  key={`${l.ad}-${l.at}-${i}`}
                  className={`tl-bar tl-${rol}${l.var ? '' : ' tl-missing'}`}
                  style={{ left: pct(l.at), width: l.sure ? pct(l.sure) : `calc(100% - ${pct(l.at)})` }}
                  title={`${l.not ? `${l.not} · ` : ''}${l.ad} · ${l.at}s${l.sure ? ` · ${l.sure} sn` : ''}${l.gain_db != null ? ` · ${l.gain_db} dB` : ''}${l.var ? '' : ' · dosya yok'}`}
                />
              ))}
            </div>
          </div>
        );
      })}
    </section>
  );
}
