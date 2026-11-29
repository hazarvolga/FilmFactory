import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import { useJobSubscription } from '../hooks/useJob';
import type { ProjectState, QueueData, StoryboardData, TelemetryData } from '../types';
import { QueueTools } from './actions/QueueTools';
import { ShotEngineControls } from './actions/ShotEngineControls';

interface Props {
  slug: string;
  refreshTick?: number;
  projectState: ProjectState | null;
  telemetry: TelemetryData | null;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
}

interface ShootDryRunResult {
  ok: boolean;
  gates_ok: boolean;
  brief_gate_error: string;
  h3_gate_error: string;
  layer: string;
  layer_resolution: string;
  layer_steps: number;
  estimate_measured?: boolean;
  project_aspect: string;
  master_resolution: string;
  planned_count: number;
  existing_skipped_count: number;
  estimated_minutes: number;
  confirm_token: string | null;
  closed_gates?: { ad: string; sorun: string }[];
  grammar_warnings?: string[];
  stdout: string;
  stderr: string;
}

type Katman = 'taslak' | 'orta' | 'kilit';
type Adim = 4 | 6 | 8;
type CloudVideoProviderId = 'google_ai' | 'minimax_h3' | 'fal_ai' | 'higgsfield';

const CLOUD_VIDEO_IDS: CloudVideoProviderId[] = ['google_ai', 'minimax_h3', 'fal_ai', 'higgsfield'];
const CLOUD_VIDEO_LABELS: Record<CloudVideoProviderId, string> = {
  google_ai: 'Google AI Studio (Gemini Omni Flash)',
  minimax_h3: 'MiniMax H3',
  fal_ai: 'fal.ai',
  higgsfield: 'Higgsfield',
};

const ONCELIKLER = ['HERO', 'ESSENTIAL', 'SUPPORT', 'RECOVERY', 'OPTIONAL'] as const;
const ADIMLAR: { deger: Adim; ad: string; not: string }[] = [
  { deger: 4, ad: '4 adım', not: 'hızlı deneme, yalnız taslak' },
  { deger: 6, ad: '6 adım', not: 'ölçüldü' },
  { deger: 8, ad: '8 adım', not: 'daha yavaş' },
];
const GECE_TAHMIN_DK: Record<Katman, number> = { taslak: 28, orta: 100, kilit: 180 };

