import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../api';
import { Select } from '../ui/Select';

interface SubtitleFile {
  name: string;
  rel_path: string;
  mtime: number;
}

interface SubtitleState {
  hazir: boolean;
  kaynak_dil: string | null;
  diller: string[];
  satir_sayisi: number;
  dosyalar: SubtitleFile[];
}

interface SubtitleResult extends SubtitleState {
  output: string;
  uyarilar: string[];
}

interface Props {
  slug: string;
  notify: (msg: string) => void;
}

const FALLBACK_LANGS = ['tr', 'en'];

/** Word-synced .srt and karaoke .ass sidecars for the delivery folder (sinema.py dublaj srt --kelime). */
export function SubtitleTools({ slug, notify }: Props) {
  const [state, setState] = useState<SubtitleState | null>(null);
  const [lang, setLang] = useState('');
  const [wordSync, setWordSync] = useState(true);
  const [busy, setBusy] = useState(false);
  const [warnings, setWarnings] = useState<string[]>([]);

  const load = useCallback(async () => {
    try {
      const s = await apiFetch<SubtitleState>(`/api/projects/${slug}/subtitles`);
      setState(s);
      setLang((prev) => prev || s.kaynak_dil || FALLBACK_LANGS[0]);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Altyazı durumu okunamadı');
    }
  }, [slug, notify]);

  useEffect(() => {
    setLang('');
    setWarnings([]);
    load();
  }, [load]);

  const languages = state?.hazir ? state.diller : FALLBACK_LANGS;

  const handleCreate = async () => {
    setBusy(true);
    setWarnings([]);
    try {
      const res = await apiFetch<SubtitleResult>(`/api/projects/${slug}/subtitles`, {
        method: 'POST',
        body: JSON.stringify({ dil: lang, kelime: wordSync }),
      });
      setState(res);
      setWarnings(res.uyarilar);
      notify(res.uyarilar.length > 0 ? `Altyazı hazır, ${res.uyarilar.length} uyarı var.` : 'Altyazı hazır.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Altyazı üretilemedi');
    } finally {
      setBusy(false);
    }
  };

  const handleReveal = async (relPath: string) => {
    try {
      await apiFetch('/api/system/reveal', { method: 'POST', body: JSON.stringify({ slug, rel_path: relPath }) });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Finder açılamadı');
    }
  };

  return (
    <section className="panel" style={{ marginBottom: 16 }} aria-label="Altyazı">
      <div className="panel-title"><span>Altyazı</span></div>
      <div className="actions-row">
        <Select className="input-field mono" style={{ width: 110 }} value={lang} onChange={(v) => setLang(v)}
          aria-label="Altyazı dili" disabled={busy}>
          {languages.map((l) => <option key={l} value={l}>{l.toUpperCase()}</option>)}
        </Select>
        <label className="cleanup-check">
          <input type="checkbox" checked={wordSync} onChange={(e) => setWordSync(e.target.checked)} disabled={busy} />
          <span>Kelime senkronu (zamanı gerçek sesten al)</span>
        </label>
        <button className="btn btn-sm btn-primary" onClick={handleCreate} disabled={busy || !lang}>
          {busy ? 'Üretiliyor…' : 'Altyazı üret'}
        </button>
      </div>
      <p className="hint" style={{ marginTop: 8 }}>
        {state?.hazir
          ? `${state.satir_sayisi} diyalog satırı hazır. Metin senaryodan gelir; kelime senkronu yalnız zamanı sesten ölçer.`
          : 'İlk üretimde kurgudaki diyalog şeritlerinden altyazı hazırlığı kurulur; seçilen dil filmin konuşma dili sayılır.'}
        {wordSync && ' Kelime vurgulu .ass dosyası da yazılır (DaVinci Resolve ve YouTube için yan dosya).'}
      </p>
      {warnings.length > 0 && <div className="log-console" role="status">{warnings.join('\n')}</div>}
      {state && (state.dosyalar?.length ?? 0) > 0 && (
        <div className="queue-list" style={{ marginTop: 10 }}>
          {(state.dosyalar ?? []).map((f) => (
            <div key={f.rel_path} className="queue-row" style={{ gridTemplateColumns: '1fr 80px' }}>
              <span className="mono" style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>{f.rel_path}</span>
              <button className="btn btn-sm" onClick={() => handleReveal(f.rel_path)}>Finder</button>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
