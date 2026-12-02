import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from './api';
import { JobsModal } from './components/JobsModal';
import { NewFilmModal } from './components/NewFilmModal';
import { TopBar } from './components/TopBar';
import { AKIS_VARSAYILAN, useRoute } from './hooks/useRoute';
import { okuTema, yazTema, type Tema } from './lib/tema';
import { KurulumPage } from './pages/KurulumPage';
import { PanoPage } from './pages/PanoPage';
import { ProjelerPage } from './pages/ProjelerPage';
import type { JobSummary, ProjectSummary, TelemetryData } from './types';

const FilmWorkspace = lazy(() => import('./pages/FilmWorkspace').then((m) => ({ default: m.FilmWorkspace })));
const AffeXFILMIntro = lazy(() => import('./components/AffeXFILMIntro'));

const SCANNED_KEY = 'ff.kurulum.goruldu';
const DETAIL_KEY = 'ff.ayrinti';
const INTRO_SEEN_KEY = 'ff.intro.seen';
const JOB_POLL_MS = 5000;

function shouldShowIntro(): boolean {
  try {
    if (typeof WebGLRenderingContext === 'undefined') return false;
    if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return false;
    return window.sessionStorage.getItem(INTRO_SEEN_KEY) !== '1';
  } catch {
    return false;
  }
}

function readFlag(key: string): boolean {
  try {
    return window.localStorage.getItem(key) === '1';
  } catch {
    return false;
  }
}

function writeFlag(key: string, value: boolean): void {
  try {
    window.localStorage.setItem(key, value ? '1' : '0');
  } catch {
    // private mode: the setting lives for this visit only
  }
}

export default function App() {
  const [route, go] = useRoute();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [telemetry, setTelemetry] = useState<TelemetryData | null>(null);
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [detail, setDetail] = useState(() => readFlag(DETAIL_KEY));
  const [tema, setTema] = useState<Tema>(() => okuTema());
  const [jobsOpen, setJobsOpen] = useState(false);
  const [newFilmOpen, setNewFilmOpen] = useState(false);
  const [introOpen, setIntroOpen] = useState(() => shouldShowIntro());
  const closeIntro = useCallback(() => {
    try { window.sessionStorage.setItem(INTRO_SEEN_KEY, '1'); } catch { /* ignore */ }
    setIntroOpen(false);
  }, []);
  const [jobDoneTick, setJobDoneTick] = useState(0);
  const prevRunningIds = useRef<Set<string>>(new Set());
  const [toasts, setToasts] = useState<{ id: number; text: string }[]>([]);

  // Portal ile document.body altına giden açılır listeler (Select) .app-shell
  // dışında kalır; tema sınıfı body'ye de konur ki tema.css onlara da uysun.
  useEffect(() => {
    document.body.classList.toggle('tema-yeni', tema === 'yeni');
    return () => document.body.classList.remove('tema-yeni');
  }, [tema]);

  const notify = useCallback((text: string) => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev.slice(-3), { id, text }]);
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4200);
  }, []);

  const loadProjects = useCallback(async () => {
    try {
      setProjects((await apiFetch<{ projects: ProjectSummary[] }>('/api/projects')).projects);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Projeler yuklenemedi');
    }
  }, [notify]);

  const loadJobs = useCallback(async () => {
    try {
      const next = (await apiFetch<{ jobs: JobSummary[] }>('/api/jobs')).jobs;
      setJobs(next);
      const runningNow = new Set(next.filter((j) => j.status === 'running').map((j) => j.job_id));
      const anyFinished = [...prevRunningIds.current].some((id) => !runningNow.has(id));
      prevRunningIds.current = runningNow;
      if (anyFinished) {
        setJobDoneTick((t) => t + 1);
        loadProjects();
      }
    } catch {
      // transient: the next poll retries
    }
  }, [loadProjects]);

  useEffect(() => {
    loadProjects();
    loadJobs();
    apiFetch<TelemetryData>('/api/system/telemetry').then(setTelemetry).catch(() => undefined);
    const es = new EventSource('/api/system/telemetry/stream');
    es.addEventListener('telemetry', (ev) => {
      try {
        setTelemetry(JSON.parse((ev as MessageEvent).data));
      } catch {
        // malformed sample: keep the previous one
      }
    });
    const timer = setInterval(loadJobs, JOB_POLL_MS);
    return () => {
      es.close();
      clearInterval(timer);
    };
  }, [loadProjects, loadJobs]);

  useEffect(() => {
    if (!window.location.hash && !readFlag(SCANNED_KEY)) go({ page: 'kurulum' });
  }, [go]);

  const toggleDetail = () => {
    setDetail((d) => {
      writeFlag(DETAIL_KEY, !d);
      return !d;
    });
  };
  const degistirTema = (t: Tema) => {
    yazTema(t);
    setTema(t);
  };
  const openFilm = (slug: string) => go({ page: 'film', slug, stage: AKIS_VARSAYILAN });

  return (
    <div className={`app-shell ${detail ? 'detail' : 'calm'} page-${route.page}${tema === 'yeni' ? ' tema-yeni' : ''}`}>
      <TopBar route={route} projects={projects} telemetry={telemetry} jobs={jobs} detail={detail}
        onToggleDetail={toggleDetail} onNavigate={go} onOpenJobs={() => { loadJobs(); setJobsOpen(true); }} />

      {route.page === 'film' ? (
        <Suspense fallback={<main className="page-body"><p className="muted">Film çalışma alanı yükleniyor...</p></main>}>
          <FilmWorkspace slug={route.slug} stage={route.stage}
            onStage={(stage, yerine) => go({ page: 'film', slug: route.slug, stage }, { yerine })}
            telemetry={telemetry} notify={notify} onJobsChanged={loadJobs} onProjectsChanged={loadProjects}
            jobDoneTick={jobDoneTick} />
        </Suspense>
      ) : (
        <main className="page-body">
          {route.page === 'kurulum' && (
            <KurulumPage telemetry={telemetry} notify={notify} tema={tema} onTema={degistirTema}
              onDone={() => { writeFlag(SCANNED_KEY, true); go({ page: 'pano' }); }} />
          )}
          {route.page === 'pano' && (
            <PanoPage projects={projects} jobs={jobs} telemetry={telemetry} onOpenFilm={openFilm}
              onNewFilm={() => setNewFilmOpen(true)} onAllProjects={() => go({ page: 'projeler' })}
              onProjectsChanged={loadProjects} notify={notify} />
          )}
          {route.page === 'projeler' && (
            <ProjelerPage projects={projects} onOpenFilm={openFilm} onNewFilm={() => setNewFilmOpen(true)}
              onProjectsChanged={loadProjects} notify={notify} />
          )}
        </main>
      )}

      {jobsOpen && <JobsModal jobs={jobs} onClose={() => setJobsOpen(false)} onRefresh={loadJobs} />}
      {newFilmOpen && (
        <NewFilmModal notify={notify} onClose={() => setNewFilmOpen(false)}
          onCreated={async (slug) => { setNewFilmOpen(false); await loadProjects(); openFilm(slug); }} />
      )}

      {introOpen && (
        <Suspense fallback={null}>
          <AffeXFILMIntro onDone={closeIntro} />
        </Suspense>
      )}
      <div className="toast-stack" role="status" aria-live="polite">
        {toasts.map((t) => <div key={t.id} className="toast">{t.text}</div>)}
      </div>
    </div>
  );
}