export function CekimKuyrukView({ slug, refreshTick = 0, projectState, telemetry, notify, onJobStarted }: Props) {
  const { subscribe: subscribeJob } = useJobSubscription();
  const [katman, setKatman] = useState<Katman>('kilit');
  const [adim, setAdim] = useState<Adim>(8);
  const [oncelik, setOncelik] = useState<string[]>([]);
  const [zorla, setZorla] = useState(false);
  const [sadece, setSadece] = useState('');
  const [seed, setSeed] = useState('');
  const [secilenler, setSecilenler] = useState(false);
  const [autoManageMlx, setAutoManageMlx] = useState(true);
  const [dryRun, setDryRun] = useState<ShootDryRunResult | null>(null);
  const [queue, setQueue] = useState<QueueData | null>(null);
  const [storyboard, setStoryboard] = useState<StoryboardData | null>(null);
  const [kodBatchRunning, setKodBatchRunning] = useState(false);
  const [logs, setLogs] = useState<string[]>([]);
  const [activeShootJob, setActiveShootJob] = useState<string | null>(null);
  const [unloadingMlx, setUnloadingMlx] = useState(false);
  const [freshTelemetry, setFreshTelemetry] = useState<TelemetryData | null>(null);
  const [cloudProviders, setCloudProviders] = useState<{ id: CloudVideoProviderId; name: string }[]>([]);
  const [cloudProvider, setCloudProvider] = useState<CloudVideoProviderId | ''>('');
  const [cloudShotId, setCloudShotId] = useState('');
  const [cloudRunning, setCloudRunning] = useState(false);

  useEffect(() => {
    apiFetch<{ prova_katman?: Katman; prova_adim?: Adim }>('/api/system/quality-policy')
      .then((p) => {
        if (p.prova_katman) setKatman(p.prova_katman);
        if (p.prova_adim) setAdim(p.prova_adim);
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    apiFetch<{ providers?: { id: string; name?: string; configured?: boolean }[] }>('/api/system/cloud-apis')
      .then((res) => {
        const list = (res.providers || [])
          .filter((p) => p.configured && CLOUD_VIDEO_IDS.includes(p.id as CloudVideoProviderId))
          .map((p) => ({
            id: p.id as CloudVideoProviderId,
            name: CLOUD_VIDEO_LABELS[p.id as CloudVideoProviderId] || p.name || p.id,
          }));
        setCloudProviders(list);
        setCloudProvider((prev) => (prev && list.some((x) => x.id === prev) ? prev : list[0]?.id || ''));
      })
      .catch(() => setCloudProviders([]));
  }, [refreshTick]);

  useEffect(() => {
    setFreshTelemetry(null);
  }, [telemetry]);

  const loadStoryboard = useCallback(async () => {
    try {
      const sb = await apiFetch<StoryboardData>(`/api/projects/${slug}/storyboard`);
      setStoryboard(sb);
    } catch {
      // ignore if shotlist not ready yet
    }
  }, [slug]);

  const loadQueue = useCallback(async () => {
    try {
      const q = await apiFetch<QueueData>('/api/queue');
      setQueue(q);
    } catch {
      // ignore initial queue error
    }
  }, []);

  useEffect(() => {
    loadQueue();
    loadStoryboard();
  }, [loadQueue, loadStoryboard, refreshTick]);

  useEffect(() => {
    setDryRun(null);
  }, [slug, katman, sadece, seed, secilenler, adim, oncelik, zorla]);

  // 4 steps lowers quality: the skill allows it on the draft layer only.
  const katmanSec = (yeni: Katman) => {
    setKatman(yeni);
    if (yeni !== 'taslak' && adim === 4) setAdim(6);
  };

  const oncelikDegistir = (ad: string) =>
    setOncelik((onceki) => (onceki.includes(ad) ? onceki.filter((x) => x !== ad) : [...onceki, ad]));

  const cekimGovdesi = () => ({
    katman,
    adim,
    sadece: sadece || null,
    seed: seed || null,
    oncelik: oncelik.length ? oncelik.join(',') : null,
    secilenler,
    zorla,
  });

  const handleDryRun = async () => {
    try {
      const res = await apiFetch<ShootDryRunResult>(`/api/projects/${slug}/shoot/dry-run`, {
        method: 'POST',
        body: JSON.stringify(cekimGovdesi()),
      });
      setDryRun(res);
      notify('Çekim bütçesi ve güvenlik kapıları hesaplandı.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Dry-run hatasi');
    }
  };

  const handleStartShoot = async () => {
    if (!dryRun?.confirm_token) return;
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/shoot/start`, {
        method: 'POST',
        body: JSON.stringify({ ...cekimGovdesi(), confirm_token: dryRun.confirm_token, auto_manage_mlx: autoManageMlx }),
      });
      setActiveShootJob(res.job_id);
      setLogs([`MiniMax H3 cekimi basladi (is: ${res.job_id})...`]);
      onJobStarted?.(res.job_id);
      subscribeJob(res.job_id, (ev) => {
        if (ev.line) setLogs((prev) => [...prev.slice(-80), ev.line!]);
        if (ev.type === 'done' || ev.type === 'error') {
          setActiveShootJob(null);
          setDryRun(null);
          notify('Cekim isi sonuclandi.');
        }
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Cekim baslatilamadi');
    }
  };

  const handleStopShoot = async () => {
    try {
      await apiFetch(`/api/projects/${slug}/shoot/stop`, { method: 'POST' });
      notify('Temiz DUR sinyali gonderildi: mevcut cekim tamamlaninca siradaki baslamayacak.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'DUR gonderilemedi');
    }
  };

  const handleAddToNightQueue = async () => {
    const args = ['cekim', `Filmler/${slug}`, '--katman', katman];
    if (sadece.trim()) args.push('--sadece', sadece.trim());
    if (seed.trim()) args.push('--seed', seed.trim());
    if (secilenler) args.push('--secilenler');
    if (adim !== 6) args.push('--adim', String(adim));
    if (oncelik.length) args.push('--oncelik', oncelik.join(','));
    if (zorla) args.push('--zorla');
    const est = dryRun?.estimated_minutes || GECE_TAHMIN_DK[katman];
    try {
      const res = await apiFetch<{ queue: QueueData }>('/api/queue/items', {
        method: 'POST',
        body: JSON.stringify({
          ad: `${slug} (${katman})`,
          tahmin_dk: est,
          komut: args,
        }),
      });
      setQueue(res.queue);
      notify('Gece GPU kuyruguna eklendi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kuyruga eklenemedi');
    }
  };

  const handleRemoveQueueItem = async (id: number) => {
    try {
      const res = await apiFetch<{ queue: QueueData }>(`/api/queue/items/${id}`, { method: 'DELETE' });
      setQueue(res.queue);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Silinemedi');
    }
  };

  const handleStopQueue = async () => {
    try {
      await apiFetch('/api/queue/stop', { method: 'POST' });
      loadQueue();
      notify('Gece kuyrugu icin DUR bayragi konuldu.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Gece kuyruğu durdurulamadı');
    }
  };

  const shots = storyboard?.shots || [];
  const kodShots = shots.filter((s) => s.engine === 'kod');
  const h3Shots = shots.filter((s) => s.engine !== 'kod');

  const handleRenderAllKod = async () => {
    if (kodBatchRunning || kodShots.length === 0) return;
    setKodBatchRunning(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/kod/render`, {
        method: 'POST',
        body: JSON.stringify({ dry_run: false }),
      });
      setLogs([`Kodla toplu uretim basladi (${kodShots.length} plan · CPU / HTML Canvas · 1080p)...`]);
      onJobStarted?.(res.job_id);
      subscribeJob(res.job_id, (ev) => {
        if (ev.line) setLogs((prev) => [...prev.slice(-80), ev.line!]);
        if (ev.type === 'done' || ev.type === 'error') {
          setKodBatchRunning(false);
          notify(ev.type === 'done' ? 'Tüm kod planları üretildi.' : 'Kodla üretimde hata oluştu.');
        }
      });
    } catch (err: unknown) {
      setKodBatchRunning(false);
      notify(err instanceof Error ? err.message : 'Kodla toplu uretim baslatilamadi');
    }
  };

  const handleUnloadMlx = async () => {
    setUnloadingMlx(true);
    try {
      const res = await apiFetch<{ count: number; telemetry: TelemetryData }>('/api/system/mlx/unload', {
        method: 'POST',
      });
      setFreshTelemetry(res.telemetry);
      notify(
        res.telemetry.ram.h3_preflight_ok
          ? `MLX-Serve modelleri boşaltıldı (${res.count}); 48 GB bellek kapısı açık.`
          : `MLX-Serve boşaltma istendi (${res.count}); RAM durumu yenilendi.`,
      );
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'MLX-Serve modelleri boşaltılamadı');
    } finally {
      setUnloadingMlx(false);
    }
  };

  const handleCloudShoot = async () => {
    if (!cloudProvider || cloudRunning) return;
    setCloudRunning(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/shoot/cloud`, {
        method: 'POST',
        body: JSON.stringify({
          provider: cloudProvider,
          shot_id: cloudShotId || null,
        }),
      });
      const label = CLOUD_VIDEO_LABELS[cloudProvider] || cloudProvider;
      setLogs([`Bulut video çekimi başladı (${label}${cloudShotId ? ` · ${cloudShotId}` : ' · tüm planlar'})...`]);
      onJobStarted?.(res.job_id);
      notify(`Bulut video çekimi başlatıldı (${label}).`);
      subscribeJob(res.job_id, (ev) => {
        if (ev.line) setLogs((prev) => [...prev.slice(-80), ev.line!]);
        if (ev.type === 'done' || ev.type === 'error') {
          setCloudRunning(false);
          if (ev.type === 'error' || (ev.exit_code != null && ev.exit_code !== 0)) {
            notify(ev.line || 'Bulut video çekimi hata ile sonlandı.');
          } else {
            loadStoryboard();
            notify('Bulut video çekimi tamamlandı.');
          }
        }
      });
    } catch (err: unknown) {
      setCloudRunning(false);
      notify(err instanceof Error ? err.message : 'Bulut video çekimi başlatılamadı');
    }
  };

  const activeTelemetry = freshTelemetry || telemetry;
  const ram = activeTelemetry?.ram;
  const gpu = activeTelemetry?.gpu;
  const ramPct = ram ? Math.min(100, (ram.used_gb / Math.max(1, ram.total_gb)) * 100) : 40;
  const mlxPct = ram ? Math.min(100, (ram.mlx_serve_rss_gb / Math.max(1, ram.total_gb)) * 100) : 5;

  // Shooting layers follow the film's own aspect (21:9 films are not 16:9).
  const taslakRes = projectState?.aspect_specs.keyframe_taslak_res || '640x384';
  const ortaRes = projectState?.aspect_specs.keyframe_orta_res || '960x544';
  const kilitRes = projectState?.aspect_specs.keyframe_res || '1344x768';
  const katmanRes: Record<Katman, string> = { taslak: taslakRes, orta: ortaRes, kilit: kilitRes };
  const katmanAd: Record<Katman, string> = { taslak: 'Taslak', orta: 'Orta', kilit: 'Kilit' };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="view-title">Çekim (MiniMax H3) ve Gece GPU Kuyruğu</h1>
          <p className="view-subtitle">
            48 GB birleşik bellek ön kontrolü, tekil GPU kilidi ve iki aşamalı süre bütçesi onayı.
          </p>
        </div>
        <div className="actions-row">
          <QueueTools notify={notify} onQueue={setQueue} onJobStarted={onJobStarted} reload={loadQueue} />
          <button className="btn btn-danger" onClick={handleStopShoot}>
            DUR (Temiz Durdur)
          </button>
        </div>
      </div>

      {gpu?.busy && (
        <div className="banner-danger">
          <span>
            Tekil GPU Kilidi Aktif: {gpu.external_process || gpu.active_job_label}. Bu is bitene kadar yeni H3 cekimi baslatilmaz.
          </span>
        </div>
      )}

      {ram && !ram.h3_preflight_ok && (
        <div className="banner-warn" style={{ justifyContent: 'space-between', alignItems: 'center', gap: 12 }}>
          <span>
            48 GB RAM Uyarisi: {ram.h3_warning}. Cekim oncesi MLX-Serve modellerini bosaltin.
          </span>
          <button
            type="button"
            className="btn btn-sm btn-primary"
            disabled={unloadingMlx}
            onClick={handleUnloadMlx}
          >
            {unloadingMlx ? 'Boşaltılıyor...' : 'MLX Modellerini Boşalt ve Tekrar Kontrol Et'}
          </button>
        </div>
      )}

      {shots.length > 0 && (
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div className="panel-title">
            <span>
              Plan Motorları ({h3Shots.length} AI · {kodShots.length} Kod)
            </span>
            {kodShots.length > 0 && (
              <button
                type="button"
                className="btn btn-sm btn-kod"
                disabled={kodBatchRunning}
                onClick={handleRenderAllKod}
              >
                {kodBatchRunning ? 'Kod planları üretiliyor...' : `Tüm Kod Planlarını Üret (${kodShots.length})`}
              </button>
            )}
          </div>
          <p className="hint" style={{ margin: 0 }}>
            Her plan için <strong>AI ile üret</strong> (MiniMax H3 · GPU) veya <strong>Kodla üret</strong> (CPU / HTML Canvas · GPU kullanmaz · 1080p) seçebilirsiniz.
          </p>
          <div className="kod-plan-list">
            {shots.map((shot) => (
              <div key={shot.id} className={`kod-plan-row ${shot.engine === 'kod' ? 'is-kod' : ''}`}>
                <div className="kod-plan-info">
                  <span className="mono" style={{ fontWeight: 600 }}>{shot.id}</span>
                  <span className="kod-plan-purpose">{shot.purpose || shot.size || '—'}</span>
                  <span className="mono hint">{shot.duration_s}s</span>
                </div>
                <ShotEngineControls
                  slug={slug}
                  shotId={shot.id}
                  engine={shot.engine}
                  kodSablon={shot.kod_sablon}
                  mimari={shot.mimari}
                  sahne3d={shot.sahne3d}
                  durationS={shot.duration_s}
                  yazi={shot.yazi}
                  showTemplateSelect
                  notify={notify}
                  onUpdated={setStoryboard}
                  onJobStarted={onJobStarted}
                />
                {shot.engine === 'kod' && shot.latest_kod_mp4 && (
                  <div style={{ marginTop: 8, display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
                    <video
                      src={mediaUrl(slug, shot.latest_kod_mp4)}
                      controls
                      muted
                      playsInline
                      preload="metadata"
                      style={{ width: 260, maxWidth: '100%', borderRadius: 8, border: '1px solid var(--border-subtle)', background: '#000' }}
                    />
                    <span className="mono hint">
                      {shot.latest_kod_mp4.split('/').pop()} ({shot.kod_take_count || 1} take)
                    </span>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div className="panel-title">
          <span>Bulut Video Çekimi (Yerel GPU Kullanmaz)</span>
          <span className={`gate-badge ${cloudProviders.length > 0 ? 'pass' : 'wait'}`}>
            {cloudProviders.length > 0 ? `${cloudProviders.length} motor bağlı` : 'Bağlı değil'}
          </span>
        </div>
        {cloudProviders.length === 0 ? (
          <p className="hint" style={{ margin: 0 }}>
            Kurulum → Bulut API&apos;ler&apos;den Google Gemini Omni Flash, MiniMax, fal.ai veya Higgsfield bağlayabilirsiniz.
          </p>
        ) : (
          <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }}>
            <select
              className="input-field"
              style={{ width: 'auto', minWidth: 210 }}
              aria-label="Bulut video motoru"
              value={cloudProvider}
              disabled={cloudRunning}
              onChange={(e) => setCloudProvider(e.target.value as CloudVideoProviderId)}
            >
              {cloudProviders.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <select
              className="input-field mono"
              style={{ width: 'auto', minWidth: 180 }}
              aria-label="Bulut çekim planı"
              value={cloudShotId}
              disabled={cloudRunning}
              onChange={(e) => setCloudShotId(e.target.value)}
            >
              <option value="">Tüm planlar ({shots.length})</option>
              {shots.map((s) => (
                <option key={s.id} value={s.id}>{s.id}{s.purpose ? ` · ${s.purpose.slice(0, 28)}` : ''}</option>
              ))}
            </select>
            <button
              type="button"
              className="btn btn-primary"
              disabled={cloudRunning || !cloudProvider}
              onClick={handleCloudShoot}
            >
              {cloudRunning ? 'Bulut çekimi sürüyor...' : 'Bulut ile Çek (~60 sn/plan)'}
            </button>
          </div>
        )}
      </div>

      <div className="two-col">
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="panel-title"><span>Çekim Katmanı ve Parametreler</span></div>

          <div className="mode-toggle" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
            <button className={`mode-option ${katman === 'taslak' ? 'active' : ''}`} onClick={() => katmanSec('taslak')}>
              <div className="mode-option-title">Taslak</div>
              <div className="mode-option-sub">{taslakRes} · ~1.7 dk / plan</div>
            </button>
            <button className={`mode-option ${katman === 'orta' ? 'active' : ''}`} onClick={() => katmanSec('orta')}>
              <div className="mode-option-title">Orta <span className="tag">denenmedi</span></div>
              <div className="mode-option-sub">{ortaRes} · süre ölçülmedi</div>
            </button>
            <button className={`mode-option ${katman === 'kilit' ? 'active' : ''}`} onClick={() => katmanSec('kilit')}>
              <div className="mode-option-title">Kilit (final)</div>
              <div className="mode-option-sub">{kilitRes} · ~14 dk / plan</div>
            </button>
          </div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Adım sayısı (hız ve kalite)</label>
            <div className="chip-row">
              {ADIMLAR.map((a) => (
                <button
                  key={a.deger}
                  className={`chip ${adim === a.deger ? 'on' : ''}`}
                  disabled={a.deger === 4 && katman !== 'taslak'}
                  title={a.deger === 4 && katman !== 'taslak' ? '4 adım yalnız taslak katmanda kullanılır' : a.not}
                  onClick={() => setAdim(a.deger)}
                >
                  {a.ad} · {a.not}
                </button>
              ))}
            </div>
            {adim !== 6 && (
              <div className="mode-option-sub" style={{ marginTop: 6 }}>
                {adim} adım bu makinede denenmedi: süre tahmini 6 adıma göredir. Take adı sonuna __a{adim} eklenir,
                6 adımlı take&apos;ler silinmez.
              </div>
            )}
          </div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Öncelik (seçilmezse hepsi)</label>
            <div className="chip-row">
              {ONCELIKLER.map((o) => (
                <button key={o} className={`chip ${oncelik.includes(o) ? 'on' : ''}`} onClick={() => oncelikDegistir(o)}>
                  {o}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Yalnız belirli planlar (isteğe bağlı)</label>
            <input
              className="input-field mono"
              placeholder="örneğin: sc01_sh01 veya sc01_sh01,sc01_sh02"
              value={sadece}
              onChange={(e) => setSadece(e.target.value)}
            />
          </div>

          <div>
            <label className="sidebar-label" style={{ display: 'block' }}>Seed (isteğe bağlı)</label>
            <input
              className="input-field mono"
              placeholder="boş bırakılırsa shotlist.json seed kullanılır"
              value={seed}
              onChange={(e) => setSeed(e.target.value)}
            />
          </div>

          <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
            <input type="checkbox" checked={secilenler} onChange={(e) => setSecilenler(e.target.checked)} />
            <span>Yalnız taslakta SEÇİLDİ take&apos;i olan planları çek</span>
          </label>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
            <input type="checkbox" checked={autoManageMlx} onChange={(e) => setAutoManageMlx(e.target.checked)} />
            <span>Çekim başlarken MLX-Serve&apos;i otomatik kapat, bitince geri aç</span>
          </label>

          <label style={{ display: 'flex', alignItems: 'flex-start', gap: 8, cursor: 'pointer' }}>
            <input type="checkbox" checked={zorla} onChange={(e) => setZorla(e.target.checked)} style={{ marginTop: 3 }} />
            <span>
              Zorla: ölçülmemiş kare sayısına izin ver
              {zorla && (
                <span className="mode-option-sub" style={{ display: 'block' }}>
                  Bu katmanda denenmemiş uzunlukta klip çekilir; bellek yetmezse çekim geçersiz çıkabilir.
                </span>
              )}
            </span>
          </label>

          <div className="setting-row">
            <span style={{ color: 'var(--text-secondary)' }}>Çıkış ve master hedefi</span>
            <span className="mono" style={{ fontSize: 11.5 }}>
              {katmanRes[katman]} ({katmanAd[katman]}, {adim} adım) -&gt;{' '}
              {projectState?.aspect_specs.master_res} ({projectState?.aspect})
            </span>
          </div>

          <div className="actions-row" style={{ marginTop: 4 }}>
            <button className="btn btn-primary" onClick={handleDryRun}>
              1. Süre Bütçesini Hesapla
            </button>
            <button className="btn" onClick={handleAddToNightQueue}>
              Gece Kuyruğuna Ekle
            </button>
          </div>

          {dryRun && (
            <div className="panel" style={{ background: '#0e0c0a', borderColor: 'var(--border-amber)' }}>
              <div className="panel-title" style={{ marginBottom: 6 }}>
                <span>Onay Özeti</span>
                <span className="mono" style={{ color: 'var(--amber)' }}>~{dryRun.estimated_minutes} dk</span>
              </div>
              {dryRun.estimate_measured === false && (
                <div className="banner-warn" style={{ marginBottom: 10 }}>
                  <span>Bu süre ölçülmüş değil: seçilen katman ya da adım sayısı bu makinede denenmedi, gerçek süre farklı çıkar.</span>
                </div>
              )}
              <div style={{ fontSize: 12, color: 'var(--text-secondary)', marginBottom: 10 }}>
                Planlanan take: <strong>{dryRun.planned_count}</strong> · Mevcut atlanan: <strong>{dryRun.existing_skipped_count}</strong>
              </div>
              {!dryRun.gates_ok && (
                <div className="banner-danger" style={{ marginBottom: 10 }}>
                  <span>
                    {[dryRun.brief_gate_error, dryRun.h3_gate_error, ...(dryRun.closed_gates || []).map((g) => `${g.ad}: ${g.sorun}`)]
                      .filter(Boolean)
                      .join(' · ') || 'Kapi kapali.'}
                  </span>
                </div>
              )}
              <button
                className="btn btn-primary"
                style={{ width: '100%', justifyContent: 'center' }}
                disabled={!dryRun.confirm_token || Boolean(gpu?.busy) || !ram?.h3_preflight_ok || Boolean(activeShootJob)}
                onClick={handleStartShoot}
              >
                2. Onayla ve Çekimi Başlat
              </button>
            </div>
          )}
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="panel">
            <div className="panel-title">
              <span>Apple M5 Max · 48 GB Birlesik Bellek Durumu</span>
              <span className="mono" style={{ fontSize: 11.5 }}>
                Bos {ram ? ram.available_gb.toFixed(1) : '-'} GB / {ram ? ram.total_gb.toFixed(0) : '48'} GB
              </span>
            </div>
            <div className="ram-meter-bar">
              <div className="ram-seg" style={{ width: `${Math.max(4, ramPct - mlxPct)}%`, background: '#5ea377' }} />
              <div className="ram-seg" style={{ width: `${mlxPct}%`, background: '#d9a452' }} />
            </div>
            <div className="foot-row">
              <span>Sistem Kullanimi</span>
              <span className="mono">MLX-Serve: {ram ? ram.mlx_serve_rss_gb.toFixed(1) : '0.0'} GB (sinir 4.0 GB)</span>
            </div>
          </div>

          <div className="panel">
            <div className="panel-title">
              <span>Gece Kuyrugu ({queue?.items.length || 0} is · ~{queue?.pending_minutes || 0} dk bekliyor)</span>
              <button className="btn btn-sm btn-danger" onClick={handleStopQueue}>Kuyruga DUR Koy</button>
            </div>
            <div className="queue-list">
              {(queue?.items || []).length === 0 ? (
                <div style={{ color: 'var(--text-muted)', fontSize: 12 }}>Gece kuyrugu bos.</div>
              ) : (
                (queue?.items || []).map((item) => (
                  <div key={item.id} className="queue-row">
                    <span className="mono">#{item.id}</span>
                    <span className={`gate-chip ${item.durum === 'tamam' ? 'gate-done' : item.durum === 'calisiyor' ? 'gate-next' : 'gate-wait'}`}>
                      {item.durum}
                    </span>
                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{item.ad}</span>
                    <span className="mono">~{item.tahmin_dk} dk</span>
                    <button
                      className="btn btn-ghost btn-sm"
                      disabled={item.durum === 'calisiyor'}
                      onClick={() => handleRemoveQueueItem(item.id)}
                    >
                      Sil
                    </button>
                  </div>
                ))
              )}
            </div>
          </div>

          {logs.length > 0 && <div className="log-console">{logs.join('\n')}</div>}
        </div>
      </div>
    </div>
  );
}
