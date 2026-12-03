import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';

interface GateItem { id: string; ad: string; durum: 'ok' | 'uyari' | 'blok'; detay: string }
interface Gate { durum: 'ok' | 'uyari' | 'blok'; maddeler: GateItem[]; blok_sayisi: number; uyari_sayisi: number; ok_sayisi: number }
export interface GatesReport {
  durum: 'ok' | 'uyari' | 'blok';
  hazir: boolean;
  script_gate: Gate; look_gate: Gate; production_gate: Gate; editorial_gate: Gate;
}

const GATES = [
  ['script_gate', 'Senaryo'], ['look_gate', 'Görünüm'], ['production_gate', 'Üretim'], ['editorial_gate', 'Kurgu ve teslim'],
] as const;
const CHIP: Record<string, string> = { ok: 'gate-done', uyari: 'gate-skip', blok: 'gate-next' };
const ETIKET: Record<string, string> = { ok: 'Hazır', uyari: 'Uyarı', blok: 'Engel' };

interface Props { slug: string; refreshTick?: number; notify: (msg: string) => void }

/** Dört üretim kapısı (salt okunur): engel ve uyarı maddeleri ayrıntılı, hazır olanlar yalnız sayı. */
export function GatesPanel({ slug, refreshTick = 0, notify }: Props) {
  const [report, setReport] = useState<GatesReport | null>(null);
  const [loading, setLoading] = useState(false);
  const load = useCallback(async () => {
    setLoading(true);
    try { setReport(await apiFetch<GatesReport>(`/api/projects/${encodeURIComponent(slug)}/kapilar`)); } catch (err: unknown) {
      setReport(null);
      notify(err instanceof Error ? err.message : 'Üretim kapıları okunamadı');
    } finally { setLoading(false); }
  }, [slug, notify]);
  useEffect(() => { void load(); }, [load, refreshTick]);

  if (!report) return loading ? <p className="hint">Üretim kapıları okunuyor...</p> : null;
  return (
    <section className="panel" aria-label="Üretim kapıları">
      <div className="panel-title">
        <span>Üretim Kapıları</span>
        <span className="actions-row" style={{ gap: 8 }}>
          <span className={`gate-chip ${CHIP[report.durum]}`}>{report.hazir ? (report.durum === 'ok' ? 'Tam hazır' : 'Hazır (uyarılı)') : 'Engel var'}</span>
          <button type="button" className="btn btn-ghost btn-sm" disabled={loading} onClick={load}>Yenile</button>
        </span>
      </div>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 10 }}>
        {GATES.map(([key, label]) => {
          const g = report[key];
          if (!g) return null;
          const open = g.maddeler.filter((m) => m.durum !== 'ok');
          return (
            <div key={key} className="link-card">
              <h4 style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                <span>{label}</span><span className={`gate-chip ${CHIP[g.durum]}`}>{ETIKET[g.durum]}</span>
              </h4>
              <span className="hint">{g.ok_sayisi} tamam{g.uyari_sayisi ? `, ${g.uyari_sayisi} uyarı` : ''}{g.blok_sayisi ? `, ${g.blok_sayisi} engel` : ''}</span>
              {open.map((m) => (
                <span key={m.id} className="hint" title={m.detay}><b>{m.ad}:</b> {m.detay}</span>
              ))}
            </div>
          );
        })}
      </div>
    </section>
  );
}
