import { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { JobList } from '../components/JobsModal';
import type { JobSummary, ProjectSummary, QueueData, TelemetryData } from '../types';

interface Props {
  projects: ProjectSummary[];
  jobs: JobSummary[];
  telemetry: TelemetryData | null;
  onOpenFilm: (slug: string) => void;
  onNewFilm: () => void;
  onAllProjects: () => void;
}

/** Calm overview: films, what is running, the shoot queue and memory. */
export function PanoPage({ projects, jobs, telemetry, onOpenFilm, onNewFilm, onAllProjects }: Props) {
  const [queue, setQueue] = useState<QueueData | null>(null);
  useEffect(() => {
    apiFetch<QueueData>('/api/queue').then(setQueue).catch(() => setQueue(null));
  }, [jobs.length]);
  const running = jobs.filter((j) => j.status === 'running');
  const waiting = queue?.items.filter((i) => i.durum === 'bekliyor').length ?? 0;
  const ram = telemetry?.ram;

  return (
    <div className="page">
      <header className="view-header">
        <div>
          <h1 className="view-title">Pano</h1>
          <p className="view-subtitle">Filmleriniz ve su an calisan isler.</p>
        </div>
        <div className="actions-row">
          <button className="btn btn-primary" onClick={onNewFilm}>Yeni film</button>
        </div>
      </header>

      <div className="cards-3">
        <section className="panel">
          <div className="panel-title"><span>Calisan isler</span></div>
          <p className="big-num">{running.length}</p>
          <JobList jobs={running} />
        </section>
        <section className="panel">
          <div className="panel-title"><span>Cekim kuyrugu</span></div>
          <p className="big-num">{waiting} bekliyor</p>
          <p className="hint">{queue ? `Tahmini ${Math.round(queue.pending_minutes)} dk` : 'Kuyruk okunamadi'}</p>
        </section>
        <section className="panel">
          <div className="panel-title"><span>Bellek</span></div>
          <p className="big-num">{ram ? `${ram.available_gb.toFixed(1)} GB bos` : '...'}</p>
          <p className="hint">{ram?.h3_warning || 'Cekim icin uygun.'}</p>
        </section>
      </div>

      <section style={{ marginTop: 20 }}>
        <div className="section-head">
          <h2 className="section-title">Filmler</h2>
          <button className="btn btn-ghost btn-sm" onClick={onAllProjects}>Tumu ({projects.length})</button>
        </div>
        {projects.length === 0 ? (
          <div className="panel empty-state">
            <p>Henuz film yok.</p>
            <button className="btn btn-primary" onClick={onNewFilm}>Ilk filmi ac</button>
          </div>
        ) : (
          <div className="film-grid">
            {projects.slice(0, 6).map((p) => <FilmCard key={p.slug} project={p} onOpen={() => onOpenFilm(p.slug)} />)}
          </div>
        )}
      </section>
    </div>
  );
}

export function FilmCard({ project: p, onOpen }: { project: ProjectSummary; onOpen: () => void }) {
  const blocked = p.brief_gate_error || p.h3_gate_error;
  return (
    <button className="film-card" onClick={onOpen} aria-label={`${p.title || p.slug} filmini ac`}>
      <span className="film-card-title">{p.title || p.slug}</span>
      <span className="mono hint">{p.slug} · {p.aspect} · {p.fps} fps</span>
      <span className="film-card-stats">
        <span>{p.shot_count} plan</span><span>{p.take_count} take</span><span>{p.selected_takes_count} secili</span>
      </span>
      <span className="film-card-stage">Asama: {p.current_stage || '-'}</span>
      {blocked && <span className="hint warn-text">{blocked}</span>}
    </button>
  );
}
