import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { AutopilotBar } from '../components/AutopilotBar';
import { BesteciView } from '../components/BesteciView';
import { AkisRehberi } from '../components/AkisRehberi';
import { BriefView } from '../components/BriefView';
import { CekimKuyrukView } from '../components/CekimKuyrukView';
import { DailiesView } from '../components/DailiesView';
import { KurguView } from '../components/KurguView';
import { MasterTeslimView } from '../components/MasterTeslimView';
import { SesMiksView } from '../components/SesMiksView';
import { StoryboardView } from '../components/StoryboardView';
import type { AkisHedef } from '../lib/akis';
import { RehberSeridi } from '../components/RehberSeridi';
import { onTablistKeyDown, rovingTabIndex } from '../lib/tabKeys';
import { PILOT_STORAGE_KEY, pilotToggleLabel, readShowPilot } from '../lib/pilotPref';
import { tabInfo } from '../lib/stages';
import { AKIS_YENI_STAGE } from '../hooks/useRoute';
import { varsayilanAkisAsamasi, yazGorunum } from '../lib/akisGorunum';
import { AkisSayfaGorunumu } from './AkisSayfa';
import type { ProjectState, TelemetryData } from '../types';

export const WORKSPACE_TABS = [
  { id: 'brief', label: 'Brief' },
  { id: 'mimari', label: 'Görsel dünya' },
  { id: 'storyboard', label: 'Niyet & Storyboard' },
  { id: 'besteci', label: 'Müzik' },
  { id: 'ses', label: 'Ses & Miks' },
  { id: 'cekim', label: 'Çekim' },
  { id: 'dailies', label: 'Dailies' },
  { id: 'kurgu', label: 'Kurgu' },
  { id: 'master', label: '4K Master' },
  { id: 'lisans', label: 'Lisans' },
];

const SEKME_ADLARI: Record<string, string> = Object.fromEntries(WORKSPACE_TABS.map((t) => [t.id, t.label]));

interface Props {
  slug: string;
  stage: string;
  onStage: (stage: string) => void;
  telemetry: TelemetryData | null;
  notify: (msg: string) => void;
  onJobsChanged: () => void;
  onProjectsChanged: () => void;
  jobDoneTick?: number;
}

