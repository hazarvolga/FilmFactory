import { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch } from '../api';
import { AutopilotBar } from '../components/AutopilotBar';
import { PILOT_STORAGE_KEY, readShowPilot } from '../lib/pilotPref';
import { AkisSayfaGorunumu } from './AkisSayfa';
import type { ProjectState, TelemetryData } from '../types';

interface Props {
  slug: string;
  /** Rotanın aşama parçası: akış sayfasında seçili adımın adresi (şema: AkisSayfa/adresHedefi.ts). */
  stage: string;
  /** Adres yazımı; `yerine`: geçmişe kayıt eklemeden (yönlendirme). */
  onStage: (stage: string, yerine: boolean) => void;
  telemetry: TelemetryData | null;
  notify: (msg: string) => void;
  onJobsChanged: () => void;
  onProjectsChanged: () => void;
  jobDoneTick?: number;
}

/** Pilot çubuğu göster/gizle tercihi (yalnız bu tarayıcıda). */
function usePilotTercihi(): [boolean, () => void] {
  const [goster, setGoster] = useState<boolean>(() => readShowPilot(localStorage));
  const degistir = () => {
    setGoster((prev) => {
      const next = !prev;
      try { localStorage.setItem(PILOT_STORAGE_KEY, next ? '1' : '0'); } catch { /* ignore */ }
      return next;
    });
  };
  return [goster, degistir];
}

/** Proje durumu: açılışta ve iş bitince okunur; "Yenile" STATE.md'yi yeniden tarar. */
function useFilmDurumu(slug: string, notify: (msg: string) => void, onProjectsChanged: () => void, jobDoneTick: number) {
  const [state, setState] = useState<ProjectState | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [workspaceTick, setWorkspaceTick] = useState(0);
  const tikle = useCallback(() => setWorkspaceTick((t) => t + 1), []);

  // A→B hızlı film geçişinde A'nın geç gelen yanıtı B'nin durumunu ezmesin: yalnız en son isteğin yanıtı uygulanır.
  const guncelSlug = useRef(slug);
  guncelSlug.current = slug;
  const sira = useRef(0);
  const loadState = useCallback(async () => {
    const n = ++sira.current;
    try {
      const st = await apiFetch<ProjectState>(`/api/projects/${slug}/state`);
      if (n === sira.current && guncelSlug.current === slug) setState(st);
    } catch (err: unknown) {
      if (n === sira.current && guncelSlug.current === slug) notify(err instanceof Error ? err.message : 'Proje durumu okunamadı');
    }
  }, [slug, notify]);

  useEffect(() => { setState(null); loadState(); }, [loadState]);
  useEffect(() => { if (jobDoneTick > 0) loadState(); }, [jobDoneTick, loadState]);

  const refreshDurum = async () => {
    setRefreshing(true);
    try {
      const istekSlug = slug;
      const n = ++sira.current;
      const res = await apiFetch<{ state: ProjectState }>(`/api/projects/${istekSlug}/durum/refresh`, { method: 'POST' });
      if (n !== sira.current || guncelSlug.current !== istekSlug) return;
      setState(res.state);
      tikle();
      onProjectsChanged();
      notify('Durum dosyadan yeniden okundu.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Yenileme hatası');
    } finally {
      setRefreshing(false);
    }
  };
  return { state, refreshing, refreshDurum, loadState, tikle, workspaceTick };
}

/** Bir filmin tek ekranı: akış sayfasını barındırır; proje durumu, pilot tercihi, iş tikleri ve yenileme burada tutulur. */
export function FilmWorkspace({ slug, stage, onStage, telemetry, notify, onJobsChanged, onProjectsChanged, jobDoneTick = 0 }: Props) {
  const { state, refreshing, refreshDurum, loadState, tikle, workspaceTick } = useFilmDurumu(slug, notify, onProjectsChanged, jobDoneTick);
  /** Yalnız pilot çubuğunu yeniler (anlatım/hikâye/motor değişti); adım içeriğini yeniden yüklemez. */
  const [pilotTick, setPilotTick] = useState(0);
  const pilotChanged = useCallback(() => setPilotTick((t) => t + 1), []);
  const [showPilot, togglePilot] = usePilotTercihi();
  const effectiveTick = jobDoneTick + workspaceTick;

  const revealRoot = () => apiFetch('/api/system/reveal', {
    method: 'POST', body: JSON.stringify({ slug, rel_path: '.' }),
  }).catch((err: unknown) => notify(err instanceof Error ? err.message : 'Finder açılamadı'));

  const durumDegisti = () => { loadState(); onProjectsChanged(); tikle(); };

  return (
    <AkisSayfaGorunumu key={slug} slug={slug} adres={stage} onAdres={onStage} notify={notify} refreshTick={effectiveTick}
      onPilotChanged={pilotChanged} onSaved={() => { loadState(); tikle(); }}
      onEylemBitti={durumDegisti} isCalisiyor={Boolean(telemetry?.gpu.busy || telemetry?.gpu.active_job_id)}
      projectState={state} telemetry={telemetry} onJobStarted={onJobsChanged}
      onDurumYenile={refreshDurum} durumYenileniyor={refreshing} onDurumOku={loadState} onFinderAc={revealRoot}
      pilotGoster={showPilot} onPilotGosterDegis={togglePilot}
      pilot={(git) => (
        <AutopilotBar slug={slug} refreshTick={effectiveTick + pilotTick} onNavigateStage={git} onJobStarted={onJobsChanged}
          onStateChanged={durumDegisti} notify={notify} />
      )} />
  );
}
