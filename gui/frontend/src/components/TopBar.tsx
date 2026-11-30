import { useEffect, useState } from 'react';
import { fetchHealth, HEALTH_LABEL, type Health } from '../lib/health';
import type { Route } from '../hooks/useRoute';
import type { JobSummary, ProjectSummary, TelemetryData } from '../types';
import { Select } from './ui/Select';

interface Props {
  route: Route;
  projects: ProjectSummary[];
  telemetry: TelemetryData | null;
  jobs: JobSummary[];
  detail: boolean;
  onToggleDetail: () => void;
  onNavigate: (r: Route) => void;
  onOpenJobs: () => void;
}

const NAV: { page: 'pano' | 'projeler' | 'kurulum'; label: string }[] = [
  { page: 'pano', label: 'Pano' },
  { page: 'projeler', label: 'Projeler' },
  { page: 'kurulum', label: 'Kurulum' },
];

export function TopBar({ route, projects, telemetry, jobs, detail, onToggleDetail, onNavigate, onOpenJobs }: Props) {
  const ram = telemetry?.ram;
  const mlx = telemetry?.mlx_serve;
  const gpu = telemetry?.gpu;
  const gpuBusy = Boolean(gpu?.busy);
  const isMlxBusy = gpuBusy && gpu?.active_kind === 'mlx';
  const gpuActiveName = gpu?.external_process || gpu?.active_job_label || (isMlxBusy ? 'MLX' : 'sd-cli');
  const gpuWaiters = gpu?.waiters ?? 0;
  const gpuBusyLabel = gpuBusy
    ? `${isMlxBusy ? 'AI meşgul' : 'GPU meşgul'}: ${gpuActiveName}${gpuWaiters > 0 ? ` (+${gpuWaiters} sırada)` : ''}`
    : 'GPU uygun';
  const runningJobs = jobs.filter((j) => j.status === 'running').length;
  const [health, setHealth] = useState<Health | null>(null);
  const version = health?.sinema_version ?? '';

  useEffect(() => {
    let alive = true;
    void fetchHealth().then((h) => { if (alive) setHealth(h); });
    return () => { alive = false; };
  }, []);

  return (
    <header className="topbar">
      <div className="topbar-left">
        <button className="brand" onClick={() => onNavigate({ page: 'pano' })} aria-label="Panoya dön">
          <div className="brand-mark">FF</div>
          <div>
            <div className="brand-title">FilmFactory Studio</div>
            <div className="brand-sub detail-only">sinema-studyo{version ? ` v${version}` : ''}</div>
          </div>
        </button>
        <nav className="main-nav" aria-label="Ana gezinme">
          {NAV.map((n) => (
            <button key={n.page} className={`nav-btn ${route.page === n.page ? 'active' : ''}`}
              aria-current={route.page === n.page ? 'page' : undefined} onClick={() => onNavigate({ page: n.page })}>
              {n.label}
            </button>
          ))}
        </nav>
        {route.page === 'film' && (
          <Select className="input-field film-select" aria-label="Açık film" value={route.slug}
            title={projects.find((p) => p.slug === route.slug)?.title || route.slug}
            onChange={(v) => onNavigate({ page: 'film', slug: v, stage: route.stage })}>
            {!projects.some((p) => p.slug === route.slug) && <option value={route.slug}>{route.slug}</option>}
            {projects.map((p) => <option key={p.slug} value={p.slug}>{p.display_title || p.title || p.slug}</option>)}
          </Select>
        )}
      </div>

      <div className="topbar-right">
        {health && (
          <div className={`telemetry-pill${health.status === 'ok' ? ' detail-only' : ''}`} role="status" data-testid="health-badge"
            title={health.issues.length ? health.issues.join('\n') : HEALTH_LABEL[health.status]}>
            <span className={`dot ${health.status === 'ok' ? 'dot-sage' : health.status === 'degraded' ? 'dot-amber' : 'dot-crimson'}`} />
            <span>{HEALTH_LABEL[health.status]}{health.issues.length > 0 ? ` (${health.issues.length} sorun)` : ''}</span>
          </div>
        )}
        <button className="telemetry-pill" onClick={onOpenJobs} title="Arka plan işleri">
          <span className={`dot ${runningJobs > 0 ? 'dot-amber' : 'dot-sage'}`} />
          <span>{runningJobs > 0 ? `${runningJobs} iş sürüyor` : 'İş yok'}</span>
        </button>
        <div className="telemetry-pill" title={ram?.h3_warning || 'Birleşik bellek'}>
          <span className={`dot ${ram?.h3_preflight_ok ? 'dot-sage' : 'dot-ochre'}`} />
          <span className="num">{ram ? `Boş ${ram.available_gb.toFixed(1)} / ${ram.total_gb.toFixed(0)} GB` : 'Bellek...'}</span>
        </div>
        <div className="telemetry-pill detail-only" title={mlx?.url || ''}>
          <span className={`dot ${mlx?.online ? 'dot-sage' : 'dot-crimson'}`} />
          <span>{mlx?.online ? `MLX-Serve · ${mlx.model_count} model` : 'MLX-Serve kapalı'}</span>
        </div>
        <div className={`telemetry-pill${gpuBusy ? '' : ' detail-only'}`} title={gpuBusy ? gpuBusyLabel : (gpu?.active_job_label || '')}>
          <span className={`dot ${gpuBusy ? (isMlxBusy ? 'dot-amber' : 'dot-crimson') : 'dot-sage'}`} />
          <span>{gpuBusyLabel}</span>
        </div>
        <button className="nav-btn" onClick={onToggleDetail} aria-pressed={detail}
          title="Teknik ayrıntıları göster veya gizle">
          {detail ? 'Sade görünüm' : 'Ayrıntı'}
        </button>
      </div>
    </header>
  );
}
