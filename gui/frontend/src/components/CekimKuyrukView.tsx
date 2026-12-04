import { GatesPanel } from './GatesPanel';
import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import { useJobSubscription } from '../hooks/useJob';
import type { DailiesData, ProjectState, QueueData, StoryboardData, TelemetryData } from '../types';
import { QueueTools } from './actions/QueueTools';
import { ConfirmJobModal } from './ConfirmJobModal';
import { ShotEngineControls } from './actions/ShotEngineControls';
import { Select } from './ui/Select';
import { ViewTitle } from './ViewTitle';

interface Props {
  slug: string;
  refreshTick?: number;
  projectState: ProjectState | null;
  telemetry: TelemetryData | null;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
  /** Dışarıdan plan seçimi (akış yan kolonu / plan çekmecesi): `n` değişince `sadece` = planlar, prova sıfırlanır. */
  disSecim?: { planlar: string[]; n: number };
}

interface DryRunBelirtec {
  confirm_token?: string | null;
  plan_sayisi?: number;
  uyari?: string;
  estimate?: string;
  stdout?: string;
  stderr?: string;
}

interface OnayBekleyen {
  tur: 'kod' | 'bulut';
  label: string;
  govde: Record<string, unknown>;
  token: string;
  dry: { estimate?: string; stdout?: string };
  hint: string;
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

export function CekimKuyrukView({ slug, refreshTick = 0, projectState, telemetry, notify, onJobStarted, disSecim }: Props) {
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
  /** Paket1: dry-run belirteci alınmış, yönetmenin "Başlat" onayını bekleyen iş. */
  const [onayBekleyen, setOnayBekleyen] = useState<OnayBekleyen | null>(null);
  const [logs, setLogs] = useState<string[]>([]);
  const [activeShootJob, setActiveShootJob] = useState<string | null>(null);
  const [unloadingMlx, setUnloadingMlx] = useState(false);
  const [freshTelemetry, setFreshTelemetry] = useState<TelemetryData | null>(null);
  const [cloudProviders, setCloudProviders] = useState<{ id: CloudVideoProviderId; name: string }[]>([]);
  const [cloudProvider, setCloudProvider] = useState<CloudVideoProviderId | ''>('');
  const [cloudShotId, setCloudShotId] = useState('');
  const [cloudRunning, setCloudRunning] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showPlanMotors, setShowPlanMotors] = useState(false);
  const [dailies, setDailies] = useState<DailiesData | null>(null);
  const [previewShotId, setPreviewShotId] = useState<string>('');
  const [selectedTakeIdx, setSelectedTakeIdx] = useState<number>(0);

