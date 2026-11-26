import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import type { DailiesData } from '../types';

interface Props {
  slug: string;
  aspect?: string;
  notify: (msg: string) => void;
}

export function DailiesView({ slug, aspect, notify }: Props) {
  const [data, setData] = useState<DailiesData | null>(null);
  // One <video> at a time: 39 simultaneous players choke the browser (ERR_ABORTED), so takes show their contact sheet first.
  const [playing, setPlaying] = useState<string | null>(null);
  const ratioClass = aspect === '21:9' ? 'ratio-21x9' : 'ratio-16x9';

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<DailiesData>(`/api/projects/${slug}/dailies`);
      setData(res);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Dailies yuklenemedi');
    }
  }, [slug, notify]);

  useEffect(() => {
    load();
  }, [load]);

  const handleVote = async (takeId: string, karar: 'SECILDI' | 'YEDEK' | 'RED') => {
    try {
      const res = await apiFetch<{ dailies: DailiesData }>(`/api/projects/${slug}/dailies/${takeId}/vote`, {
        method: 'PATCH',
        body: JSON.stringify({ karar }),
      });
      setData(res.dailies);
      notify(`${takeId} -> ${karar}`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Oy kaydedilemedi');
    }
  };

  const handleReveal = async (relPath: string) => {
    await apiFetch('/api/system/reveal', {
      method: 'POST',
      body: JSON.stringify({ slug, rel_path: relPath }),
    });
  };

  const groupsWithTakes = (data?.groups || []).filter((g) => g.takes.length > 0);

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="view-title">Dailies ve Yonetmen Secimi ({data?.total_takes || 0} Take)</h1>
          <p className="view-subtitle">
            Cekilen klipleri, 8 kareli paftalari ve otomatik kalite olcumlerini inceleyip SECILDI / YEDEK / RED isaretleyin.
          </p>
        </div>
      </div>

      {groupsWithTakes.length === 0 ? (
        <div className="panel">
          <strong>Henuz take-log.csv kaydi yok.</strong>
          <p className="view-subtitle" style={{ marginTop: 6 }}>
            MiniMax H3 cekimi tamamlandiginda tum take&apos;ler ve kontakt paftalari burada listelenir.
          </p>
        </div>
      ) : (
        groupsWithTakes.map((group) => (
          <div key={group.shot_id} className="panel">
            <div className="panel-title">
              <span>
                {group.shot_id} · {group.purpose}
              </span>
              <span className="mono" style={{ fontSize: 11.5, color: 'var(--amber)' }}>
                Secili: {group.selected_take || 'Yok'}
              </span>
            </div>

            <div className="storyboard-grid">
              {group.takes.map((t) => (
                <div key={t.take} className={`shot-card ${t.karar === 'SECILDI' ? 'take-selected' : ''}`}>
                  <div className={`shot-frame-wrap dailies-frame ${ratioClass}`}>
                    {playing === t.take && t.mp4_rel ? (
                      <video controls autoPlay preload="auto" src={mediaUrl(slug, t.mp4_rel)} />
                    ) : (
                      <>
                        {t.sheet_rel && <img src={mediaUrl(slug, t.sheet_rel)} alt={`${t.take} kontakt paftası`} loading="lazy" />}
                        {t.mp4_rel && (
                          <button className="play-btn" aria-label={`${t.take} oynat`} onClick={() => setPlaying(t.take)}>
                            ▶ Oynat
                          </button>
                        )}
                      </>
                    )}
                  </div>
                  <div className="shot-body">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                      <strong className="mono" style={{ fontSize: 11 }}>{t.take}</strong>
                      <span className={`gate-chip ${t.karar === 'SECILDI' ? 'gate-done' : t.karar === 'RED' ? 'gate-skip' : 'gate-wait'}`}>
                        {t.karar || 'KARARSIZ'}
                      </span>
                    </div>
                    <div className="metric-pills">
                      <span className="metric-pill">Katman <strong>{t.katman}</strong></span>
                      <span className="metric-pill">Kapi <strong>{t.kapi}</strong></span>
                      <span className="metric-pill">Gurultu <strong>{t.gurultu}</strong></span>
                      <span className="metric-pill">Akis <strong>{t.orta_akis}</strong></span>
                    </div>
                    <div className="shot-foot">
                      <div className="actions-row" style={{ gap: 5 }}>
                        <button className={`btn btn-sm btn-primary vote ${t.karar === 'SECILDI' ? 'on' : ''}`} aria-pressed={t.karar === 'SECILDI'} onClick={() => handleVote(t.take, 'SECILDI')}>SECILDI</button>
                        <button className={`btn btn-sm vote ${t.karar === 'YEDEK' ? 'on' : ''}`} aria-pressed={t.karar === 'YEDEK'} onClick={() => handleVote(t.take, 'YEDEK')}>YEDEK</button>
                        <button className={`btn btn-sm btn-danger vote ${t.karar === 'RED' ? 'on' : ''}`} aria-pressed={t.karar === 'RED'} onClick={() => handleVote(t.take, 'RED')}>RED</button>
                      </div>
                      {t.mp4_rel && (
                        <button className="btn btn-ghost btn-sm" onClick={() => handleReveal(t.mp4_rel!)}>
                          Finder
                        </button>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))
      )}
    </div>
  );
}
