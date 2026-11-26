import { useState } from 'react';
import type { ProjectSummary } from '../types';
import { FilmCard } from './PanoPage';

interface Props {
  projects: ProjectSummary[];
  onOpenFilm: (slug: string) => void;
  onNewFilm: () => void;
}

/** Every film folder, searchable; opening one goes to its step-by-step workspace. */
export function ProjelerPage({ projects, onOpenFilm, onNewFilm }: Props) {
  const [q, setQ] = useState('');
  const term = q.trim().toLowerCase();
  const shown = projects.filter((p) => !term || p.slug.includes(term) || (p.title || '').toLowerCase().includes(term));
  return (
    <div className="page">
      <header className="view-header">
        <div>
          <h1 className="view-title">Projeler</h1>
          <p className="view-subtitle">{projects.length} film klasoru</p>
        </div>
        <div className="actions-row">
          <input className="input-field" placeholder="Ara" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Film ara" />
          <button className="btn btn-primary" onClick={onNewFilm}>Yeni film</button>
        </div>
      </header>
      <div className="film-grid">
        {shown.map((p) => <FilmCard key={p.slug} project={p} onOpen={() => onOpenFilm(p.slug)} />)}
      </div>
      {shown.length === 0 && <p className="hint">Eslesen film yok.</p>}
    </div>
  );
}