/** One film, step by step: one numbered tab strip with a status dot per step; the film strip above it shows the basics. */
export function FilmWorkspace({ slug, stage, onStage, telemetry, notify, onJobsChanged, onProjectsChanged, jobDoneTick = 0 }: Props) {
  const [state, setState] = useState<ProjectState | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [workspaceTick, setWorkspaceTick] = useState(0);
  /** Yalnız pilot çubuğunu yeniler (anlatım/hikâye/motor değişti); sekme içeriğini yeniden yüklemez. */
  const [pilotTick, setPilotTick] = useState(0);
  const [kirli, setKirli] = useState(false);
  const [showPilot, setShowPilot] = useState<boolean>(() => readShowPilot(localStorage));
  const togglePilot = () => {
    setShowPilot((prev) => {
      const next = !prev;
      try { localStorage.setItem(PILOT_STORAGE_KEY, next ? '1' : '0'); } catch { /* ignore */ }
      return next;
    });
  };
  const effectiveTick = jobDoneTick + workspaceTick;
  /** Yönlendirici akıştan gelen derin bağlantı isteği: hedef alt sekme. */
  const [acilis, setAcilis] = useState<{ alt: string; hikaye_sekmesi?: string; n: number } | null>(null);
  const akistanGit = (h: AkisHedef) => {
    setAcilis((o) => ({ alt: h.alt, hikaye_sekmesi: h.hikaye_sekmesi, n: (o?.n ?? 0) + 1 }));
    onStage(h.sekme);
  };

  const pilotChanged = useCallback(() => setPilotTick((t) => t + 1), []);

  const loadState = useCallback(async () => {
    try {
      setState(await apiFetch<ProjectState>(`/api/projects/${slug}/state`));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Proje durumu okunamadi');
    }
  }, [slug, notify]);

  useEffect(() => {
    setState(null);
    loadState();
  }, [loadState]);

  useEffect(() => {
    if (jobDoneTick > 0) loadState();
  }, [jobDoneTick, loadState]);

  const refreshDurum = async () => {
    setRefreshing(true);
    try {
      const res = await apiFetch<{ state: ProjectState }>(`/api/projects/${slug}/durum/refresh`, { method: 'POST' });
      setState(res.state);
      setWorkspaceTick((t) => t + 1);
      onProjectsChanged();
      notify('Durum dosyadan yeniden okundu.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Yenileme hatasi');
    } finally {
      setRefreshing(false);
    }
  };

  const revealRoot = () => apiFetch('/api/system/reveal', {
    method: 'POST', body: JSON.stringify({ slug, rel_path: '.' }),
  }).catch((err: unknown) => notify(err instanceof Error ? err.message : 'Finder acilamadi'));

  const jobStarted = () => onJobsChanged();
  const tabActive = (id: string) => stage === id;

  if (stage === AKIS_YENI_STAGE) {
    return (
      <AkisSayfaGorunumu key={slug} slug={slug} sekmeAdlari={SEKME_ADLARI} notify={notify} refreshTick={effectiveTick}
        onPilotChanged={pilotChanged} onSaved={() => { loadState(); setWorkspaceTick((t) => t + 1); }} onKirli={setKirli}
        onEylemBitti={() => { loadState(); onProjectsChanged(); setWorkspaceTick((t) => t + 1); }}
        isCalisiyor={Boolean(telemetry?.gpu.busy || telemetry?.gpu.active_job_id)}
        projectState={state} telemetry={telemetry} onJobStarted={jobStarted}
        onDurumYenile={refreshDurum} durumYenileniyor={refreshing} onFinderAc={revealRoot}
        pilotGoster={showPilot} onPilotGosterDegis={togglePilot}
        pilot={(git) => (
          <AutopilotBar slug={slug} refreshTick={effectiveTick + pilotTick} onNavigateStage={git} onJobStarted={jobStarted}
            onStateChanged={() => { loadState(); onProjectsChanged(); setWorkspaceTick((t) => t + 1); }} notify={notify} />
        )} />
    );
  }

  return (
    <>
      <main className="workspace">
        {showPilot && (
          <div className="film-strip">
            <div className="film-strip-title">{state?.title || slug}</div>
            <div className="film-strip-meta">
              <span className="mono">{state ? `${state.aspect} · ${state.fps} fps` : '...'}</span>
              <span>Bölge <b className="mono">{state ? state.territory.join(', ') || 'YOK' : '...'}</b></span>
              <span className="detail-only">GPU <b className="mono">{state ? `${state.gpu_hours_total.toFixed(2)} s` : '...'}</b></span>
            </div>
            <div className="film-strip-actions">
              <button className="btn btn-ghost btn-sm" onClick={refreshDurum} disabled={refreshing}
                title="Durum dosyasını (STATE.md) yeniden tara">{refreshing ? '...' : 'Yenile'}</button>
              <button className="btn btn-ghost btn-sm" onClick={revealRoot}>Finder&apos;da aç</button>
            </div>
          </div>
        )}
        <div className="workspace-tabs">
          <div className="tab-strip" role="tablist" aria-label="Film adımları" onKeyDown={onTablistKeyDown}>
            <button role="tab" aria-selected={stage === 'akis'} tabIndex={rovingTabIndex(stage === 'akis', stage === 'akis' || WORKSPACE_TABS.some((t) => tabActive(t.id)), true)} className={`tab-btn tab-akis ${stage === 'akis' ? 'active' : ''}`}
              onClick={() => stage === 'akis' ? undefined : onStage(varsayilanAkisAsamasi())} title="Yönlendirici akış: şimdi ne yapmalıyım?">Akış</button>
            {WORKSPACE_TABS.map((tab, i) => {
              const info = tabInfo(tab.id, state?.gui_stages);
              return (
                <button key={tab.id} role="tab" aria-selected={tabActive(tab.id)}
                  tabIndex={rovingTabIndex(tabActive(tab.id), stage === 'akis' || WORKSPACE_TABS.some((t) => tabActive(t.id)), false)}
                  className={`tab-btn ${tabActive(tab.id) ? 'active' : ''}`} onClick={() => onStage(tab.id)}
                  title={[info.label, info.meta].filter(Boolean).join(': ')}>
                  <span className={`tab-dot st-${info.status}`} aria-hidden="true" />
                  <span className="tab-num">{i + 1}</span>
                  {tab.label}
                  {info.label && <span className="sr-only"> ({info.label})</span>}
                </button>
              );
            })}
          </div>
          <div className="actions-row" style={{ gap: 8 }}>
            {stage === 'akis' && (
              <a className="btn btn-ghost btn-sm" href={`#/film/${encodeURIComponent(slug)}/${AKIS_YENI_STAGE}`} onClick={() => yazGorunum('yeni')}>Yeni görünüm</a>
            )}
            <div className="rec709-badge detail-only">
              <span>Rec.709 (bt709 · tv)</span><span>·</span><span>LOOK=0</span><span>·</span><span>-14 LUFS</span>
            </div>
            <button
              type="button"
              className="btn btn-ghost btn-sm pilot-toggle-btn"
              aria-expanded={showPilot}
              onClick={togglePilot}
              aria-label="Otomatik pilot çubuğu ve uyarılar"
              title={showPilot ? 'Otomatik pilot çubuğunu ve uyarıları gizle (daha geniş çalışma alanı)' : 'Otomatik pilot çubuğunu ve uyarıları göster'}
            >
              {pilotToggleLabel(showPilot)}
            </button>
          </div>
        </div>
        {stage !== 'akis' && <RehberSeridi slug={slug} stage={stage} onGit={akistanGit} onTumAdimlar={() => onStage(varsayilanAkisAsamasi())} notify={notify}
          onOnay={() => { loadState(); onProjectsChanged(); setWorkspaceTick((t) => t + 1); }} refreshTick={effectiveTick + pilotTick} kirli={kirli} />}
        {showPilot && (
          <AutopilotBar
            slug={slug}
            refreshTick={effectiveTick + pilotTick}
            onNavigateStage={onStage}
            onJobStarted={jobStarted}
            onStateChanged={() => { loadState(); onProjectsChanged(); setWorkspaceTick((t) => t + 1); }}
            notify={notify}
          />
        )}
        <div className="view-body" key={slug}>
          {stage === 'akis' && <AkisRehberi slug={slug} onGit={akistanGit} refreshTick={effectiveTick} />}
          {(stage === 'brief' || stage === 'mimari') && (
            <BriefView slug={slug} mode={stage} refreshTick={effectiveTick} onMode={(m) => onStage(m)} acilis={acilis}
              onPilotChanged={pilotChanged} onKirli={setKirli}
              onSaved={() => { loadState(); setWorkspaceTick((t) => t + 1); }} notify={notify} />
          )}
          {stage === 'storyboard' && <StoryboardView slug={slug} refreshTick={effectiveTick} notify={notify} onJobStarted={jobStarted} />}
          {stage === 'besteci' && <BesteciView slug={slug} refreshTick={effectiveTick} notify={notify} onJobStarted={jobStarted} />}
          {stage === 'ses' && <SesMiksView slug={slug} refreshTick={effectiveTick} notify={notify} onJobStarted={jobStarted} />}
          {stage === 'cekim' && (
            <CekimKuyrukView slug={slug} refreshTick={effectiveTick} projectState={state} telemetry={telemetry} notify={notify} onJobStarted={jobStarted} />
          )}
          {stage === 'dailies' && <DailiesView slug={slug} refreshTick={effectiveTick} aspect={state?.aspect} notify={notify} />}
          {stage === 'kurgu' && <KurguView slug={slug} refreshTick={effectiveTick} notify={notify} onJobStarted={jobStarted} />}
          {stage === 'master' && <MasterTeslimView slug={slug} mode="master" refreshTick={effectiveTick} notify={notify} onJobStarted={jobStarted} />}
          {stage === 'lisans' && <MasterTeslimView slug={slug} mode="lisans" refreshTick={effectiveTick} notify={notify} onJobStarted={jobStarted} />}
          {stage !== 'akis' && !WORKSPACE_TABS.some((t) => t.id === stage) && (
            <p className="hint">Bu adim icin ekran yok: {stage}</p>
          )}
        </div>
      </main>
    </>
  );
}
