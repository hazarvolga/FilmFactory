import { useCallback, useEffect, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import type { DailiesData } from '../types';
import { TakeSplitTools } from './actions/TakeSplitTools';
import { RecoveryPanel } from './RecoveryPanel';
import { YuklemeSeridi } from './YuklemeSeridi';
import { ViewTitle } from './ViewTitle';

interface Props {
  slug: string;
  refreshTick?: number;
  aspect?: string;
  notify: (msg: string) => void;
}

const HARICI_KAYNAKLAR = [
  { deger: 'higgsfield', ad: 'Higgsfield' },
  { deger: 'flow', ad: 'Google Flow' },
  { deger: 'kling', ad: 'Kling' },
  { deger: 'harici', ad: 'Harici .mp4' },
] as const;

export function DailiesView({ slug, refreshTick = 0, aspect, notify }: Props) {
  const [data, setData] = useState<DailiesData | null>(null);
  const [yukHata, setYukHata] = useState<string | null>(null);
  // One <video> at a time: 39 simultaneous players choke the browser (ERR_ABORTED), so takes show their contact sheet first.
  const [playing, setPlaying] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [watched, setWatched] = useState<Set<string>>(new Set());
  const [uploadShot, setUploadShot] = useState('');
  const [uploadSource, setUploadSource] = useState('higgsfield');
  const ratioClass = aspect === '21:9' ? 'ratio-21x9' : 'ratio-16x9';

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<DailiesData>(`/api/projects/${slug}/dailies`);
      setData(res);
      setYukHata(null);
    } catch (err: unknown) {
      const ileti = err instanceof Error ? err.message : 'Dailies yüklenemedi';
      setYukHata(ileti);
      notify(ileti);
    }
  }, [slug, notify]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const handleVote = async (takeId: string, karar: 'SECILDI' | 'YEDEK' | 'RED', kapi?: string) => {
    let not_: string | undefined;
    if (karar === 'SECILDI' && (kapi || '').toUpperCase() === 'RED') {
      const reason = window.prompt(
        'Bu take kalite kapısından RED almış. Kurgu kapısını açmak için kısa onay gerekçenizi yazın:',
        'Görsel olarak kabul edilebilir',
      );
      if (reason === null || !reason.trim()) {
        notify('RED kapılı take için gerekçe girilmedi; seçim iptal edildi.');
        return;
      }
      not_ = reason.trim();
    }
    try {
      const res = await apiFetch<{ dailies: DailiesData }>(`/api/projects/${slug}/dailies/${encodeURIComponent(takeId)}/vote`, {
        method: 'PATCH',
        body: JSON.stringify(not_ ? { karar, not_ } : { karar }),
      });
      setData(res.dailies);
      notify(`${takeId} -> ${karar}`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Oy kaydedilemedi');
    }
  };

  const handleRecommend = async () => {
    setBusy(true);
    try {
      const res = await apiFetch<{ selected_count: number; dailies: DailiesData }>(
        `/api/projects/${slug}/dailies/recommend`,
        { method: 'POST', body: JSON.stringify({ force: false }) },
      );
      setData(res.dailies);
      notify(
        res.selected_count > 0
          ? `${res.selected_count} plan için en yüksek puanlı take otomatik seçildi.`
          : 'Tüm planlarda zaten seçili take var.',
      );
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Otomatik öneri başarısız');
    } finally {
      setBusy(false);
    }
  };

  const handleDeleteTake = async (takeId: string, karar: string) => {
    const msg = karar === 'SECILDI'
      ? "Bu take SECILDI olarak işaretli. Çöp Sepeti'ne taşınsın mı?"
      : `${takeId} Çöp Sepeti'ne taşınsın mı?`;
    if (!window.confirm(msg)) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ dailies: DailiesData }>(`/api/projects/${slug}/dailies/${encodeURIComponent(takeId)}`, {
        method: 'DELETE',
      });
      if (playing === takeId) setPlaying(null);
      setData(res.dailies);
      notify(`${takeId} Çöp Sepeti'ne taşındı.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Take silinemedi');
    } finally {
      setBusy(false);
    }
  };

  const handlePurgeRejected = async (count: number) => {
    if (count === 0) return;
    if (!window.confirm(`RED edilen ${count} take Çöp Sepeti'ne taşınsın mı?`)) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ purged_count: number; dailies: DailiesData }>(
        `/api/projects/${slug}/dailies/purge-rejected`,
        { method: 'POST' },
      );
      setPlaying(null);
      setData(res.dailies);
      notify(`${res.purged_count} RED take Çöp Sepeti'ne taşındı.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'RED take\'ler temizlenemedi');
    } finally {
      setBusy(false);
    }
  };

  const handleWatched = async (takeId: string) => {
    try {
      const res = await apiFetch<{ dailies: DailiesData }>(`/api/projects/${slug}/takes/${encodeURIComponent(takeId)}/watched`, { method: 'POST' });
      setData(res.dailies);
      setWatched((prev) => new Set(prev).add(takeId));
      notify(`${takeId} izlendi olarak işaretlendi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'İzlendi işaretlenemedi');
    }
  };

  const handleReveal = async (relPath: string) => {
    try {
      await apiFetch('/api/system/reveal', {
        method: 'POST',
        body: JSON.stringify({ slug, rel_path: relPath }),
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Finder açılamadı');
    }
  };

  const allGroups = data?.groups || [];
  const selectedUploadShot = uploadShot || allGroups[0]?.shot_id || '';

  const handleUploadTake = async (file: File) => {
    if (!selectedUploadShot) {
      notify('Önce en az bir plan (shot) seçin.');
      return;
    }
    setBusy(true);
    try {
      const url = `/api/projects/${encodeURIComponent(slug)}/dailies/upload-take?shot_id=${encodeURIComponent(selectedUploadShot)}&source=${encodeURIComponent(uploadSource)}`;
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/octet-stream' },
        body: file,
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || `Take yükleme hatası (${res.status})`);
      }
      const payload = (await res.json()) as { take_id: string; dailies: DailiesData };
      setData(payload.dailies);
      notify(`${selectedUploadShot} için harici take (${uploadSource}) yüklendi ve SECILDI işaretlendi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Harici take yüklenemedi');
    } finally {
      setBusy(false);
    }
  };

  const groupsWithTakes = (data?.groups || []).filter((g) => g.takes.length > 0);
  const redCount = groupsWithTakes.reduce(
    (acc, g) => acc + g.takes.filter((t) => t.karar === 'RED').length,
    0,
  );

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <YuklemeSeridi yukleniyor={!data && !yukHata} hata={yukHata} onTekrar={() => { void load(); }} />
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <ViewTitle className="view-title">Dailies ve Yönetmen Seçimi ({data?.total_takes || 0} Take)</ViewTitle>
          <p className="view-subtitle">
            Çekilen klipleri, 8 kareli paftaları ve otomatik kalite ölçümlerini inceleyip SECILDI / YEDEK / RED işaretleyin.
          </p>
        </div>
        <div className="actions-row" style={{ flexWrap: 'wrap' }}>
          {allGroups.length > 0 && (
            <>
              <div className="secenek yan" role="radiogroup" aria-label="Harici take planı">
                {allGroups.map((g) => (
                  <button
                    key={g.shot_id}
                    type="button"
                    className="pick"
                    role="radio"
                    aria-checked={selectedUploadShot === g.shot_id}
                    onClick={() => setUploadShot(g.shot_id)}
                  >
                    <div className="cap"><div className="name mono">{g.shot_id}</div></div>
                  </button>
                ))}
              </div>
              <div className="secenek yan" role="radiogroup" aria-label="Harici kaynak">
                {HARICI_KAYNAKLAR.map((k) => (
                  <button
                    key={k.deger}
                    type="button"
                    className="pick"
                    role="radio"
                    aria-checked={uploadSource === k.deger}
                    onClick={() => setUploadSource(k.deger)}
                  >
                    <div className="cap"><div className="name">{k.ad}</div></div>
                  </button>
                ))}
              </div>
              <label
                className="btn btn-sm"
                style={{ cursor: busy ? 'not-allowed' : 'pointer' }}
                title="Higgsfield / Flow / Kling web çıktısını bu planın take'i olarak yükle"
              >
                Harici Take (.mp4) Yükle
                <input
                  type="file"
                  accept=".mp4,.mov,video/mp4"
                  disabled={busy}
                  style={{ display: 'none' }}
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    e.target.value = '';
                    if (f) void handleUploadTake(f);
                  }}
                />
              </label>
            </>
          )}
          {groupsWithTakes.length > 0 && (
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy}
              onClick={handleRecommend}
            >
              Önerilenleri Otomatik Seç
            </button>
          )}
          {redCount > 0 && (
            <button
              type="button"
              className="btn btn-danger"
              disabled={busy}
              onClick={() => handlePurgeRejected(redCount)}
            >
              RED edilenleri temizle ({redCount})
            </button>
          )}
        </div>
      </div>

      {allGroups.length > 0 && (
        <TakeSplitTools slug={slug} shots={allGroups} notify={notify} onDailies={setData} />
      )}
      {allGroups.length > 0 && <RecoveryPanel slug={slug} shotIds={allGroups.map((g) => g.shot_id)} notify={notify} />}

      {groupsWithTakes.length === 0 ? (
        <div className="panel">
          <strong>Henüz take-log.csv kaydı yok.</strong>
          <p className="view-subtitle" style={{ marginTop: 6 }}>
            MiniMax H3 çekimi tamamlandığında tüm take&apos;ler ve kontakt paftaları burada listelenir.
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
                Seçili: {group.selected_take || 'Yok'}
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
                      <span className="metric-pill">Kapı <strong>{t.kapi}</strong></span>
                      <span className="metric-pill">Gürültü <strong>{t.gurultu}</strong></span>
                      {t.katman === 'kod' ? (
                        <span className="metric-pill">Akış <strong>Deterministik</strong></span>
                      ) : t.orta_akis ? (
                        <span className="metric-pill">Akış <strong>{t.orta_akis}</strong></span>
                      ) : null}
                    </div>
                    <div className="shot-foot">
                      <div className="actions-row" style={{ gap: 5 }}>
                        <button className={`btn btn-sm btn-primary vote ${t.karar === 'SECILDI' ? 'on' : ''}`} aria-pressed={t.karar === 'SECILDI'} onClick={() => handleVote(t.take, 'SECILDI', t.kapi)}>SECILDI</button>
                        <button className={`btn btn-sm vote ${t.karar === 'YEDEK' ? 'on' : ''}`} aria-pressed={t.karar === 'YEDEK'} onClick={() => handleVote(t.take, 'YEDEK', t.kapi)}>YEDEK</button>
                        <button className={`btn btn-sm btn-danger vote ${t.karar === 'RED' ? 'on' : ''}`} aria-pressed={t.karar === 'RED'} onClick={() => handleVote(t.take, 'RED', t.kapi)}>RED</button>
                      </div>
                      <div className="actions-row" style={{ gap: 5 }}>
                        <button type="button" className="btn btn-ghost btn-sm" disabled={watched.has(t.take)} aria-pressed={watched.has(t.take)}
                          title="Bu take'i izledim (take-log.csv izlendi=evet)" onClick={() => handleWatched(t.take)}>
                          {watched.has(t.take) ? 'İzlendi ✓' : 'İzledim'}
                        </button>
                        {t.mp4_rel && (
                          <button className="btn btn-ghost btn-sm" onClick={() => handleReveal(t.mp4_rel!)}>
                            Finder
                          </button>
                        )}
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          disabled={busy}
                          title="Çöp Sepeti'ne taşı"
                          onClick={() => handleDeleteTake(t.take, t.karar)}
                        >
                          Sil
                        </button>
                      </div>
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
