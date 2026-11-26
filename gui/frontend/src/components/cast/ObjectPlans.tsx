import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';

interface Row { shot: string; purpose: string; linked: boolean }

/** Which plans show this object: their keyframes then use its reference. The object must be saved first. */
export function ObjectPlans({ slug, id, notify }: { slug: string; id: string; notify: (m: string) => void }) {
  const [rows, setRows] = useState<Row[]>([]);
  const [dirty, setDirty] = useState(false);
  const url = `/api/projects/${slug}/cast/objects/${id}/plans`;
  useEffect(() => {
    apiFetch<{ shots: Row[] }>(url).then((r) => { setRows(r.shots); setDirty(false); }).catch(() => setRows([]));
  }, [url]);
  const save = async () => {
    try {
      await apiFetch(url, { method: 'PUT', body: JSON.stringify({ shots: rows.filter((r) => r.linked).map((r) => r.shot) }) });
      setDirty(false);
      notify('Nesnenin geçtiği planlar kaydedildi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? `${err.message} (önce "Sürekliliği kaydet" deyin)` : 'Planlar kaydedilemedi');
    }
  };
  if (!rows.length) return null;
  return (
    <div className="drawer-row">
      <label>Bu nesne hangi planlarda görünüyor?</label>
      <div className="plan-chips">
        {rows.map((r) => (
          <label key={r.shot} className={`plan-chip ${r.linked ? 'on' : ''}`} title={r.purpose}>
            <input type="checkbox" checked={r.linked} onChange={(e) => { setRows(rows.map((x) => (x.shot === r.shot ? { ...x, linked: e.target.checked } : x))); setDirty(true); }} />
            {r.shot}
          </label>
        ))}
      </div>
      <button className="btn btn-sm" disabled={!dirty} onClick={save}>Planları kaydet</button>
    </div>
  );
}
