import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';

interface Pickup {
  pickup_id: string; kaynak_shot: string; coverage_turu: string; gerekce: string; oncelik: string; hedef_sure_s: number; durum: string;
}
interface PickupList {
  pickups: Pickup[]; gecerli_durumlar: string[]; gecerli_coverage_turleri: string[]; gecerli_oncelikler: string[];
}

interface Props { slug: string; shotIds?: string[]; refreshTick?: number; notify: (msg: string) => void }

/** Pickup kuyruğu (05_kurgu/pickup_kuyrugu.json): ek çekim ihtiyaçlarını listele, ekle, durumunu güncelle. */
export function PickupPanel({ slug, shotIds = [], refreshTick = 0, notify }: Props) {
  const base = `/api/projects/${encodeURIComponent(slug)}/pickup`;
  const [data, setData] = useState<PickupList | null>(null);
  const [shot, setShot] = useState('');
  const [tur, setTur] = useState('');
  const [oncelik, setOncelik] = useState('onemli');
  const [sure, setSure] = useState('3');
  const [gerekce, setGerekce] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try { setData(await apiFetch<PickupList>(base)); } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Pickup kuyruğu okunamadı');
    }
  }, [base, notify]);
  useEffect(() => { void load(); }, [load, refreshTick]);

  const add = async () => {
    setBusy(true);
    try {
      await apiFetch(base, { method: 'POST', body: JSON.stringify({
        kaynak_shot: shot.trim(), coverage_turu: tur || data?.gecerli_coverage_turleri[0] || '', gerekce: gerekce.trim(),
        oncelik, hedef_sure_s: Number(sure) || 3,
      }) });
      setGerekce('');
      notify('Pickup kuyruğa eklendi.');
      await load();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Pickup eklenemedi');
    } finally { setBusy(false); }
  };
  const setDurum = async (id: string, durum: string) => {
    try {
      await apiFetch(`${base}/${encodeURIComponent(id)}`, { method: 'PUT', body: JSON.stringify({ durum }) });
      await load();
    } catch (err: unknown) { notify(err instanceof Error ? err.message : 'Durum güncellenemedi'); }
  };

  if (!data) return null;
  return (
    <section className="panel" aria-label="Pickup kuyruğu">
      <div className="panel-title"><span>Pickup Kuyruğu ({data.pickups.length})</span></div>
      <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }}>
        <input className="input-field" aria-label="Kaynak plan" list="pickup-shots" placeholder="kaynak plan" style={{ width: 120 }} value={shot} onChange={(e) => setShot(e.target.value)} />
        <datalist id="pickup-shots">{shotIds.map((s) => <option key={s} value={s} />)}</datalist>
        <select className="input-field" aria-label="Kapsama türü" style={{ width: 'auto' }} value={tur || data.gecerli_coverage_turleri[0]} onChange={(e) => setTur(e.target.value)}>
          {data.gecerli_coverage_turleri.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <select className="input-field" aria-label="Öncelik" style={{ width: 'auto' }} value={oncelik} onChange={(e) => setOncelik(e.target.value)}>
          {data.gecerli_oncelikler.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <input className="input-field" aria-label="Hedef süre (sn)" type="number" min="0.5" step="0.5" style={{ width: 70 }} value={sure} onChange={(e) => setSure(e.target.value)} />
        <input className="input-field" aria-label="Gerekçe" placeholder="neden gerekli?" style={{ flex: 1, minWidth: 160 }} value={gerekce} onChange={(e) => setGerekce(e.target.value)} />
        <button type="button" className="btn btn-sm btn-primary" disabled={busy || !shot.trim() || !gerekce.trim()} onClick={add}>Ekle</button>
      </div>
      {data.pickups.length === 0 ? <p className="hint">Kuyrukta pickup yok.</p> : (
        <ul style={{ listStyle: 'none', margin: '10px 0 0', padding: 0, display: 'flex', flexDirection: 'column', gap: 4 }}>
          {data.pickups.map((p) => (
            <li key={p.pickup_id} className="link-row">
              <span className="mono">{p.pickup_id}</span>
              <span className="hint">{p.kaynak_shot} · {p.coverage_turu} · {p.oncelik} · {p.hedef_sure_s}s · {p.gerekce}</span>
              <select className="input-field" aria-label={`${p.pickup_id} durumu`} style={{ width: 'auto', padding: '3px 6px', fontSize: 11.5 }}
                value={p.durum} onChange={(e) => { void setDurum(p.pickup_id, e.target.value); }}>
                {data.gecerli_durumlar.map((d) => <option key={d} value={d}>{d}</option>)}
              </select>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
