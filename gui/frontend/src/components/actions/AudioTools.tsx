import { useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import type { AudioData } from '../../types';
import { Select } from '../ui/Select';

interface Props {
  slug: string;
  audio: AudioData;
  notify: (msg: string) => void;
  onAudio: (audio: AudioData) => void;
}

const ORTAMLAR = ['kuru', 'oda', 'salon', 'sokak', 'telefon', 'radyo']; // ses.py ORTAM

/** Voice treatment (`ses tedavi`) and the mix plan (mix.json) editor, both missing from the old screen. */
export function AudioTools({ slug, audio, notify, onAudio }: Props) {
  const [files, setFiles] = useState<string[]>([]);
  const [ortam, setOrtam] = useState('kuru');
  const [lufs, setLufs] = useState('-20');
  const [busy, setBusy] = useState(false);
  const [plan, setPlan] = useState('');
  const [planError, setPlanError] = useState('');

  useEffect(() => {
    setPlan(JSON.stringify(audio.mix_plan || {}, null, 2));
  }, [audio.mix_plan]);

  const treat = async () => {
    setBusy(true);
    try {
      const res = await apiFetch<{ audio: AudioData }>(`/api/projects/${slug}/audio/treat`, {
        method: 'POST', body: JSON.stringify({ files, ortam, lufs: Number(lufs) }),
      });
      onAudio(res.audio);
      setFiles([]);
      notify(`${files.length} ses dosyasi islendi (06_ses/vo-t).`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Ses isleme basarisiz');
    } finally {
      setBusy(false);
    }
  };

  const savePlan = async () => {
    let parsed: unknown;
    try {
      parsed = JSON.parse(plan);
    } catch {
      setPlanError('Gecerli JSON degil.');
      return;
    }
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      setPlanError('Miks plani bir JSON nesnesi olmali.');
      return;
    }
    setPlanError('');
    try {
      const res = await apiFetch<{ audio: AudioData }>(`/api/projects/${slug}/audio/mix-plan`, {
        method: 'PUT', body: JSON.stringify({ mix_plan: parsed }),
      });
      onAudio(res.audio);
      notify('Miks plani kaydedildi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Miks plani kaydedilemedi');
    }
  };

  const toggle = (rel: string) => setFiles((f) => (f.includes(rel) ? f.filter((x) => x !== rel) : [...f, rel]));
  const lufsOk = Number.isFinite(Number(lufs)) && Number(lufs) <= -6 && Number(lufs) >= -40;

  return (
    <div className="cards-3" style={{ marginBottom: 16 }}>
      <section className="panel" aria-label="Seslendirme isleme">
        <div className="panel-title"><span>Seslendirmeyi isle</span></div>
        {audio.vo_files.length === 0 ? (
          <p className="hint">06_ses altinda seslendirme dosyasi yok.</p>
        ) : (
          <ul className="plain-list">
            {audio.vo_files.map((f) => (
              <li key={f.rel_path}>
                <label><input type="checkbox" checked={files.includes(f.rel_path)} onChange={() => toggle(f.rel_path)} /> {f.name}</label>
              </li>
            ))}
          </ul>
        )}
        <div className="actions-row" style={{ marginTop: 8 }}>
          <Select className="input-field" value={ortam} onChange={(v) => setOrtam(v)} aria-label="Ortam">
            {ORTAMLAR.map((o) => <option key={o} value={o}>{o}</option>)}
          </Select>
          <input className="input-field" style={{ width: 80 }} value={lufs} onChange={(e) => setLufs(e.target.value)}
            aria-label="Hedef LUFS" inputMode="decimal" />
          <button className="btn btn-sm" disabled={!files.length || busy || !lufsOk} onClick={treat}>
            {busy ? 'Isleniyor...' : 'Isle'}
          </button>
        </div>
      </section>
      <section className="panel" aria-label="Miks plani" style={{ gridColumn: 'span 2' }}>
        <div className="panel-title"><span>Miks plani (mix.json)</span></div>
        <textarea className="input-field mono" rows={8} value={plan} onChange={(e) => setPlan(e.target.value)}
          aria-label="Miks plani JSON" spellCheck={false} />
        {planError && <p className="hint warn-text">{planError}</p>}
        <div className="actions-row" style={{ marginTop: 8 }}>
          <button className="btn btn-sm" onClick={savePlan}>Plani kaydet</button>
        </div>
      </section>
    </div>
  );
}
