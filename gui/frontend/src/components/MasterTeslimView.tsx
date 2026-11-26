import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl, subscribeJobLogs } from '../api';
import type { MasterData } from '../types';
import { MasterTools } from './actions/MasterTools';

interface Props {
  slug: string;
  mode: 'master' | 'lisans';
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
}

export function MasterTeslimView({ slug, mode, notify, onJobStarted }: Props) {
  const [data, setData] = useState<MasterData | null>(null);
  const [engine, setEngine] = useState('optical');
  const [codec, setCodec] = useState('hevc10');
  const [sourceRel, setSourceRel] = useState('');
  const [qcOutput, setQcOutput] = useState('');
  const [preview, setPreview] = useState('');

  const load = useCallback(async () => {
    try {
      const m = await apiFetch<MasterData>(`/api/projects/${slug}/master`);
      setData(m);
      setSourceRel((prev) => prev || m.masters[0]?.rel_path || '');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Master verisi yuklenemedi');
    }
  }, [slug, notify]);

  useEffect(() => {
    setSourceRel('');
    load();
  }, [load]);

  const handleReveal = async (relPath: string) => {
    await apiFetch('/api/system/reveal', {
      method: 'POST',
      body: JSON.stringify({ slug, rel_path: relPath }),
    });
  };

  const handleUpscale = async () => {
    if (!sourceRel || !data) return;
    try {
      const outRel = `08_teslim/masters/${slug}_4k_optical_LOOK0.mp4`;
      const isGpu = engine !== 'optical';
      let confirm_token: string | undefined;
      if (isGpu) {
        const dry = await apiFetch<{ confirm_token: string }>(`/api/projects/${slug}/master/upscale`, {
          method: 'POST',
          body: JSON.stringify({
            in_rel_path: sourceRel,
            out_rel_path: outRel,
            size: data.default_size,
            engine,
            codec,
            dry_run: true,
          }),
        });
        confirm_token = dry.confirm_token;
      }
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/master/upscale`, {
        method: 'POST',
        body: JSON.stringify({
          in_rel_path: sourceRel,
          out_rel_path: outRel,
          size: data.default_size,
          engine,
          codec,
          dry_run: false,
          confirm_token,
        }),
      });
      onJobStarted?.(res.job_id);
      notify(`4K Temiz Master (${data.default_size}, LOOK=0) baslatildi...`);
      subscribeJobLogs(res.job_id, (ev) => {
        if (ev.type === 'done') load();
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Upscale basarisiz');
    }
  };

  const handleQC = async () => {
    if (!sourceRel) return;
    try {
      const res = await apiFetch<{ output: string }>(`/api/projects/${slug}/master/qc`, {
        method: 'POST',
        body: JSON.stringify({ rel_path: sourceRel, target_lufs: -14 }),
      });
      setQcOutput(res.output);
      notify('Master QC tamamlandi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'QC basarisiz');
    }
  };

  const handleLicenseReport = async () => {
    try {
      const res = await apiFetch<{ master: MasterData }>(`/api/projects/${slug}/license/report`, {
        method: 'POST',
        body: JSON.stringify({ gelir_usd: 0 }),
      });
      setData(res.master);
      notify('08_teslim/LICENSE_REPORT.md guncellendi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Lisans raporu hatasi');
    }
  };

  if (mode === 'lisans') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div className="view-header" style={{ marginBottom: 0 }}>
          <div>
            <h1 className="view-title">Lisans ve Teslimat Raporu (LICENSE_REPORT.md)</h1>
            <p className="view-subtitle">
              MiniMax H3 bolge kapisi, ACE-Step ve TTS hak kayitlarinin teslim oncesi ozeti.
            </p>
          </div>
          <div className="actions-row">
            {data?.license_report_exists && (
              <button className="btn" onClick={() => handleReveal('08_teslim/LICENSE_REPORT.md')}>
                Finder&apos;da Goster
              </button>
            )}
            <button className="btn btn-primary" onClick={handleLicenseReport}>
              Lisans Raporu Olustur / Yenile
            </button>
          </div>
        </div>
        <div className="panel">
          <pre className="log-console" style={{ maxHeight: 500 }}>
            {data?.license_report_md || 'Henuz LICENSE_REPORT.md uretilmedi. Yukaridaki butonla olusturabilirsiniz.'}
          </pre>
        </div>
      </div>
    );
  }

  // 4K clips and masters in one list, newest first within each group; either can be played in place.
  const files = [
    ...(data?.clips_4k || []).map((c) => ({ ...c, kind: '4k' as const })),
    ...(data?.masters || []).map((m) => ({ ...m, kind: 'master' as const })),
  ].filter((f, i, all) => all.findIndex((x) => x.rel_path === f.rel_path) === i);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="view-title">4K Rec.709 Master ve Dagitim ({data?.default_size})</h1>
          <p className="view-subtitle">
            DaVinci Resolve icin temiz LOOK=0 · Rec.709 (bt709 / tv) · 10-bit HEVC (hvc1) · -14 LUFS yayin standardi.
          </p>
        </div>
        <div className="actions-row">
          <button className="btn" onClick={handleQC} disabled={!sourceRel}>QC Kontrol (-14 LUFS)</button>
          <button className="btn btn-primary" onClick={handleUpscale} disabled={!sourceRel}>
            4K Master Uret (LOOK=0)
          </button>
        </div>
      </div>

      {mode === 'master' && data && (
        <MasterTools slug={slug} master={data} notify={notify} onJobStarted={onJobStarted} onDone={load} />
      )}

      <div className="banner-safe">
        <span>
          Renk ve Boyut Kilidi: {data?.color_standard} · En-Boy: {data?.aspect} ({data?.default_size}) · LOOK={data?.look} (Renk derecelendirmesiz temiz cikis)
        </span>
      </div>

      <div className="two-col">
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="panel-title"><span>Master Parametreleri</span></div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Kaynak Video</label>
            <select className="input-field mono" value={sourceRel} onChange={(e) => setSourceRel(e.target.value)}>
              {(data?.masters || []).map((m) => (
                <option key={m.rel_path} value={m.rel_path}>{m.rel_path}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Yukseltme Motoru</label>
            <select className="input-field" value={engine} onChange={(e) => setEngine(e.target.value)}>
              <option value="optical">Optik (Lanczos + hafif keskinlestirme, plastik GAN yok · Onerilen)</option>
              <option value="hybrid">Hibrit</option>
              <option value="realesrgan">Real-ESRGAN</option>
            </select>
          </div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Codec</label>
            <select className="input-field" value={codec} onChange={(e) => setCodec(e.target.value)}>
              <option value="hevc10">10-bit HEVC (hvc1 · yuv420p10le)</option>
              <option value="prores">Apple ProRes 422 HQ</option>
              <option value="h264">H.264 8-bit Rec.709</option>
            </select>
          </div>
        </div>

        <div className="panel">
          <div className="panel-title"><span>Mevcut Master ve 4K Dosyaları ({files.length})</span></div>
          {preview && (
            <video key={preview} controls autoPlay preload="auto" src={mediaUrl(slug, preview)}
              style={{ width: '100%', maxHeight: 260, background: '#000', borderRadius: 10, marginBottom: 10 }} />
          )}
          <div className="queue-list">
            {files.length === 0 && <p className="hint">Henüz master ya da 4K klip yok.</p>}
            {files.map((m) => (
              <div key={m.rel_path} className="queue-row" style={{ gridTemplateColumns: '1fr 150px' }}>
                <span className="mono" style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {m.kind === '4k' && <span className="gate-chip gate-next" style={{ marginRight: 6 }}>4K</span>}{m.rel_path}
                </span>
                <span className="actions-row" style={{ gap: 5 }}>
                  <button className={`btn btn-sm ${preview === m.rel_path ? 'btn-primary' : ''}`}
                    onClick={() => setPreview(preview === m.rel_path ? '' : m.rel_path)}>{preview === m.rel_path ? 'Kapat' : 'Oynat'}</button>
                  <button className="btn btn-sm" onClick={() => handleReveal(m.rel_path)}>Finder</button>
                </span>
              </div>
            ))}
          </div>
          {qcOutput && <div className="log-console" style={{ marginTop: 12 }}>{qcOutput}</div>}
        </div>
      </div>
    </div>
  );
}
