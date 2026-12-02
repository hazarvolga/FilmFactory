import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import type { MasterData } from '../types';
import { InterpTools } from './actions/InterpTools';
import { MasterTools } from './actions/MasterTools';
import { SubtitleTools } from './actions/SubtitleTools';
import { SosyalMerkezPanel } from './sosyal/SosyalMerkezPanel';
import { Select } from './ui/Select';
import { useJobSubscriptions } from '../hooks/useJob';
import { YuklemeSeridi } from './YuklemeSeridi';
import { ViewTitle } from './ViewTitle';

interface Props {
  slug: string;
  mode: 'master' | 'lisans';
  refreshTick?: number;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
}

export function MasterTeslimView({ slug, mode, refreshTick = 0, notify, onJobStarted }: Props) {
  // Bileşen kapanınca açık iş akışları (SSE) da kapanır.
  const isAbone = useJobSubscriptions();
  const [data, setData] = useState<MasterData | null>(null);
  const [yukHata, setYukHata] = useState<string | null>(null);
  const [engine, setEngine] = useState('realesrgan');
  const [codec, setCodec] = useState('hevc10');
  const [loudnorm, setLoudnorm] = useState(true);
  const [targetSize, setTargetSize] = useState('');
  const [sourceRel, setSourceRel] = useState('');
  const [qcOutput, setQcOutput] = useState('');
  const [preview, setPreview] = useState('');

  const load = useCallback(async () => {
    try {
      const m = await apiFetch<MasterData>(`/api/projects/${slug}/master`);
      setData(m);
      setYukHata(null);
      setTargetSize((prev) => prev || m.default_size);
      setSourceRel((prev) => prev || m.masters[0]?.rel_path || m.rough_cuts?.[0]?.rel_path || '');
    } catch (err: unknown) {
      const ileti = err instanceof Error ? err.message : 'Master verisi yüklenemedi';
      setYukHata(ileti);
      notify(ileti);
    }
  }, [slug, notify]);

  useEffect(() => {
    setSourceRel('');
    setTargetSize('');
    load();
  }, [load]);

  useEffect(() => {
    if (refreshTick > 0) load();
  }, [refreshTick, load]);

  const handleReveal = async (relPath: string) => {
    try {
      await apiFetch('/api/system/reveal', {
        method: 'POST',
        body: JSON.stringify({ slug, rel_path: relPath }),
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Finder açılamadı');
    }
  };

  const handleRevealColab = async () => {
    try {
      await apiFetch(`/api/projects/${slug}/master/colab-reveal`, { method: 'POST' });
      notify("SeedVR2-3B Colab notebook'u Finder'da açıldı.");
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : "Colab notebook'u Finder'da açılamadı");
    }
  };

  const sizeOptions = data?.aspect === '21:9'
    ? [
        { value: '1920x804', label: '1080p (1920×804)' },
        { value: '3840x1608', label: '4K (3840×1608)' },
      ]
    : [
        { value: '1920x1080', label: '1080p (1920×1080)' },
        { value: '2560x1440', label: '1440p / 2K (2560×1440)' },
        { value: '3840x2160', label: '4K (3840×2160)' },
      ];
  const resolvedSize = targetSize || data?.default_size || '3840x2160';
  // Uzun kenara göre (arka uç `_master_etiket` ile aynı): 3840×1608 (21:9) ve 2160×3840 (dikey) 4K'dır.
  const longSide = Math.max(...resolvedSize.split('x').map(Number));
  const resTag = longSide >= 3840 ? '4k' : longSide >= 2560 ? '1440p' : '1080p';

  const handleConform = async () => {
    if (!data) return;
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/master/conform`, {
        method: 'POST',
        body: JSON.stringify({ size: resolvedSize, engine, loudnorm }),
      });
      onJobStarted?.(res.job_id);
      notify(`Cam gibi master (${resolvedSize}, take bazlı ${engine}) başlatıldı...`);
      isAbone(res.job_id, (ev) => {
        if (ev.type === 'done') {
          load();
        } else if (ev.type === 'error') {
          notify(ev.line || 'Cam gibi master üretimi hata ile sonlandı.');
        }
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Cam gibi master başlatılamadı');
    }
  };

  const handleUpscale = async () => {
    if (!sourceRel || !data) return;
    try {
      const outRel = `08_teslim/masters/${slug}_${resTag}_${engine}_LOOK0.mp4`;
      const isGpu = engine !== 'optical';
      let confirm_token: string | undefined;
      if (isGpu) {
        const dry = await apiFetch<{ confirm_token: string }>(`/api/projects/${slug}/master/upscale`, {
          method: 'POST',
          body: JSON.stringify({
            in_rel_path: sourceRel,
            out_rel_path: outRel,
            size: resolvedSize,
            engine,
            codec,
            loudnorm,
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
          size: resolvedSize,
          engine,
          codec,
          loudnorm,
          dry_run: false,
          confirm_token,
        }),
      });
      onJobStarted?.(res.job_id);
      notify(`Temiz Master (${resolvedSize}, LOOK=0) başlatıldı...`);
      isAbone(res.job_id, (ev) => {
        if (ev.type === 'done') {
          load();
        } else if (ev.type === 'error') {
          notify(ev.line || 'Cam gibi master üretimi hata ile sonlandı.');
        }
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Master üretimi başarısız');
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
      notify('Master QC tamamlandı.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'QC başarısız');
    }
  };

  const handleLicenseReport = async () => {
    try {
      const res = await apiFetch<{ has_critical?: boolean; master: MasterData }>(`/api/projects/${slug}/license/report`, {
        method: 'POST',
        body: JSON.stringify({ gelir_usd: 0 }),
      });
      setData(res.master);
      notify(
        res.has_critical
          ? '08_teslim/LICENSE_REPORT.md güncellendi (kritik uyarılar var — raporu inceleyin).'
          : '08_teslim/LICENSE_REPORT.md güncellendi.',
      );
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Lisans raporu hatası');
    }
  };

  if (mode === 'lisans') {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div className="view-header" style={{ marginBottom: 0 }}>
          <div>
            <ViewTitle className="view-title">Lisans ve Teslimat Raporu (LICENSE_REPORT.md)</ViewTitle>
            <p className="view-subtitle">
              MiniMax H3 bölge kapısı, ACE-Step ve TTS hak kayıtlarının teslim öncesi özeti.
            </p>
          </div>
          <div className="actions-row">
            {data?.license_report_exists && (
              <button className="btn" onClick={() => handleReveal('08_teslim/LICENSE_REPORT.md')}>
                Finder&apos;da Göster
              </button>
            )}
            <button className="btn btn-primary" onClick={handleLicenseReport}>
              Lisans Raporu Oluştur / Yenile
            </button>
          </div>
        </div>
        <div className="panel">
          <pre className="log-console" style={{ maxHeight: 500 }}>
            {data?.license_report_md || 'Henüz LICENSE_REPORT.md üretilmedi. Yukarıdaki butonla oluşturabilirsiniz.'}
          </pre>
        </div>
        <SosyalMerkezPanel slug={slug} notify={notify} />
      </div>
    );
  }

  const sourceOptions = [
    ...(data?.masters || []).map((m) => ({ rel_path: m.rel_path, label: m.rel_path })),
    ...(data?.rough_cuts || []).map((r) => ({ rel_path: r.rel_path, label: `Kaba Kurgu · ${r.name}` })),
  ];

  // 4K clips, masters, and rough cuts in one list, newest first within each group; any can be played in place.
  const files = [
    ...(data?.clips_4k || []).map((c) => ({ ...c, kind: '4k' as const })),
    ...(data?.masters || []).map((m) => ({ ...m, kind: 'master' as const })),
    ...(data?.rough_cuts || []).map((r) => ({ ...r, kind: 'rough' as const })),
  ].filter((f, i, all) => all.findIndex((x) => x.rel_path === f.rel_path) === i);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <YuklemeSeridi yukleniyor={!data && !yukHata} hata={yukHata} onTekrar={() => { void load(); }} />
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <ViewTitle className="view-title">4K Rec.709 Master ve Dağıtım ({resolvedSize})</ViewTitle>
          <p className="view-subtitle">
            DaVinci Resolve için temiz LOOK=0 · Rec.709 (bt709 / tv) · 10-bit HEVC (hvc1) · -14 LUFS yayın standardı.
          </p>
        </div>
        <div className="actions-row">
          <button className="btn" onClick={handleQC} disabled={!sourceRel}>QC Kontrol (-14 LUFS)</button>
          <button className="btn" onClick={handleUpscale} disabled={!sourceRel}
            title="Seçili hazır videoyu büyütür. Kurgu zaten büyütüldüyse AI detay kazandırmaz.">
            Seçili Videoyu Yükselt
          </button>
          <button className="btn btn-primary" onClick={handleConform} disabled={!data}
            title="AI ham take'lere uygulanır, kurgu ve yazı katmanı final çözünürlükte yeniden kurulur.">
            Cam Gibi Master (take'lerden)
          </button>
        </div>
      </div>

      {data?.draft_takes_warning && (
        <div className="banner-warn" role="alert" style={{ marginBottom: 0 }}>
          <span>⚠ {data.draft_takes_warning}</span>
        </div>
      )}

      {mode === 'master' && data && (
        <MasterTools slug={slug} master={data} notify={notify} onJobStarted={onJobStarted} onDone={load} />
      )}

      {mode === 'master' && data && (
        <InterpTools slug={slug} master={data} notify={notify} onJobStarted={onJobStarted} onDone={load} />
      )}

      {mode === 'master' && <SubtitleTools slug={slug} notify={notify} />}

      <div className="banner-safe">
        <span>
          Renk ve Boyut Kilidi: {data?.color_standard} · En-Boy: {data?.aspect} ({resolvedSize}) · LOOK={data?.look} (Renk derecelendirmesiz temiz çıkış)
        </span>
      </div>

      <div className="two-col">
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="panel-title"><span>Master Parametreleri</span></div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Kaynak Video</label>
            <Select className="input-field mono" value={sourceRel} onChange={(v) => setSourceRel(v)}>
              {sourceOptions.length === 0 && <option value="">Kaynak video bulunamadı</option>}
              {sourceOptions.map((opt) => (
                <option key={opt.rel_path} value={opt.rel_path}>{opt.label}</option>
              ))}
            </Select>
          </div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Hedef Çözünürlük</label>
            <Select className="input-field mono" value={resolvedSize} onChange={(v) => setTargetSize(v)}>
              {sizeOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>{opt.label}</option>
              ))}
            </Select>
          </div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Yükseltme Motoru</label>
            <Select className="input-field" value={engine} onChange={(v) => setEngine(v)}>
              <option value="realesrgan">AI · Real-ESRGAN animevideov3 (Önerilen)</option>
              <option value="optical">Optik (Lanczos + hafif keskinleştirme, AI yok)</option>
              <option value="hybrid">Hibrit (%55 optik · yumuşak)</option>
            </Select>
          </div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Codec</label>
            <Select className="input-field" value={codec} onChange={(v) => setCodec(v)}>
              <option value="hevc10">10-bit HEVC (hvc1 · yuv420p10le)</option>
              <option value="prores">Apple ProRes 422 HQ</option>
              <option value="h264">H.264 8-bit Rec.709</option>
            </Select>
          </div>

          <label className="cleanup-check" style={{ marginTop: 2 }}>
            <input type="checkbox" checked={loudnorm} onChange={(e) => setLoudnorm(e.target.checked)} />
            <span>-14 LUFS ses normalize (yayın standardı)</span>
          </label>

          {/taslak|rough/i.test(sourceRel) && (
            <div className="banner-warn" style={{ marginBottom: 0 }}>
              <span>
                Uyarı: Seçili kaynak kaba kurgu; bu dosya zaten Lanczos ile büyütülmüş. Net sonuç için <b>Cam Gibi Master (take'lerden)</b> kullanın.
              </span>
            </div>
          )}

          <div
            data-yuvarlak-yok
            style={{
              marginTop: 4,
              padding: '10px 12px',
              borderRadius: 8,
              border: '1px solid var(--border-subtle)',
              background: 'rgba(255, 255, 255, 0.025)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 10,
              flexWrap: 'wrap',
            }}
          >
            <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
              <strong style={{ fontSize: 12.5 }}>Google Colab A100 · SeedVR2-3B 4K (~30–90 sn)</strong>
              <span className="hint" style={{ fontSize: 11.5 }}>
                Bulut A100 GPU ile 4K Rec.709 (LOOK=0) sinema yükseltme notebook&apos;u.
              </span>
            </div>
            <div className="actions-row" style={{ gap: 6 }}>
              <button type="button" className="btn btn-sm" onClick={handleRevealColab}>
                Notebook&apos;u Finder&apos;da Aç
              </button>
              <a
                className="btn btn-sm btn-primary"
                href="https://colab.research.google.com/"
                target="_blank"
                rel="noreferrer"
              >
                Google Colab&apos;ı Aç ↗
              </a>
            </div>
          </div>
        </div>

        <div className="panel">
          <div className="panel-title"><span>Mevcut Master, 4K ve Kaba Kurgu Dosyaları ({files.length})</span></div>
          {preview && (
            <video key={preview} controls autoPlay preload="auto" src={mediaUrl(slug, preview)}
              data-yuvarlak-yok
              style={{ width: '100%', maxHeight: 260, background: '#000', borderRadius: 10, marginBottom: 10 }} />
          )}
          <div className="queue-list">
            {files.length === 0 && <p className="hint">Henüz master, 4K klip ya da kaba kurgu yok.</p>}
            {files.map((m) => (
              <div key={m.rel_path} className="queue-row" style={{ gridTemplateColumns: '1fr 150px' }}>
                <span className="mono" style={{ overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {m.kind === '4k' && <span className="gate-chip gate-next" style={{ marginRight: 6 }}>4K</span>}
                  {m.kind === 'rough' && <span className="gate-chip gate-wait" style={{ marginRight: 6 }}>Kaba</span>}
                  {m.rel_path}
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
