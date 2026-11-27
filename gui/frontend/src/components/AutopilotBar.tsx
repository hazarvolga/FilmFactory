import { useCallback, useEffect, useState } from 'react';
import { apiFetch, subscribeJobLogs } from '../api';
import type { OtoStatus } from '../types';

interface Props {
  slug: string;
  refreshTick: number;
  onNavigateStage: (stage: string) => void;
  onJobStarted: () => void;
  onStateChanged: () => void;
  notify: (msg: string) => void;
}

const DURUM_LABEL: Record<OtoStatus['durum'], string> = {
  hazir: 'Hazır',
  calisiyor: 'Çalışıyor',
  duraklatildi: 'Duraklatıldı',
  tamam: 'Tamam',
  hata: 'Hata',
};

/** Compact, non-intrusive Autopilot bar mounted above the workspace body. */
export function AutopilotBar({ slug, refreshTick, onNavigateStage, onJobStarted, onStateChanged, notify }: Props) {
  const [oto, setOto] = useState<OtoStatus | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<OtoStatus>(`/api/projects/${encodeURIComponent(slug)}/oto`);
      setOto(res);
    } catch {
      // keep existing state if oto status transiently unavailable
    }
  }, [slug]);

  useEffect(() => {
    setOto(null);
    load();
  }, [load, refreshTick]);

  const watchJob = (jobId: string, navigateAfter: boolean) => {
    onJobStarted();
    subscribeJobLogs(jobId, (ev) => {
      if (ev.type === 'done' || ev.type === 'error') {
        setBusy(false);
        onStateChanged();
        apiFetch<OtoStatus>(`/api/projects/${encodeURIComponent(slug)}/oto`)
          .then((next) => {
            setOto(next);
            if (ev.type === 'done' && navigateAfter && next.sonraki_sekme) {
              onNavigateStage(next.sonraki_sekme);
            }
          })
          .catch(() => undefined);
        notify(ev.type === 'done' ? 'Otomatik pilot adımı tamamlandı.' : 'Otomatik pilot hata verdi; günlükleri inceleyin.');
      }
    });
  };

  const handleStep = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${encodeURIComponent(slug)}/oto/step`, {
        method: 'POST',
        body: JSON.stringify({ onayla: true }),
      });
      notify('Mevcut aşama onaylanıyor ve sonraki aşama hazırlanıyor...');
      watchJob(res.job_id, true);
    } catch (err: unknown) {
      setBusy(false);
      notify(err instanceof Error ? err.message : 'Sonraki adım başlatılamadı');
    }
  };

  const handleStartDurak1 = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${encodeURIComponent(slug)}/oto/start`, {
        method: 'POST',
        body: JSON.stringify({ durak: 1, dry_run: false }),
      });
      notify('AI ile Üret (Durak 1 · GPU H3 yok) başlatıldı...');
      watchJob(res.job_id, false);
    } catch (err: unknown) {
      setBusy(false);
      notify(err instanceof Error ? err.message : 'Otomatik pilot başlatılamadı');
    }
  };

  const handleStop = async () => {
    try {
      const next = await apiFetch<OtoStatus>(`/api/projects/${encodeURIComponent(slug)}/oto/stop`, { method: 'POST' });
      setOto(next);
      setBusy(false);
      notify('Otomatik pilot duraklatıldı; buradan elle devam edebilirsiniz.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Durdurma sinyali gönderilemedi');
    }
  };

  if (!oto) return null;

  const isRunning = busy || oto.durum === 'calisiyor';
  const activeSteps = (oto.adimlar || []).filter((a) => a.durak === (oto.aktif_durak || 1));

  return (
    <section className="autopilot-bar" aria-label="Otomatik Pilot">
      <div className="autopilot-left">
        <span className={`cast-chip ${oto.durum === 'tamam' ? 'st-locked' : oto.durum === 'hata' ? 'st-stale' : 'st-pending'}`}>
          Pilot · {DURUM_LABEL[oto.durum] || oto.durum}
        </span>
        <span className="autopilot-summary" title={oto.ozet}>
          {oto.ozet || `Durak ${oto.aktif_durak} · ${oto.mevcut_asama}`}
        </span>
        {oto.otomatik_onay_sayisi > 0 && (
          <span className="cast-chip oto-badge" title="Otomatik pilot tarafından onaylanan adım sayısı">
            {oto.otomatik_onay_sayisi} Otomatik Onay
          </span>
        )}
        {oto.son_hata && (
          <span className="hint warn-text" title={oto.son_hata}>
            {oto.son_hata.slice(0, 80)}
          </span>
        )}
      </div>

      <div className="autopilot-right">
        {activeSteps.length > 0 && (
          <div className="oto-steps detail-only" aria-label="Durak adımları">
            {activeSteps.map((st) => (
              <button
                key={st.id}
                type="button"
                className={`oto-pill st-${st.durum}`}
                title={`${st.ad}: ${st.ozet || st.durum}`}
                onClick={() => st.sekme && onNavigateStage(st.sekme)}
              >
                {st.ad}
              </button>
            ))}
          </div>
        )}
        <div className="actions-row" style={{ gap: 6 }}>
          {isRunning ? (
            <button type="button" className="btn btn-sm btn-danger" onClick={handleStop}>
              Durdur / İncele
            </button>
          ) : (
            <>
              <button
                type="button"
                className="btn btn-sm"
                title="GPU H3 yok · istediğiniz an durdurabilirsiniz"
                onClick={handleStartDurak1}
              >
                AI ile Üret (Durak 1)
              </button>
              {oto.sonraki_adim && (
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  onClick={handleStep}
                >
                  Onayla ve Sonraki Aşamaya Geç →
                </button>
              )}
            </>
          )}
        </div>
      </div>
    </section>
  );
}
