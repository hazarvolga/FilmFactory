import { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { JobList } from '../components/JobsModal';
import { formatBytes, ProjectCleanupModal } from '../components/ProjectCleanupModal';
import type { JobSummary, ProjectSummary, QueueData, TelemetryData } from '../types';

interface Props {
  projects: ProjectSummary[];
  jobs: JobSummary[];
  telemetry: TelemetryData | null;
  onOpenFilm: (slug: string) => void;
  onNewFilm: () => void;
  onAllProjects: () => void;
  onProjectsChanged: () => Promise<void> | void;
  notify: (msg: string) => void;
}

/** Calm overview: films, what is running, the shoot queue and memory. */
export function PanoPage({ projects, jobs, telemetry, onOpenFilm, onNewFilm, onAllProjects, onProjectsChanged, notify }: Props) {
  const [queue, setQueue] = useState<QueueData | null>(null);
  const [cleanupProject, setCleanupProject] = useState<ProjectSummary | null>(null);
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
          <p className="view-subtitle">Filmleriniz ve şu an çalışan işler.</p>
        </div>
        <div className="actions-row">
          <button className="btn btn-primary" onClick={onNewFilm}>Yeni film</button>
        </div>
      </header>

      <div className="cards-3">
        <section className="panel">
          <div className="panel-title"><span>Çalışan işler</span></div>
          <p className="big-num">{running.length}</p>
          <JobList jobs={running} />
        </section>
        <section className="panel">
          <div className="panel-title"><span>Çekim kuyruğu</span></div>
          <p className="big-num">{waiting} bekliyor</p>
          <p className="hint">{queue ? `Tahmini ${Math.round(queue.pending_minutes)} dk` : 'Kuyruk okunamadı'}</p>
        </section>
        <section className="panel">
          <div className="panel-title"><span>Bellek</span></div>
          <p className="big-num">{ram ? `${ram.available_gb.toFixed(1)} GB boş` : '...'}</p>
          <p className="hint">{ram?.h3_warning || 'Çekim için uygun.'}</p>
        </section>
      </div>

      <section style={{ marginTop: 20 }}>
        <div className="section-head">
          <h2 className="section-title">Filmler</h2>
          <button className="btn btn-ghost btn-sm" onClick={onAllProjects}>Tümü ({projects.length})</button>
        </div>
        {projects.length === 0 ? (
          <div className="panel empty-state">
            <p>Henüz film yok.</p>
            <button className="btn btn-primary" onClick={onNewFilm}>İlk filmi aç</button>
          </div>
        ) : (
          <div className="film-grid">
            {projects.slice(0, 6).map((p) => (
              <FilmCard key={p.slug} project={p} onOpen={() => onOpenFilm(p.slug)} onCleanup={() => setCleanupProject(p)} />
            ))}
          </div>
        )}
      </section>

      {cleanupProject && (
        <ProjectCleanupModal
          project={cleanupProject}
          onClose={() => setCleanupProject(null)}
          onCompleted={onProjectsChanged}
          notify={notify}
        />
      )}
    </div>
  );
}

export function FilmCard({ project: p, onOpen, onCleanup }: { project: ProjectSummary; onOpen: () => void; onCleanup?: () => void }) {
  const blocked = p.brief_gate_error || p.h3_gate_error;
  return (
    <article
      className="film-card"
      role="button"
      tabIndex={0}
      onClick={onOpen}
      onKeyDown={(e) => { if (e.key === 'Enter' && e.target === e.currentTarget) onOpen(); }}
      aria-label={`${p.display_title || p.title || p.slug} filmini aç`}
    >
      <div className="film-card-head">
        <span className="film-card-title">{p.display_title || p.title || p.slug}</span>
        {typeof p.disk_bytes === 'number' && (
          <span className="disk-pill mono" title="Proje klasör boyutu">{formatBytes(p.disk_bytes)}</span>
        )}
      </div>
      <span className="mono hint">{p.slug} · {p.aspect} · {p.fps} fps</span>
      <span className="film-card-stats">
        <span>{p.shot_count} plan</span><span>{p.take_count} take</span><span>{p.selected_takes_count} seçili</span>
      </span>
      <div className="film-card-foot">
        <span className="film-card-stage">Aşama: {p.current_stage || '-'}</span>
        {onCleanup && (
          <button
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={(e) => { e.stopPropagation(); onCleanup(); }}
          >
            Temizle / Sil
          </button>
        )}
      </div>
      {blocked && <span className="hint warn-text">{blocked}</span>}
    </article>
  );
}
