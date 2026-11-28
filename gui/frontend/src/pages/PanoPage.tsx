import { useEffect, useMemo, useState } from 'react';
import { apiFetch } from '../api';
import { JobList } from '../components/JobsModal';
import { formatBytes, ProjectCleanupModal } from '../components/ProjectCleanupModal';
import type { JobSummary, ProjectSummary, QueueData, TelemetryData } from '../types';

export type FilmViewMode = 'cards' | 'table';

export function filterProjects(projects: ProjectSummary[], query: string): ProjectSummary[] {
  const term = query.trim().toLowerCase();
  if (!term) return projects;
  return projects.filter(
    (p) =>
      p.slug.toLowerCase().includes(term) ||
      (p.title || '').toLowerCase().includes(term) ||
      (p.display_title || '').toLowerCase().includes(term) ||
      (p.current_stage || '').toLowerCase().includes(term),
  );
}

export function FilmSearchBox({
  projects,
  value,
  onChange,
  onSelectFilm,
}: {
  projects: ProjectSummary[];
  value: string;
  onChange: (next: string) => void;
  onSelectFilm: (slug: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);

  const matches = useMemo(() => {
    if (!value.trim()) return [];
    return filterProjects(projects, value).slice(0, 8);
  }, [projects, value]);

  useEffect(() => {
    setActiveIdx(0);
  }, [value]);

  const showMenu = open && value.trim().length > 0;

  return (
    <div className="film-search-wrap">
      <input
        className="input-field film-search-input"
        placeholder="Film ara..."
        value={value}
        aria-label="Film ara"
        autoComplete="off"
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 120)}
        onChange={(e) => {
          onChange(e.target.value);
          setOpen(true);
        }}
        onKeyDown={(e) => {
          if (!showMenu || matches.length === 0) return;
          if (e.key === 'ArrowDown') {
            e.preventDefault();
            setActiveIdx((i) => (i + 1) % matches.length);
          } else if (e.key === 'ArrowUp') {
            e.preventDefault();
            setActiveIdx((i) => (i - 1 + matches.length) % matches.length);
          } else if (e.key === 'Enter') {
            e.preventDefault();
            const picked = matches[activeIdx] || matches[0];
            if (picked) {
              setOpen(false);
              onSelectFilm(picked.slug);
            }
          } else if (e.key === 'Escape') {
            setOpen(false);
          }
        }}
      />
      {value && (
        <button
          type="button"
          className="film-search-clear"
          aria-label="Aramayı temizle"
          onMouseDown={(e) => e.preventDefault()}
          onClick={() => onChange('')}
        >
          ×
        </button>
      )}
      {showMenu && (
        <div className="film-autocomplete-menu" role="listbox" aria-label="Film önerileri">
          {matches.length === 0 ? (
            <div className="film-autocomplete-empty">Eşleşen film yok</div>
          ) : (
            matches.map((p, idx) => (
              <button
                key={p.slug}
                type="button"
                role="option"
                aria-selected={idx === activeIdx}
                className={`film-autocomplete-item${idx === activeIdx ? ' is-active' : ''}`}
                onMouseDown={(e) => {
                  e.preventDefault();
                  setOpen(false);
                  onSelectFilm(p.slug);
                }}
              >
                <span className="film-autocomplete-title">{p.display_title || p.title || p.slug}</span>
                <span className="mono hint" style={{ fontSize: 11 }}>
                  {p.slug} · {p.current_stage || '-'}
                </span>
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
}

export function FilmViewToggle({
  mode,
  onChange,
}: {
  mode: FilmViewMode;
  onChange: (next: FilmViewMode) => void;
}) {
  return (
    <div className="view-toggle" role="group" aria-label="Görünüm biçimi">
      <button
        type="button"
        className={`btn btn-sm${mode === 'cards' ? ' btn-primary' : ' btn-ghost'}`}
        aria-pressed={mode === 'cards'}
        onClick={() => onChange('cards')}
      >
        Kartlar
      </button>
      <button
        type="button"
        className={`btn btn-sm${mode === 'table' ? ' btn-primary' : ' btn-ghost'}`}
        aria-pressed={mode === 'table'}
        onClick={() => onChange('table')}
      >
        Tablo
      </button>
    </div>
  );
}

export function FilmTable({
  projects,
  onOpenFilm,
  onCleanup,
}: {
  projects: ProjectSummary[];
  onOpenFilm: (slug: string) => void;
  onCleanup: (project: ProjectSummary) => void;
}) {
  return (
    <div className="panel film-table-wrap">
      <table className="film-table">
        <thead>
          <tr>
            <th>Film Adı</th>
            <th>Slug</th>
            <th>Oran / FPS</th>
            <th>Plan / Take / Seçili</th>
            <th>Aşama</th>
            <th>Boyut</th>
            <th style={{ textAlign: 'right' }}>İşlemler</th>
          </tr>
        </thead>
        <tbody>
          {projects.map((p) => {
            const blocked = p.brief_gate_error || p.h3_gate_error;
            return (
              <tr key={p.slug} className="film-table-row" onClick={() => onOpenFilm(p.slug)}>
                <td>
                  <div className="film-table-name">{p.display_title || p.title || p.slug}</div>
                  {blocked && <div className="hint warn-text" style={{ fontSize: 11 }}>{blocked}</div>}
                </td>
                <td className="mono hint">{p.slug}</td>
                <td className="mono">{p.aspect} · {p.fps} fps</td>
                <td className="mono">
                  {p.shot_count} / {p.take_count} / {p.selected_takes_count}
                </td>
                <td>{p.current_stage || '-'}</td>
                <td className="mono">
                  {typeof p.disk_bytes === 'number' ? formatBytes(p.disk_bytes) : '—'}
                </td>
                <td style={{ textAlign: 'right' }} onClick={(e) => e.stopPropagation()}>
                  <div className="actions-row" style={{ justifyContent: 'flex-end', gap: 6 }}>
                    <button type="button" className="btn btn-sm btn-primary" onClick={() => onOpenFilm(p.slug)}>
                      Aç
                    </button>
                    <button type="button" className="btn btn-sm btn-ghost" onClick={() => onCleanup(p)}>
                      Temizle
                    </button>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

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
  const [q, setQ] = useState('');
  const [viewMode, setViewMode] = useState<FilmViewMode>('cards');

  useEffect(() => {
    apiFetch<QueueData>('/api/queue').then(setQueue).catch(() => setQueue(null));
  }, [jobs.length]);

  const running = jobs.filter((j) => j.status === 'running');
  const waiting = queue?.items.filter((i) => i.durum === 'bekliyor').length ?? 0;
  const ram = telemetry?.ram;

  const shown = useMemo(() => {
    if (q.trim()) return filterProjects(projects, q);
    return projects.slice(0, 8);
  }, [projects, q]);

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
        <div className="section-head" style={{ gap: 10, flexWrap: 'wrap' }}>
          <h2 className="section-title">
            {q.trim() ? `Filmler (${shown.length} sonuç)` : `Son Güncellenen Filmler (${shown.length}/${projects.length})`}
          </h2>
          <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }}>
            <FilmSearchBox projects={projects} value={q} onChange={setQ} onSelectFilm={onOpenFilm} />
            <FilmViewToggle mode={viewMode} onChange={setViewMode} />
            <button className="btn btn-ghost btn-sm" onClick={onAllProjects}>Tümü ({projects.length})</button>
          </div>
        </div>
        {projects.length === 0 ? (
          <div className="panel empty-state">
            <p>Henüz film yok.</p>
            <button className="btn btn-primary" onClick={onNewFilm}>İlk filmi aç</button>
          </div>
        ) : shown.length === 0 ? (
          <div className="panel empty-state">
            <p>Eşleşen film yok.</p>
          </div>
        ) : viewMode === 'table' ? (
          <FilmTable projects={shown} onOpenFilm={onOpenFilm} onCleanup={setCleanupProject} />
        ) : (
          <div className="film-grid">
            {shown.map((p) => (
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
