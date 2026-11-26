import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { InfoTip } from './InfoTip';

interface Option { id: string; label: string; size_gb?: number; loaded?: boolean; installed?: boolean; fits?: boolean; note?: string; verified?: boolean }
interface Role { role: string; title: string; help: string; current: string | null; options: Option[] }
interface Scan { roles: Role[]; free_gb: number; server_online: boolean; cache_only: string[] }

/** Models on this computer, one card per role (text, image, edit, video, music, sfx, speech, transcription). */
export function ModelsCard({ notify }: { notify: (msg: string) => void }) {
  const [scan, setScan] = useState<Scan | null>(null);
  const [pick, setPick] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true);
    try {
      setScan(await apiFetch<Scan>('/api/models'));
      setPick({});
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Modeller taranamadı');
    } finally {
      setBusy(false);
    }
  }, [notify]);
  useEffect(() => { load(); }, [load]);

  const save = async () => {
    setBusy(true);
    try {
      setScan(await apiFetch<Scan>('/api/settings/models', { method: 'PUT', body: JSON.stringify({ secimler: pick }) }));
      setPick({});
      notify('Model seçimleri kaydedildi (config.json.bak yedeği alındı).');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Seçimler kaydedilemedi');
    } finally {
      setBusy(false);
    }
  };

  const changed = Object.keys(pick).length > 0;
  return (
    <section className="panel">
      <div className="panel-title">
        <span>4. Modeller</span>
        <span className="actions-row">
          {changed && <button className="btn btn-primary btn-sm" disabled={busy} onClick={save}>Seçimleri kaydet</button>}
          <button className="btn btn-sm" disabled={busy} onClick={load}>{busy ? 'Taranıyor...' : 'Tara'}</button>
        </span>
      </div>
      <p className="hint">
        Bu bilgisayarda kurulu modeller, rol bazında. Seçim bu makineye aittir, tüm filmlerde geçerli olur. Boş bırakırsanız ilk hazır model kullanılır.
        {scan && <> Boş bellek: <b className="mono">{scan.free_gb || '?'} GB</b>.</>}
      </p>
      {scan && !scan.server_online && (
        <div className="banner-warn"><span>MLX-Serve kapalı: model listesi alınamadı. Uygulamayı açıp "Tara" deyin.</span></div>
      )}
      <div className="rule-grid">
        {scan?.roles.map((r) => {
          const value = pick[r.role] ?? r.current ?? '';
          const opt = r.options.find((o) => o.id === value);
          return (
            <article key={r.role} className="rule-card model-card">
              <h3>{r.title}{opt?.note && <InfoTip text={opt.note} label="Not" />}</h3>
              <p className="hint">{r.help}</p>
              <select className="input-field" value={value} aria-label={`${r.title} modeli`} disabled={!r.options.length}
                onChange={(e) => setPick({ ...pick, [r.role]: e.target.value })}>
                {!r.options.length && <option value="">Kurulu seçenek yok</option>}
                {value && !opt && <option value={value}>{value} (kurulu değil)</option>}
                {r.options.map((o) => (
                  <option key={o.id} value={o.id}>{o.label}{o.size_gb ? ` · ${o.size_gb} GB` : ''}{o.installed === false ? ' · kurulu değil' : ''}</option>
                ))}
              </select>
              <div className="tag-row">
                {opt?.loaded && <span className="cast-chip st-locked">Yüklü</span>}
                {opt && opt.fits === false && <span className="tag">Belleğe sığmayabilir</span>}
                {opt?.verified === false && <span className="cast-chip">Denenmedi</span>}
                {pick[r.role] && <span className="cast-chip st-pending">Kaydedilmedi</span>}
              </div>
            </article>
          );
        })}
      </div>
      {scan && scan.cache_only.length > 0 && (
        <p className="hint">İndirilmiş ama MLX-Serve'de yüklü olmayanlar: {scan.cache_only.slice(0, 8).join(', ')}{scan.cache_only.length > 8 ? '…' : ''}</p>
      )}
    </section>
  );
}