  const disSecimN = disSecim?.n;
  const disPlanlar = disSecim?.planlar;
  useEffect(() => {
    if (disSecimN === undefined || !disPlanlar) return;
    setSadece(disPlanlar.join(','));
    setDryRun(null);
    // Yalnız n değişince uygulanır: aynı n ile gelen yeni dizi kullanıcının seçimini ezmez.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [disSecimN]);

  const selectedShotIds = sadece.split(',').map((x) => x.trim()).filter(Boolean);
  const toggleShotInSadece = (id: string) => {
    setDryRun(null);
    setPreviewShotId(id);
    setSelectedTakeIdx(0);
    const next = selectedShotIds.includes(id)
      ? selectedShotIds.filter((x) => x !== id)
      : [...selectedShotIds, id];
    setSadece(next.join(','));
  };

  const loadDailies = useCallback(async () => {
    try {
      const d = await apiFetch<DailiesData>(`/api/projects/${slug}/dailies`);
      setDailies(d);
    } catch {
      // ignore if dailies not ready
    }
  }, [slug]);

  useEffect(() => {
    loadDailies();
  }, [loadDailies, refreshTick]);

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
          loadDailies();
          loadStoryboard();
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
  /** Hiçbir plan H3 değilse (Blender/kod): H3 başlatma denetimleri gösterilmez. Toplu çekim Otomatik pilotun Durak 2'sinde,
   * tek plan "Niyet & Storyboard" adımındaki "Blender ile çek" düğmesindedir. */
  const h3Yok = shots.length > 0 && shots.every((s) => s.engine !== 'h3');
  const kodShots = shots.filter((s) => s.engine === 'kod');
  const h3Shots = shots.filter((s) => s.engine !== 'kod');

  /** Paket1 G1: toplu kod render önce denetlenir (dry-run belirteci); iş onay penceresindeki "Başlat" ile başlar. */
  const handleRenderAllKod = async () => {
    if (kodBatchRunning || kodShots.length === 0 || onayBekleyen) return;
    try {
      const dry = await apiFetch<DryRunBelirtec>(`/api/projects/${slug}/kod/render`, {
        method: 'POST',
        body: JSON.stringify({ dry_run: true }),
      });
      if (!dry.confirm_token) {
        notify(dry.stderr?.trim() || 'Kod render denetimi onay belirteci döndürmedi.');
        return;
      }
      setOnayBekleyen({
        tur: 'kod', label: `Tüm kod planları (${kodShots.length})`, govde: {}, token: dry.confirm_token,
        dry: { estimate: dry.estimate, stdout: dry.stdout },
        hint: 'Render yalnız Başlat ile başlar. 3B şablonlar GPU kullanır.',
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kod render denetimi başarısız');
    }
  };

  const startRenderAllKod = async (token: string) => {
    setKodBatchRunning(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/kod/render`, {
        method: 'POST',
        body: JSON.stringify({ dry_run: false, confirm_token: token }),
      });
      setLogs([`Kodla toplu uretim basladi (${kodShots.length} plan)...`]);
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

  const onayla = () => {
    if (!onayBekleyen) return;
    const { tur, token, govde } = onayBekleyen;
    setOnayBekleyen(null);
    if (tur === 'kod') void startRenderAllKod(token);
    else void startCloudShoot(govde, token);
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

  /** Paket1 G3: bulut çekimi ücretli; önce plan sayısı ve ücret uyarısı gösterilir, iş yalnız "Başlat" ile başlar. */
  const handleCloudShoot = async () => {
    if (!cloudProvider || cloudRunning || onayBekleyen) return;
    const govde = { provider: cloudProvider, shot_id: cloudShotId || null };
    try {
      const dry = await apiFetch<DryRunBelirtec>(`/api/projects/${slug}/shoot/cloud`, {
        method: 'POST',
        body: JSON.stringify({ ...govde, dry_run: true }),
      });
      if (!dry.confirm_token) {
        notify(dry.stderr?.trim() || 'Bulut çekim denetimi onay belirteci döndürmedi.');
        return;
      }
      const label = CLOUD_VIDEO_LABELS[cloudProvider] || cloudProvider;
      setOnayBekleyen({
        tur: 'bulut', label: `Bulut video çekimi (${label})`, govde, token: dry.confirm_token,
        dry: { estimate: `${label} · ${cloudShotId || 'tüm planlar'} · ${dry.plan_sayisi ?? '?'} plan` },
        hint: dry.uyari || 'Bu iş bulut sağlayıcısında ücretlendirilir.',
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Bulut çekim denetimi başarısız');
    }
  };

  const startCloudShoot = async (govde: Record<string, unknown>, token: string) => {
    const provider = String(govde.provider) as CloudVideoProviderId;
    const shotId = typeof govde.shot_id === 'string' ? govde.shot_id : '';
    setCloudRunning(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/shoot/cloud`, {
        method: 'POST',
        body: JSON.stringify({ ...govde, dry_run: false, confirm_token: token }),
      });
      const label = CLOUD_VIDEO_LABELS[provider] || provider;
      setLogs([`Bulut video çekimi başladı (${label}${shotId ? ` · ${shotId}` : ' · tüm planlar'})...`]);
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
          <ViewTitle className="view-title">{h3Yok ? 'Çekim ve Gece GPU Kuyruğu' : 'Çekim (MiniMax H3) ve Gece GPU Kuyruğu'}</ViewTitle>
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

      <GatesPanel slug={slug} refreshTick={refreshTick} notify={notify} />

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
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(4, minmax(0, 1fr))',
            gap: 10,
          }}
        >
          <div className="panel" style={{ padding: '10px 12px' }}>
            <div className="sidebar-label" style={{ marginBottom: 2 }}>Planlar</div>
            <div className="mono" style={{ fontSize: 16, fontWeight: 600 }}>
              {h3Shots.length} AI · {kodShots.length} Kod
            </div>
          </div>
          <div className="panel" style={{ padding: '10px 12px' }}>
            <div className="sidebar-label" style={{ marginBottom: 2 }}>Hazır Keyframe</div>
            <div className="mono" style={{ fontSize: 16, fontWeight: 600 }}>
              {shots.filter((s) => Boolean(s.keyframe)).length} / {shots.length}
            </div>
          </div>
          <div className="panel" style={{ padding: '10px 12px' }}>
            <div className="sidebar-label" style={{ marginBottom: 2 }}>GPU &amp; Bellek</div>
            <div className="mono" style={{ fontSize: 16, fontWeight: 600, color: gpu?.busy ? 'var(--amber)' : 'var(--text-primary)' }}>
              {gpu?.busy ? 'Meşgul' : 'Hazır'} · {ram ? `${ram.available_gb.toFixed(1)} GB` : '-'}
            </div>
          </div>
          <div className="panel" style={{ padding: '10px 12px' }}>
            <div className="sidebar-label" style={{ marginBottom: 2 }}>Gece Kuyruğu</div>
            <div className="mono" style={{ fontSize: 16, fontWeight: 600 }}>
              {queue?.items.length || 0} iş · ~{queue?.pending_minutes || 0} dk
            </div>
          </div>
        </div>
      )}

      <div className="two-col">
        {h3Yok ? (
          <div className="panel" data-testid="h3-yok-paneli" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div className="panel-title"><span>Çekim bu filmde Otomatik pilottadır</span></div>
            <p className="hint" style={{ margin: 0 }}>
              H3 planı yok: bu filmin planları Blender (ya da kod) ile üretilir. Çekimi Otomatik pilotun Durak 2 penceresinden
              (süre tahmini ve onayla) başlatın; müzik, ses, çekim, kurgu ve miks orada tek akışta çalışır. H3 çekimi başlatılmaz.
            </p>
            <p className="hint" style={{ margin: 0 }}>
              Tek bir planı "Niyet &amp; Storyboard" adımında planı açıp "Blender ile çek" düğmesiyle çekebilirsiniz.
            </p>
          </div>
        ) : (
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="panel-title">
            <span>Yerel Çekim (MiniMax H3)</span>
            <span className="mono hint" style={{ fontSize: 11 }}>
              {katmanRes[katman]} ({katmanAd[katman]}, {adim} adım)
            </span>
          </div>

          <div className="mode-toggle" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
            <button className={`mode-option ${katman === 'taslak' ? 'active' : ''}`} onClick={() => katmanSec('taslak')}>
              <div className="mode-option-title">Taslak</div>
              <div className="mode-option-sub">{taslakRes} · ~1.7 dk</div>
            </button>
            <button className={`mode-option ${katman === 'orta' ? 'active' : ''}`} onClick={() => katmanSec('orta')}>
              <div className="mode-option-title">Orta</div>
              <div className="mode-option-sub">{ortaRes} · denenmedi</div>
            </button>
            <button className={`mode-option ${katman === 'kilit' ? 'active' : ''}`} onClick={() => katmanSec('kilit')}>
              <div className="mode-option-title">Kilit (final)</div>
              <div className="mode-option-sub">{kilitRes} · ~14 dk</div>
            </button>
          </div>

          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
              <label className="sidebar-label" style={{ margin: 0 }}>Hangi planlar çekilsin?</label>
              <span className="mono hint" style={{ fontSize: 11 }}>
                {selectedShotIds.length === 0 ? `Tümü (${shots.length})` : `${selectedShotIds.length} plan seçili`}
              </span>
            </div>
            {shots.length > 0 && (
              <div className="chip-row" style={{ marginBottom: 8 }}>
                <button
                  type="button"
                  className={`chip ${selectedShotIds.length === 0 ? 'on' : ''}`}
                  onClick={() => { setDryRun(null); setSadece(''); }}
                >
                  Tümü
                </button>
                {shots.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    className={`chip mono ${selectedShotIds.includes(s.id) ? 'on' : ''}`}
                    title={s.purpose || s.id}
                    onClick={() => toggleShotInSadece(s.id)}
                  >
                    {s.id}
                  </button>
                ))}
              </div>
            )}
            <input
              className="input-field mono"
              aria-label="Yalnız belirli planlar"
              placeholder="Tümü (veya tıklayarak seçin: sc01_sh01)"
              value={sadece}
              onChange={(e) => { setDryRun(null); setSadece(e.target.value); }}
            />
          </div>

          <div className="actions-row" style={{ marginTop: 2 }}>
            <button className="btn btn-primary" onClick={handleDryRun}>
              1. Süre Bütçesini Hesapla
            </button>
            <button className="btn" onClick={handleAddToNightQueue}>
              Gece Kuyruğuna Ekle
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              style={{ marginLeft: 'auto' }}
              onClick={() => setShowAdvanced((v) => !v)}
            >
              Gelişmiş Ayarlar {showAdvanced ? '▾' : '▸'}
            </button>
          </div>

          {showAdvanced && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, paddingTop: 8, borderTop: '1px solid var(--border-subtle)' }}>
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
                    {adim} adım bu makinede denenmedi: süre tahmini 6 adıma göredir. Take adı sonuna __a{adim} eklenir.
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
                <span>Zorla: ölçülmemiş kare sayısına izin ver</span>
              </label>
              <div className="setting-row">
                <span style={{ color: 'var(--text-secondary)' }}>Master hedefi</span>
                <span className="mono" style={{ fontSize: 11.5 }}>
                  {projectState?.aspect_specs.master_res} ({projectState?.aspect})
                </span>
              </div>
            </div>
          )}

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
        )}

        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {(() => {
            const groupsByShot = new Map((dailies?.groups || []).map((g) => [g.shot_id, g]));
            const firstWithVideo = shots.find((s) => (groupsByShot.get(s.id)?.takes || []).some((t) => Boolean(t.mp4_rel)));
            const activeId = previewShotId || selectedShotIds[0] || firstWithVideo?.id || shots[0]?.id || '';
            const activeShot = shots.find((s) => s.id === activeId) || null;
            const activeGroup = activeId ? groupsByShot.get(activeId) : undefined;
            const videoTakes = (activeGroup?.takes || []).filter((t) => Boolean(t.mp4_rel)).slice().reverse();
            const safeIdx = Math.min(selectedTakeIdx, Math.max(0, videoTakes.length - 1));
            const currentTake = videoTakes[safeIdx] || null;
            return (
              <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div className="panel-title">
                  <span>Canlı Önizleme {activeShot ? `· ${activeShot.id}` : ''}</span>
                  <div className="actions-row" style={{ gap: 6 }}>
                    {shots.length > 0 && (
                      <Select
                        className="input-field mono"
                        aria-label="Önizlenecek plan"
                        style={{ width: 'auto', padding: '3px 8px', fontSize: 11.5 }}
                        value={activeId}
                        onChange={(v) => { setPreviewShotId(v); setSelectedTakeIdx(0); }}
                      >
                        {shots.map((s) => {
                          const cnt = (groupsByShot.get(s.id)?.takes || []).filter((t) => Boolean(t.mp4_rel)).length;
                          return (
                            <option key={s.id} value={s.id}>
                              {s.id}{cnt > 0 ? ` (${cnt} video)` : s.keyframe ? ' (keyframe)' : ''}
                            </option>
                          );
                        })}
                      </Select>
                    )}
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => { loadDailies(); loadStoryboard(); }}>
                      Yenile
                    </button>
                  </div>
                </div>
                {currentTake?.mp4_rel ? (
                  <>
                    <video
                      key={currentTake.mp4_rel}
                      src={mediaUrl(slug, currentTake.mp4_rel)}
                      controls
                      playsInline
                      preload="metadata"
                      data-yuvarlak-yok
                      style={{ width: '100%', maxHeight: 260, borderRadius: 8, background: '#000', border: '1px solid var(--border-subtle)' }}
                    />
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap', fontSize: 11.5 }}>
                      <span className="mono" style={{ color: 'var(--text-secondary)' }}>
                        {currentTake.katman} · {currentTake.sure_sn ? `${currentTake.sure_sn}s` : ''} · {currentTake.karar || currentTake.kapi || 'take'}
                      </span>
                      {videoTakes.length > 1 && (
                        <div className="chip-row">
                          {videoTakes.slice(0, 5).map((t, idx) => (
                            <button
                              key={t.take}
                              type="button"
                              className={`chip mono ${idx === safeIdx ? 'on' : ''}`}
                              onClick={() => setSelectedTakeIdx(idx)}
                            >
                              #{videoTakes.length - idx} ({t.katman})
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  </>
                ) : activeShot?.latest_kod_mp4 ? (
                  <video
                    key={activeShot.latest_kod_mp4}
                    src={mediaUrl(slug, activeShot.latest_kod_mp4)}
                    controls
                    playsInline
                    preload="metadata"
                    data-yuvarlak-yok
                    style={{ width: '100%', maxHeight: 260, borderRadius: 8, background: '#000', border: '1px solid var(--border-subtle)' }}
                  />
                ) : activeShot?.keyframe ? (
                  <>
                    <img
                      src={mediaUrl(slug, activeShot.keyframe)}
                      alt={`${activeShot.id} keyframe`}
                      data-yuvarlak-yok
                      style={{ width: '100%', maxHeight: 240, objectFit: 'contain', borderRadius: 8, background: '#000', border: '1px solid var(--border-subtle)' }}
                    />
                    <span className="hint" style={{ fontSize: 11.5 }}>
                      Henüz video çekilmedi · hazır keyframe. Soldan <strong>{activeShot.id}</strong> seçip çekince video anında burada oynar.
                    </span>
                  </>
                ) : (
                  <div className="hint" style={{ padding: '14px 0', textAlign: 'center' }}>
                    Bu plan için henüz keyframe veya video yok.
                  </div>
                )}
              </div>
            );
          })()}

          <div className="panel">
            <div className="panel-title">
              <span>48 GB Birleşik Bellek</span>
              <span className="mono" style={{ fontSize: 11.5 }}>
                Boş {ram ? ram.available_gb.toFixed(1) : '-'} / {ram ? ram.total_gb.toFixed(0) : '48'} GB
              </span>
            </div>
            <div className="ram-meter-bar">
              <div className="ram-seg" style={{ width: `${Math.max(4, ramPct - mlxPct)}%`, background: '#5ea377' }} />
              <div className="ram-seg" style={{ width: `${mlxPct}%`, background: '#d9a452' }} />
            </div>
            <div className="foot-row">
              <span>Sistem</span>
              <span className="mono">MLX-Serve: {ram ? ram.mlx_serve_rss_gb.toFixed(1) : '0.0'} GB (sınır 4.0 GB)</span>
            </div>
          </div>

          <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div className="panel-title">
              <span>Bulut Video Çekimi</span>
              <span className={`gate-badge ${cloudProviders.length > 0 ? 'pass' : 'wait'}`}>
                {cloudProviders.length > 0 ? `${cloudProviders.length} motor` : 'Bağlı değil'}
              </span>
            </div>
            {cloudProviders.length === 0 ? (
              <p className="hint" style={{ margin: 0 }}>
                Kurulum → Bulut API&apos;ler&apos;den Gemini Omni Flash, MiniMax, fal.ai veya Higgsfield bağlayabilirsiniz.
              </p>
            ) : (
              <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }}>
                <Select
                  className="input-field"
                  style={{ width: 'auto', minWidth: 170 }}
                  aria-label="Bulut video motoru"
                  value={cloudProvider}
                  disabled={cloudRunning}
                  onChange={(v) => setCloudProvider(v as CloudVideoProviderId)}
                >
                  {cloudProviders.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </Select>
                <Select
                  className="input-field mono"
                  style={{ width: 'auto', minWidth: 150 }}
                  aria-label="Bulut çekim planı"
                  value={cloudShotId}
                  disabled={cloudRunning}
                  onChange={(v) => setCloudShotId(v)}
                >
                  <option value="">Tüm planlar ({shots.length})</option>
                  {shots.map((s) => (
                    <option key={s.id} value={s.id}>{s.id}{s.purpose ? ` · ${s.purpose.slice(0, 22)}` : ''}</option>
                  ))}
                </Select>
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  disabled={cloudRunning || !cloudProvider}
                  onClick={handleCloudShoot}
                >
                  {cloudRunning ? 'Sürüyor...' : 'Bulutla Çek'}
                </button>
              </div>
            )}
          </div>

          <div className="panel">
            <div className="panel-title">
              <span>Gece Kuyruğu ({queue?.items.length || 0} iş · ~{queue?.pending_minutes || 0} dk)</span>
              <button className="btn btn-sm btn-danger" onClick={handleStopQueue}>DUR Koy</button>
            </div>
            <div className="queue-list">
              {(queue?.items || []).length === 0 ? (
                <div style={{ color: 'var(--text-muted)', fontSize: 12 }}>Gece kuyruğu boş.</div>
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

      {shots.length > 0 && (
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div className="panel-title" style={{ cursor: 'pointer' }} onClick={() => setShowPlanMotors((v) => !v)}>
            <span>
              Plan Motorları &amp; Kinetik Yazı ({h3Shots.length} AI · {kodShots.length} Kod) {showPlanMotors ? '▾' : '▸'}
            </span>
            <div className="actions-row" onClick={(e) => e.stopPropagation()}>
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
              <button
                type="button"
                className="btn btn-ghost btn-sm"
                onClick={() => setShowPlanMotors((v) => !v)}
              >
                {showPlanMotors ? 'Gizle' : 'Aç'}
              </button>
            </div>
          </div>
          {showPlanMotors && (
            <>
              <p className="hint" style={{ margin: 0 }}>
                Her plan için <strong>AI ile üret</strong> (GPU) veya <strong>Kodla üret</strong> (CPU / HTML Canvas · 1080p) seçebilirsiniz.
              </p>
              <div className="kod-plan-list">
                {shots.map((shot) => {
                  const takeCount = (dailies?.groups.find((g) => g.shot_id === shot.id)?.takes || []).filter((t) => Boolean(t.mp4_rel)).length;
                  return (
                  <div key={shot.id} className={`kod-plan-row ${shot.engine === 'kod' ? 'is-kod' : ''}`}>
                    <div className="kod-plan-info" style={{ cursor: 'pointer' }} onClick={() => { setPreviewShotId(shot.id); setSelectedTakeIdx(0); }}>
                      {shot.keyframe && (
                        <img
                          src={mediaUrl(slug, shot.keyframe)}
                          alt={shot.id}
                          data-yuvarlak-yok
                          style={{ width: 56, height: 32, objectFit: 'cover', borderRadius: 4, border: '1px solid var(--border-subtle)' }}
                        />
                      )}
                      <span className="mono" style={{ fontWeight: 600 }}>{shot.id}</span>
                      <span className="kod-plan-purpose">{shot.purpose || shot.size || '—'}</span>
                      <span className="mono hint">{shot.duration_s}s</span>
                      {takeCount > 0 && <span className="gate-badge pass">{takeCount} video</span>}
                    </div>
                    <ShotEngineControls
                      slug={slug}
                      shotId={shot.id}
                      engine={shot.engine}
                      kodSablon={shot.kod_sablon}
                      kodSablonOtomatik={shot.kod_sablon_otomatik}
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
                          data-yuvarlak-yok
                          style={{ width: 260, maxWidth: '100%', borderRadius: 8, border: '1px solid var(--border-subtle)', background: '#000' }}
                        />
                        <span className="mono hint">
                          {shot.latest_kod_mp4.split('/').pop()} ({shot.kod_take_count || 1} take)
                        </span>
                      </div>
                    )}
                  </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      )}
      <ConfirmJobModal
        pending={onayBekleyen && { label: onayBekleyen.label, dry: onayBekleyen.dry }}
        hint={onayBekleyen?.hint}
        onCancel={() => setOnayBekleyen(null)}
        onConfirm={onayla}
      />
    </div>
  );
}
