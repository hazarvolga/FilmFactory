import { mediaUrl } from '../api';
import type { SfxItem } from '../types';
import { InfoTip } from './InfoTip';

const ROL: Record<string, string> = { effects: 'Efekt', ambience: 'Ortam' };

/** Sound effects and ambience planned from the screenplay notes, one card each, playable once produced. */
export function SfxList({ slug, items }: { slug: string; items: SfxItem[] }) {
  const made = items.filter((i) => i.rel_path).length;
  return (
    <section className="panel">
      <div className="panel-title">
        <span>Ses efekti ve ortam sesi ({made}/{items.length} üretildi)</span>
      </div>
      <p className="hint">
        Senaryo sahne notlarından önerilir. Efektler kurguya −6 dB, ortam sesi −18 dB ile yerleşir. Üretilmeyenler için pilot ya da "Ses Efekti ve Ortam" adımı çalıştırılır.
      </p>
      {items.length === 0 && <p className="hint">Henüz öneri yok: senaryoda sahne ses notlarını yazın, sonra "ses taslağı" ve "sfx-oner" çalışır.</p>}
      <div className="sfx-grid">
        {items.map((it) => (
          <article key={it.id} className={`sfx-card ${it.rel_path ? 'made' : 'planned'}`}>
            <div className="sfx-head">
              <strong>{it.not_tr || it.id}</strong>
              {it.prompt && <InfoTip text={it.prompt} />}
              <span className={`cast-chip ${it.rol === 'ambience' ? 'st-pending' : 'st-locked'}`}>{ROL[it.rol] || it.rol}</span>
            </div>
            <div className="hint mono">
              {it.sure ? `${it.sure} sn` : ''}{it.gain_db !== null ? ` · ${it.gain_db} dB` : ''}
              {it.olay && ` · görüntüde ${it.olay.shot} ${it.olay.bas}–${it.olay.bit} sn`}
              {it.yerlesim.length > 0 && ` · ${it.yerlesim.length} yerleşim (${it.yerlesim.slice(0, 3).map((y) => `${y.at}s`).join(', ')}${it.yerlesim.length > 3 ? '…' : ''})`}
            </div>
            {it.rel_path
              ? <audio controls preload="none" style={{ width: '100%', height: 32 }} src={mediaUrl(slug, it.rel_path)} />
              : <span className="cast-chip">Üretilmedi</span>}
          </article>
        ))}
      </div>
    </section>
  );
}
