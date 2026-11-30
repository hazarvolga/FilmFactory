import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { InfoTip } from './InfoTip';
import { Select } from './ui/Select';

interface Option { id: string; label: string; size_gb?: number; loaded?: boolean; installed?: boolean; fits?: boolean; note?: string; verified?: boolean }
interface Role { role: string; title: string; help: string; current: string | null; options: Option[] }
interface Scan { roles: Role[]; free_gb: number; server_online: boolean; cache_only: string[] }

const VIDEO_LABELS: Record<string, string> = {
  h3: 'MiniMax H3 (VideoTurko)',
  videoturko: 'MiniMax H3 (VideoTurko)',
  minimax_h3: 'MiniMax H3 (VideoTurko)',
  comfyui: 'ComfyUI',
  comfy: 'ComfyUI',
  ltx: 'LTX-2.x (MLX)',
  ltx2: 'LTX-2.x (MLX)',
  'ltx-2': 'LTX-2.x (MLX)',
  cli: 'CLI Şablonu',
  sablon: 'CLI Şablonu',
  cli_sablon: 'CLI Şablonu',
};

function cleanOptionLabel(role: string, opt: Option): string {
  if (role === 'video') {
    const key = opt.id.toLowerCase();
    if (VIDEO_LABELS[key]) return VIDEO_LABELS[key];
    if (key.includes('h3') || key.includes('minimax') || key.includes('videoturko')) return 'MiniMax H3 (VideoTurko)';
    if (key.includes('comfy')) return 'ComfyUI';
    if (key.includes('ltx')) return 'LTX-2.x (MLX)';
    if (key.includes('cli') || key.includes('sablon') || key.includes('template')) return 'CLI Şablonu';
  }
  return opt.label.length > 56 ? `${opt.label.slice(0, 53)}…` : opt.label;
}

/** Models on this computer, one card per role (text, image, edit, video, music, sfx, speech, transcription). */
export function ModelsCard({ notify, onSaved }: { notify: (msg: string) => void; onSaved?: () => void }) {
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
      onSaved?.();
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
              <Select className="input-field" value={value} aria-label={`${r.title} modeli`} disabled={!r.options.length}
                title={opt ? `${opt.label}${opt.note ? ` — ${opt.note}` : ''}` : ''}
                onChange={(v) => setPick({ ...pick, [r.role]: v })}>
                {!r.options.length && <option value="">Kurulu seçenek yok</option>}
                {value && !opt && <option value={value}>{value} (kurulu değil)</option>}
                {r.options.map((o) => (
                  <option key={o.id} value={o.id} title={o.label}>
                    {cleanOptionLabel(r.role, o)}{o.size_gb ? ` · ${o.size_gb} GB` : ''}{o.installed === false ? ' · kurulu değil' : ''}
                  </option>
                ))}
              </Select>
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
