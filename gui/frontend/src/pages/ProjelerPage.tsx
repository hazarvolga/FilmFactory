import { useMemo, useState } from 'react';
import { ProjectCleanupModal } from '../components/ProjectCleanupModal';
import { SayfaKabugu } from '../components/SayfaKabugu';
import type { ProjectSummary } from '../types';
import {
  FilmCard,
  FilmSearchBox,
  FilmTable,
  FilmViewToggle,
  filterProjects,
  type FilmViewMode,
} from './PanoPage';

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
  const [viewMode, setViewMode] = useState<FilmViewMode>('cards');
  const [cleanupProject, setCleanupProject] = useState<ProjectSummary | null>(null);

  const shown = useMemo(() => filterProjects(projects, q), [projects, q]);

  return (
    <SayfaKabugu
      baslik="Projeler"
      aciklama={q.trim() ? `${shown.length} / ${projects.length} film` : `${projects.length} film klasörü`}
      eylemStili={{ gap: 8, flexWrap: 'wrap' }}
      eylemler={
        <>
          <FilmSearchBox projects={projects} value={q} onChange={setQ} onSelectFilm={onOpenFilm} />
          <FilmViewToggle mode={viewMode} onChange={setViewMode} />
          <button className="btn btn-primary" onClick={onNewFilm}>Yeni film</button>
        </>
      }
    >
      {shown.length === 0 ? (
        <p className="hint">Eşleşen film yok.</p>
      ) : viewMode === 'table' ? (
        <FilmTable projects={shown} onOpenFilm={onOpenFilm} onCleanup={setCleanupProject} />
      ) : (
        <div className="film-grid">
          {shown.map((p) => (
            <FilmCard key={p.slug} project={p} onOpen={() => onOpenFilm(p.slug)} onCleanup={() => setCleanupProject(p)} />
          ))}
        </div>
      )}
      {cleanupProject && (
        <ProjectCleanupModal
          project={cleanupProject}
          onClose={() => setCleanupProject(null)}
          onCompleted={onProjectsChanged}
          notify={notify}
        />
      )}
    </SayfaKabugu>
  );
}
