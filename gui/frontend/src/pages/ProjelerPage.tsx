import { useState } from 'react';
import { ProjectCleanupModal } from '../components/ProjectCleanupModal';
import type { ProjectSummary } from '../types';
import { FilmCard } from './PanoPage';

interface Props {
  projects: ProjectSummary[];
  onOpenFilm: (slug: string) => void;
  onNewFilm: () => void;
  onProjectsChanged: () => Promise<void> | void;
  notify: (msg: string) => void;
}

/** Every film folder, searchable; opening one goes to its step-by-step workspace. */
export function ProjelerPage({ projects, onOpenFilm, onNewFilm, onProjectsChanged, notify }: Props) {
  const [q, setQ] = useState('');
  const [cleanupProject, setCleanupProject] = useState<ProjectSummary | null>(null);
  const term = q.trim().toLowerCase();
  const shown = projects.filter((p) => !term || p.slug.includes(term) || (p.title || '').toLowerCase().includes(term));
  return (
    <div className="page">
      <header className="view-header">
        <div>
          <h1 className="view-title">Projeler</h1>
          <p className="view-subtitle">{projects.length} film klasörü</p>
        </div>
        <div className="actions-row">
          <input className="input-field" placeholder="Ara" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Film ara" />
          <button className="btn btn-primary" onClick={onNewFilm}>Yeni film</button>
        </div>
      </header>
      <div className="film-grid">
        {shown.map((p) => (
          <FilmCard key={p.slug} project={p} onOpen={() => onOpenFilm(p.slug)} onCleanup={() => setCleanupProject(p)} />
        ))}
      </div>
      {shown.length === 0 && <p className="hint">Eşleşen film yok.</p>}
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
