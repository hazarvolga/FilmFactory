import { useState } from 'react';
import { apiFetch } from '../api';
import { Select } from './ui/Select';

interface RecoveryPlan {
  deneme_no: number; hata_sinifi: string; degisen_alan: string | null; eski: unknown; yeni: unknown; diff_ozeti: string; limit_asildi?: boolean;
}
interface RecoveryResult { shot_id: string; max_deneme: number; plan: RecoveryPlan }

const HATA_SINIFLARI = [['genel', 'Genel'], ['yuz', 'Yüz / kimlik'], ['hareket', 'Hareket'], ['anatomi', 'Anatomi'], ['isik', 'Işık']] as const;
const show = (v: unknown) => (v === null || v === undefined ? '-' : typeof v === 'string' ? v : JSON.stringify(v));

interface Props { slug: string; shotIds: string[]; notify: (msg: string) => void }

/** Başarısız plan için tek parametreli (minimal-diff) yeniden deneme planı. Salt okunur: yalnızca öneri gösterir. */
export function RecoveryPanel({ slug, shotIds, notify }: Props) {
  const [shot, setShot] = useState('');
  const [hata, setHata] = useState('genel');
  const [deneme, setDeneme] = useState(1);
  const [result, setResult] = useState<RecoveryResult | null>(null);
  const [busy, setBusy] = useState(false);
  const selected = shot || shotIds[0] || '';

  const plan = async () => {
    setBusy(true);
    try {
      setResult(await apiFetch<RecoveryResult>(`/api/projects/${encodeURIComponent(slug)}/kurtarma/plan`, {
        method: 'POST', body: JSON.stringify({ shot_id: selected, hata_sinifi: hata, deneme_no: deneme }),
      }));
    } catch (err: unknown) {
      setResult(null);
      notify(err instanceof Error ? err.message : 'Kurtarma planı alınamadı');
    } finally { setBusy(false); }
  };

  if (shotIds.length === 0) return null;
  return (
    <section className="panel" aria-label="Kurtarma planı">
      <div className="panel-title"><span>Başarısız Plan İçin Kurtarma</span></div>
      <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }}>
        <Select className="input-field" aria-label="Kurtarılacak plan" style={{ width: 'auto' }} value={selected} onChange={(v) => setShot(v)}>
          {shotIds.map((s) => <option key={s} value={s}>{s}</option>)}
        </Select>
        <Select className="input-field" aria-label="Hata sınıfı" style={{ width: 'auto' }} value={hata} onChange={(v) => setHata(v)}>
          {HATA_SINIFLARI.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </Select>
        <Select className="input-field" aria-label="Deneme no" style={{ width: 'auto' }} value={String(deneme)} onChange={(v) => setDeneme(Number(v))}>
          {[1, 2, 3, 4].map((n) => <option key={n} value={n}>{n}. deneme</option>)}
        </Select>
        <button type="button" className="btn btn-sm" disabled={busy || !selected} onClick={plan}>Plan öner</button>
      </div>
      {result && (
        <div className="hint" role="status" style={{ marginTop: 8 }}>
          <b>{result.shot_id}</b>: {result.plan.diff_ozeti}
          {result.plan.degisen_alan && <span className="mono" style={{ display: 'block' }}>{result.plan.degisen_alan}: {show(result.plan.eski)} → {show(result.plan.yeni)}</span>}
          {result.plan.limit_asildi && <span className="warn-text" style={{ display: 'block' }}>En fazla {result.max_deneme} deneme: parametre kurcalamayı bırakıp kurtarma planına geçin.</span>}
        </div>
      )}
    </section>
  );
}
