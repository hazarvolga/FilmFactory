import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../../api';
import { ShotDetail } from '../../../components/ShotDetail';
import type { IntentOverview, StoryboardData } from '../../../types';

interface Props {
  slug: string;
  planId: string;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
  onKapat: () => void;
}

interface Yuk { storyboard: StoryboardData | null; intent: IntentOverview | null; hata: string | null }

/**
 * Çekmecede plan ayrıntısı: `ShotDetail`'in kendi çekmece kipi (`inline={false}`) Storyboard'daki gibi bağlanır;
 * böylece niyet, kamera, bitiş karesi, an işareti, motor ve Blender düğmeleri her adımdan erişilir.
 */
export function PlanDuzenle({ slug, planId, notify, onJobStarted, onKapat }: Props) {
  const [yuk, setYuk] = useState<Yuk>({ storyboard: null, intent: null, hata: null });
  const s = encodeURIComponent(slug);

  const loadStoryboard = useCallback(async () => {
    try {
      const sb = await apiFetch<StoryboardData>(`/api/projects/${s}/storyboard`);
      setYuk((y) => ({ ...y, storyboard: sb }));
    } catch (e: unknown) {
      setYuk((y) => ({ ...y, hata: e instanceof Error ? e.message : String(e) }));
    }
  }, [s]);

  const loadIntent = useCallback(async () => {
    try {
      const io = await apiFetch<IntentOverview>(`/api/projects/${s}/intent`);
      setYuk((y) => ({ ...y, intent: io }));
    } catch {
      // Niyet okunamazsa ShotDetail "Niyet bilgisi okunuyor..." gösterir; düzenleme yine açılır.
    }
  }, [s]);

  useEffect(() => { void loadStoryboard(); void loadIntent(); }, [loadStoryboard, loadIntent]);

  if (yuk.hata) return <p className="akis-uk-hata" role="alert">Plan ayrıntısı yüklenemedi: {yuk.hata}</p>;
  if (!yuk.storyboard) return <p role="status">Yükleniyor…</p>;
  const shot = (Array.isArray(yuk.storyboard.shots) ? yuk.storyboard.shots : []).find((x) => x.id === planId);
  if (!shot) return <p className="akis-not">Bu plan artık plan listesinde yok</p>;
  const intent = (yuk.intent?.shots ?? []).find((x) => x.id === planId) ?? null;
  return (
    <ShotDetail
      slug={slug}
      shot={shot}
      intent={intent}
      continuityOptions={yuk.storyboard.continuity_options}
      ratioClass={yuk.storyboard.aspect === '21:9' ? 'ratio-21x9' : 'ratio-16x9'}
      inline={false}
      notify={notify}
      onIntent={(o) => { setYuk((y) => ({ ...y, intent: o })); void loadStoryboard(); }}
      onStoryboard={(sb) => setYuk((y) => ({ ...y, storyboard: sb }))}
      reload={() => { void loadStoryboard(); void loadIntent(); }}
      onClose={onKapat}
      onJobStarted={onJobStarted}
    />
  );
}
