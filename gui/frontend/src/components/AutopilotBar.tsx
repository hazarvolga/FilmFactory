import { useCallback, useEffect, useState } from 'react';
import { apiFetch, isBusyConflictError } from '../api';
import { useJobSubscription } from '../hooks/useJob';
import type { OtoStatus, OtoStep } from '../types';

interface Props {
  slug: string;
  refreshTick: number;
  /** `otomatik`: iş bitince pilotun kendi gezinmesi (adres geçmişe eklenmeden yazılır). */
  onNavigateStage: (stage: string, otomatik?: boolean) => void;
  onJobStarted: () => void;
  onStateChanged: () => void;
  notify: (msg: string) => void;
}

type Durak2Katman = 'taslak' | 'orta' | 'kilit';
type Durak3Boyut = '1920x1080' | '2560x1440' | '3840x2160' | '1080x1920' | '1440x2560' | '2160x3840';
type Durak3Seviye = '1080p' | '1440p' | '4K';

const D3_BOYUT: Record<Durak3Seviye, { yatay: Durak3Boyut; dikey: Durak3Boyut }> = {
  '1080p': { yatay: '1920x1080', dikey: '1080x1920' },
  '1440p': { yatay: '2560x1440', dikey: '1440x2560' },
  '4K': { yatay: '3840x2160', dikey: '2160x3840' },
};

function d3Seviye(boyut: Durak3Boyut): Durak3Seviye {
  const kisa = Math.min(...boyut.split('x').map(Number));
  return kisa >= 2160 ? '4K' : kisa >= 1440 ? '1440p' : '1080p';
}

type OtoCmdItem = string | { adim?: string; komut?: string[]; durum?: string; cikis?: number };

type GpuKalemi = string | { ad?: string; etiket?: string; dk?: number; aciklama?: string };

interface OtoDryRun extends OtoStatus {
  dry_run?: boolean;
  aspect_ratio?: string;
  calistirilan?: OtoCmdItem[];
  planlanan_komutlar?: OtoCmdItem[];
  gpu_tahmin_dk?: number;
  /** Sunucu dizeleri ("ACE-Step muzik: 2 cue x 3 aday ~4.5 dk") döndürür; nesne ({ad|etiket, dk, aciklama}) biçimi de kabul edilir. */
  gpu_kalemleri?: GpuKalemi[];
  uyarilar?: string[];
}

/** Tek GPU kalemi -> satır metni ("ad ~X dk · açıklama"); dize olduğu gibi gelir. */
export function gpuKalemiMetni(k: GpuKalemi): string {
  if (typeof k === 'string') return k;
  const ad = k.ad || k.etiket || 'GPU adımı';
  const dk = typeof k.dk === 'number' ? ` ~${k.dk.toFixed(1)} dk` : '';
  return `${ad}${dk}${k.aciklama ? ` · ${k.aciklama}` : ''}`;
}

function formatCmdItem(item: OtoCmdItem): string {
  if (typeof item === 'string') return item;
  const tag = item.adim ? `[${item.adim}] ` : '';
  const cmd = Array.isArray(item.komut) ? item.komut.join(' ') : '';
  return `${tag}${cmd}`.trim() || JSON.stringify(item);
}

const DURUM_LABEL: Record<OtoStatus['durum'], string> = {
  hazir: 'Hazır',
  calisiyor: 'Çalışıyor',
  duraklatildi: 'Duraklatıldı',
  tamam: 'Tamam',
  hata: 'Hata',
};

/** Proper Turkish diacritics for backend ASCII step labels (keeps custom/test names intact). */
const STEP_LABEL_TR: Record<string, string> = {
  brief: 'Brief',
  sinopsis: 'Sinopsis',
  sahneler: 'Sahne Listesi',
  senaryo: 'Senaryo',
  sureklilik: 'Süreklilik Önerisi',
  baglanti: 'Bağlantı Denetimi',
  kaynaklar: 'Gerçek Kaynaklar',
  referanslar: 'Referans Önizlemeleri',
  plan_taslagi: 'Plan Taslağı',
  niyet: 'Niyet Kartları',
  keyframes: 'Keyframe Önerileri',
  ses_taslagi: 'Ses ve Müzik Taslağı',
  storyboard_tahta: 'Storyboard Tahtası',
  muzik: 'Müzik Adayları',
  sfx: 'Ses Efekti ve Ortam',
  cekim: 'Çekim (AI / Kod / Blender)',
  kurgu: 'Kurgu',
  master: '1080p / 4K Master',
  lisans: 'Lisans Raporu',
};

const stepLabel = (st: OtoStep): string => STEP_LABEL_TR[st.id] || st.ad;

/** Sunucunun ASCII mesajı ("Blender cekimi onay bekliyor: ...") okunur Türkçeye çevrilir. */
const blenderMesaji = (m: string): string => m
  .replace('Blender cekimi onay bekliyor', 'Blender çekimi onay bekliyor')
  .replace('Agir is oldugu icin onay gerekir: Durak 2 penceresinden onaylayin ya da --blender-onay ile baslatin.', 'Ağır iş olduğu için onay gerekir: Durak 2 penceresinden onaylayın.');

const HIKAYE_IDS = new Set(['brief', 'sinopsis', 'sahneler', 'senaryo']);
/** Yönetmenin kendi sözüyle onayladığı halkalar: pilot bunları onaylamaz. */
const YONETMEN_ONAYLI_ADIMLAR = new Set(['sinopsis', 'senaryo']);
/** Pilot adımının akış sayfasındaki adım adı (onay orada verilir). */
const AKIS_ADIM_ADI: Record<string, string> = { sinopsis: 'Sinopsis', senaryo: 'Senaryo' };
const SUREKLILIK_IDS = new Set(['sureklilik', 'baglanti', 'kaynaklar', 'referanslar']);

function groupSteps(steps: OtoStep[], activeDurak: number): { title: string; items: OtoStep[] }[] {
  if (activeDurak === 1) {
    const hikaye = steps.filter((s) => HIKAYE_IDS.has(s.id));
    const sureklilik = steps.filter((s) => SUREKLILIK_IDS.has(s.id));
    const previz = steps.filter((s) => !HIKAYE_IDS.has(s.id) && !SUREKLILIK_IDS.has(s.id));
    return [
      { title: 'Hikâye', items: hikaye },
      { title: 'Süreklilik', items: sureklilik },
      { title: 'Previz', items: previz },
    ].filter((g) => g.items.length > 0);
  }
  return [
    {
      title: activeDurak === 2 ? 'Üretim & Kurgu' : 'Master & Lisans',
      items: steps,
    },
  ].filter((g) => g.items.length > 0);
}

function katmanSecenekleri(aspect?: string): { id: Durak2Katman; label: string; sub: string }[] {
  if (aspect === '9:16') {
    return [
      { id: 'taslak', label: 'Taslak (hızlı)', sub: '384×640 · 4 adım' },
      { id: 'orta', label: 'Orta (544×960)', sub: '544×960 · 6 adım' },
      { id: 'kilit', label: 'Kilit (768×1344)', sub: '768×1344 · 6 adım' },
    ];
  }
  return [
    { id: 'taslak', label: 'Taslak (hızlı)', sub: '640×384 · 4 adım' },
    { id: 'orta', label: 'Orta (960×544)', sub: '960×544 · 6 adım' },
    { id: 'kilit', label: 'Kilit (1344×768)', sub: '1344×768 · 6 adım' },
  ];
}

/** Compact, non-intrusive Autopilot bar mounted above the workspace body (Durak 1 / 2 / 3). */
export function AutopilotBar({ slug, refreshTick, onNavigateStage, onJobStarted, onStateChanged, notify }: Props) {
  const [oto, setOto] = useState<OtoStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [busyNotice, setBusyNotice] = useState<string | null>(null);
  const [stepsOpen, setStepsOpen] = useState(false);
  const { subscribe: subscribeJob, close: closeJobLog } = useJobSubscription();

  // Durak 2 GPU confirmation modal state
  const [d2Open, setD2Open] = useState(false);
  const [d2Katman, setD2Katman] = useState<Durak2Katman>('kilit');
  const [d2Dry, setD2Dry] = useState<OtoDryRun | null>(null);
  const d2BlenderVar = (d2Dry?.calistirilan || d2Dry?.planlanan_komutlar || []).some((x) => typeof x !== 'string' && x.adim === 'blender_cekim');
  const [d2Loading, setD2Loading] = useState(false);
  const [d2Error, setD2Error] = useState<string | null>(null);
  const [d2BusyNotice, setD2BusyNotice] = useState<string | null>(null);

  // Durak 3 resolution toggle
  const [d3Boyut, setD3Boyut] = useState<Durak3Boyut>('1920x1080');

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<OtoStatus>(`/api/projects/${encodeURIComponent(slug)}/oto`);
      setOto(res);
    } catch {
      // keep existing state if oto status transiently unavailable
    }
  }, [slug]);

  useEffect(() => {
    apiFetch<{ prova_katman?: Durak2Katman }>('/api/system/quality-policy')
      .then((p) => { if (p.prova_katman) setD2Katman(p.prova_katman); })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    closeJobLog();
    setOto(null);
    setBusyNotice(null);
    setD2BusyNotice(null);
    setD2Open(false);
    setStepsOpen(false);
  }, [slug, closeJobLog]);

  useEffect(() => {
    load();
  }, [load, refreshTick]);

  const previewDurak2 = useCallback(async (katman: Durak2Katman) => {
    setD2Loading(true);
    setD2Error(null);
    setD2BusyNotice(null);
    try {
      const res = await apiFetch<OtoDryRun>(`/api/projects/${encodeURIComponent(slug)}/oto/start`, {
        method: 'POST',
        body: JSON.stringify({ durak: 2, katman, dry_run: true }),
      });
      setD2Dry(res);
    } catch (err: unknown) {
      setD2Dry(null);
      if (isBusyConflictError(err)) {
        setD2BusyNotice(err.message);
      } else {
        setD2Error(err instanceof Error ? err.message : 'Durak 2 önizlemesi alınamadı');
      }
    } finally {
      setD2Loading(false);
    }
  }, [slug]);

  const openDurak2Modal = () => {
    setD2Open(true);
    void previewDurak2(d2Katman);
  };

  const watchJob = (jobId: string, navigateAfter: boolean) => {
    onJobStarted();
    const prevWarnCount = oto?.uyarilar?.length ?? 0;
    subscribeJob(jobId, (ev) => {
      if (ev.type === 'done' || ev.type === 'error') {
        setBusy(false);
        onStateChanged();
        apiFetch<OtoStatus>(`/api/projects/${encodeURIComponent(slug)}/oto`)
          .then((next) => {
            setOto(next);
            if (ev.type === 'done' && navigateAfter && next.sonraki_sekme) {
              onNavigateStage(next.sonraki_sekme, true);
            }
            if (ev.type === 'error' || next.son_hata) {
              notify(next.son_hata || 'Otomatik pilot hata verdi; günlükleri inceleyin.');
            } else if ((next.uyarilar?.length ?? 0) > prevWarnCount) {
              notify(`Otomatik pilot uyarılarla tamamlandı (${next.uyarilar!.length} uyarı); uyarıları inceleyin.`);
            } else {
              notify('Otomatik pilot adımı tamamlandı.');
            }
          })
          .catch(() => {
            notify(ev.type === 'done' ? 'Otomatik pilot adımı tamamlandı.' : 'Otomatik pilot hata verdi; günlükleri inceleyin.');
          });
      }
    });
  };

  const handleStep = async () => {
    if (busy) return;
    // Rehber yönetmen kararı bekliyorsa (örn. Ton ve stil onayı) pilot onun yerine ilerlemez: kararın sayfasına gider.
    if (oto?.rehber_karar) {
      notify(`Önce sizin kararınız: ${oto.rehber_karar.ad}. Onay düğmesi o sayfadadır.`);
      onNavigateStage(oto.rehber_karar.hedef.sekme);
      return;
    }
    const sonraki = (oto?.adimlar || []).find((a) => a.id === oto?.sonraki_adim);
    // Hikâye halkası (sinopsis/senaryo) taslağı hazırsa onay YÖNETMENİNDİR: pilot onaylamaz, taslağı incelemeye götürür.
    if (sonraki && YONETMEN_ONAYLI_ADIMLAR.has(sonraki.id) && sonraki.durum === 'hazir') {
      notify(`${stepLabel(sonraki)} taslağı hazır. Onay sizin: akıştaki "${AKIS_ADIM_ADI[sonraki.id] ?? stepLabel(sonraki)}" adımında okuyup onaylayın (pilot onay vermez).`);
      onNavigateStage('brief');
      return;
    }
    if (oto?.sonraki_adim === 'cekim') {
      openDurak2Modal();
      return;
    }
    if (oto?.sonraki_adim === 'master') {
      void handleStartDurak3();
      return;
    }
    setBusyNotice(null);
    setBusy(true);
    try {
      const res = await apiFetch<{ job_id: string; brief_doldurulan?: string[] }>(`/api/projects/${encodeURIComponent(slug)}/oto/step`, {
        method: 'POST',
        body: JSON.stringify({ onayla: false }),
      });
      if ((res.brief_doldurulan?.length ?? 0) > 0) {
        onStateChanged();
      }
      notify('Sonraki adım hazırlanıyor (onay vermez; onaylar sizindir)...');
      watchJob(res.job_id, true);
    } catch (err: unknown) {
      setBusy(false);
      if (isBusyConflictError(err)) {
        setBusyNotice(err.message);
      } else {
        notify(err instanceof Error ? err.message : 'Sonraki adım başlatılamadı');
      }
    }
  };

  const handleStartDurak1 = async () => {
    if (busy) return;
    setBusyNotice(null);
    setBusy(true);
    try {
      const res = await apiFetch<{ job_id: string; brief_doldurulan?: string[] }>(`/api/projects/${encodeURIComponent(slug)}/oto/start`, {
        method: 'POST',
        body: JSON.stringify({ durak: 1, dry_run: false }),
      });
      const doldurulan = res.brief_doldurulan ?? [];
      notify(doldurulan.length
        ? `Brief anlatımdan dolduruldu (${doldurulan.join(', ')}); gösterim bölgesini ve H3 lisansını siz belirlersiniz. AI ile Üret (Durak 1) başlatıldı...`
        : 'AI ile Üret (Durak 1 · GPU H3 yok) başlatıldı...');
      if (doldurulan.length) {
        onJobStarted();
        onStateChanged();       // brief sekmesi yeniden okunsun
      }
      watchJob(res.job_id, false);
    } catch (err: unknown) {
      setBusy(false);
      if (isBusyConflictError(err)) {
        setBusyNotice(err.message);
      } else {
        notify(err instanceof Error ? err.message : 'Otomatik pilot başlatılamadı');
      }
    }
  };

  const handleConfirmDurak2 = async () => {
    if (busy) return;
    setD2Open(false);
    setBusyNotice(null);
    setBusy(true);
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${encodeURIComponent(slug)}/oto/start`, {
        method: 'POST',
        body: JSON.stringify({ durak: 2, katman: d2Katman, dry_run: false, ...(d2BlenderVar ? { blender_onay: true } : {}) }),
      });
      notify(`Durak 2 (Müzik + Çekim [${d2Katman}] + Kurgu) başlatıldı...`);
      watchJob(res.job_id, false);
    } catch (err: unknown) {
      setBusy(false);
      if (isBusyConflictError(err)) {
        setBusyNotice(err.message);
      } else {
        notify(err instanceof Error ? err.message : 'Durak 2 başlatılamadı');
      }
    }
  };

  const handleStartDurak3 = async () => {
    if (busy) return;
    setBusyNotice(null);
    setBusy(true);
    const isPort = (oto as (OtoStatus & { aspect_ratio?: string }) | null)?.aspect_ratio === '9:16';
    const seviye = d3Seviye(d3Boyut);
    const targetBoyut: Durak3Boyut = isPort ? D3_BOYUT[seviye].dikey : D3_BOYUT[seviye].yatay;
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${encodeURIComponent(slug)}/oto/start`, {
        method: 'POST',
        body: JSON.stringify({ durak: 3, boyut: targetBoyut, dry_run: false }),
      });
      notify(`Durak 3 (${seviye} [${targetBoyut}] take bazlı AI Master + QC + Lisans) başlatıldı...`);
      watchJob(res.job_id, false);
    } catch (err: unknown) {
      setBusy(false);
      if (isBusyConflictError(err)) {
        setBusyNotice(err.message);
      } else {
        notify(err instanceof Error ? err.message : 'Durak 3 başlatılamadı');
      }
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

  const isPortrait = (oto as OtoStatus & { aspect_ratio?: string }).aspect_ratio === '9:16';
  const d3Aktif = d3Seviye(d3Boyut);
  const effectiveD3Boyut: Durak3Boyut = isPortrait ? D3_BOYUT[d3Aktif].dikey : D3_BOYUT[d3Aktif].yatay;
  const katmanList = katmanSecenekleri((oto as OtoStatus & { aspect_ratio?: string }).aspect_ratio);

  const isRunning = busy || oto.durum === 'calisiyor';
  const allSteps = oto.adimlar || [];
  const d1Steps = allSteps.filter((a) => a.durak === 1);
  const d2Steps = allSteps.filter((a) => a.durak === 2);
  const d3Steps = allSteps.filter((a) => a.durak === 3);
  const durak1Done = d1Steps.length > 0 && d1Steps.every((a) => a.durum === 'tamam');
  const durak2Done = d2Steps.length > 0 && d2Steps.every((a) => a.durum === 'tamam');
  const durak3Done = d3Steps.length > 0 && d3Steps.every((a) => a.durum === 'tamam');

  // Pilot durumu "tamam" yalniz calisan is yok demektir; adim bekliyorsa "Hazir" gosterilir.
  const butunTamam = allSteps.length > 0 && allSteps.every((a) => a.durum === 'tamam');
  const pilotDurum: OtoStatus['durum'] = oto.durum === 'tamam' && !butunTamam ? 'hazir' : oto.durum;

  const activeDurak = !durak1Done ? 1 : !durak2Done ? 2 : 3;
  const activeSteps = allSteps.filter((a) => a.durak === activeDurak);
  const doneCount = activeSteps.filter((a) => a.durum === 'tamam').length;
  const totalCount = activeSteps.length;
  const progressPct = totalCount > 0 ? Math.round((doneCount / totalCount) * 100) : 0;
  const nextStep = allSteps.find((a) => a.id === oto.sonraki_adim) || null;
  const incelemeAdimi = Boolean(nextStep && YONETMEN_ONAYLI_ADIMLAR.has(nextStep.id) && nextStep.durum === 'hazir');
  const d2LicenseBlocked = Boolean(d2Dry?.h3_lisans_gerekli ?? oto.h3_lisans_gerekli);
  const h3PlaniVar = (d2Dry?.h3_plani_var ?? oto.h3_plani_var) !== false;
  const blenderBekliyor = oto.durum === 'duraklatildi' ? (oto.uyarilar || []).find((u) => u.startsWith('Blender cekimi onay bekliyor')) : undefined;
  const stepGroups = groupSteps(activeSteps, activeDurak);

  // Single concise message: never duplicate son_hata when ozet already carries the error text.
  const hasError = Boolean(oto.son_hata);
  // Tek rehber: "sıradaki adım" cümlesini rehber şeridi söyler; pilot yalnız hata ya da çalışma bilgisini gösterir.
  const statusMessage = hasError ? oto.son_hata! : blenderBekliyor ? blenderMesaji(blenderBekliyor) : (isRunning ? (oto.ozet || `Durak ${activeDurak} çalışıyor`) : '');

  return (
    <>
      <section className="autopilot-wrap" aria-label="Otomatik Pilot">
        <div className="autopilot-bar">
          <div className="autopilot-left">
            <span className={`cast-chip ${pilotDurum === 'tamam' ? 'st-locked' : pilotDurum === 'hata' ? 'st-stale' : 'st-pending'}`}>
              Pilot · {DURUM_LABEL[pilotDurum] || pilotDurum}
            </span>
            {statusMessage && (
              <span
                className={`autopilot-summary${hasError ? ' is-error' : ''}`}
                title={statusMessage}
                data-testid={blenderBekliyor && !hasError ? 'blender-bekliyor' : undefined}
              >
                {statusMessage}
              </span>
            )}
            {oto.otomatik_onay_sayisi > 0 && (
              <span className="cast-chip oto-badge" title="Otomatik pilot tarafından onaylanan adım sayısı">
                {oto.otomatik_onay_sayisi} Otomatik Onay
              </span>
            )}
          </div>

          <div className="autopilot-right">
            {totalCount > 0 && (
              <div className="oto-progress-box">
                <div
                  className="oto-progress-pill"
                  title={`Durak ${activeDurak}: ${doneCount}/${totalCount} adım tamamlandı`}
                >
                  <div className="oto-progress-track" aria-hidden="true">
                    <div className="oto-progress-fill" style={{ width: `${progressPct}%` }} />
                  </div>
                  <span className="oto-progress-text">
                    {doneCount}/{totalCount} adım tamamlandı
                  </span>
                </div>
                <button
                  type="button"
                  className={`btn btn-sm btn-ghost oto-steps-toggle${stepsOpen ? ' is-open' : ''}`}
                  aria-expanded={stepsOpen}
                  onClick={() => setStepsOpen((v) => !v)}
                >
                  {stepsOpen ? 'Adımları Gizle' : `Adımları Göster (${totalCount})`}
                </button>
              </div>
            )}

            <div className="actions-row" style={{ gap: 6 }}>
              {isRunning ? (
                <button type="button" className="btn btn-sm btn-danger" onClick={handleStop}>
                  Durdur / İncele
                </button>
              ) : (
                <>
                  {!durak1Done && (
                    <button
                      type="button"
                      className="btn btn-sm"
                      title="GPU H3 yok · istediğiniz an durdurabilirsiniz. Dikkat: hikâye taslaklarını kaynak=otomatik olarak onaylar; kendi onayınızı vermek için tek tek ilerleyin."
                      onClick={handleStartDurak1}
                    >
                      AI ile Üret (Durak 1)
                    </button>
                  )}
                  {durak1Done && !durak2Done && (
                    <button
                      type="button"
                      className="btn btn-sm"
                      title={h3PlaniVar ? 'GPU H3 kullanır · önce önizleme ve onay açılır' : 'Müzik, Blender/kod çekimi ve kurgu · önce önizleme ve onay açılır'}
                      onClick={openDurak2Modal}
                    >
                      Durak 2: Müzik + Çekim + Kurgu
                    </button>
                  )}
                  {durak1Done && durak2Done && !durak3Done && (
                    <>
                      <div className="engine-seg" role="group" aria-label="Master çözünürlüğü">
                        {(Object.keys(D3_BOYUT) as Durak3Seviye[]).map((sv) => (
                          <button
                            key={sv}
                            type="button"
                            className={`engine-btn ${d3Aktif === sv ? 'on' : ''}`}
                            onClick={() => setD3Boyut(isPortrait ? D3_BOYUT[sv].dikey : D3_BOYUT[sv].yatay)}
                          >
                            {isPortrait ? `${sv} (9:16)` : sv}
                          </button>
                        ))}
                      </div>
                      <button
                        type="button"
                        className="btn btn-sm"
                        title={`Take bazlı AI (animevideov3) · Rec.709 LOOK=0 · ${effectiveD3Boyut} · -14 LUFS Master + QC + Lisans`}
                        onClick={handleStartDurak3}
                      >
                        Durak 3: {d3Aktif} Master + QC + Lisans
                      </button>
                    </>
                  )}
                  {oto.sonraki_adim && oto.rehber_karar && (
                    <button
                      type="button"
                      className="btn btn-sm btn-primary"
                      aria-label={`Önce sizin kararınız: ${oto.rehber_karar.ad}`}
                      title="Rehberin sıradaki adımı sizin onayınızı bekliyor; pilot onun yerine ilerlemez."
                      onClick={handleStep}
                    >
                      Önce karar: {oto.rehber_karar.ad} ▸
                    </button>
                  )}
                  {oto.sonraki_adim && !oto.rehber_karar && (
                    <button
                      type="button"
                      className="btn btn-sm"
                      aria-label={incelemeAdimi && nextStep ? `Taslağı incele: ${stepLabel(nextStep)} (onay sizin)` : nextStep ? `Otomatik ilerle: ${stepLabel(nextStep)} (Durak ${nextStep.durak})` : 'Otomatik ilerle: sonraki aşamaya geç'}
                      title={nextStep ? `Pilotun sıradaki adımını çalıştırır: ${stepLabel(nextStep)} (Durak ${nextStep.durak}). Onay sizindedir.` : 'Onayla ve sonraki aşamaya geç'}
                      onClick={handleStep}
                    >
                      {incelemeAdimi ? 'Taslağı incele ▸' : 'Otomatik ilerle ▸'}
                    </button>
                  )}
                </>
              )}
            </div>
          </div>
        </div>

        {stepsOpen && stepGroups.length > 0 && (
          <div className="oto-steps-drawer" aria-label="Durak adımları">
            {stepGroups.map((group) => {
              const gDone = group.items.filter((s) => s.durum === 'tamam').length;
              return (
                <div key={group.title} className="oto-step-cluster">
                  <div className="oto-cluster-head">
                    <span className="oto-cluster-title">{group.title}</span>
                    <span className="oto-cluster-count">{gDone}/{group.items.length}</span>
                  </div>
                  <div className="oto-steps">
                    {group.items.map((st) => (
                      <button
                        key={st.id}
                        type="button"
                        className={`oto-pill st-${st.durum}`}
                        title={`${stepLabel(st)}: ${st.ozet || st.durum}`}
                        onClick={() => st.sekme && onNavigateStage(st.sekme)}
                      >
                        {stepLabel(st)}
                      </button>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {busyNotice && (
        <div className="banner-warn" role="status" style={{ marginTop: 6, marginBottom: 0 }}>
          <span>{busyNotice}</span>
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setBusyNotice(null)}>
            Kapat
          </button>
        </div>
      )}

      {(oto.uyarilar?.length ?? 0) > 0 && (
        <details className="banner-warn oto-warnings" style={{ marginTop: 6 }} open>
          <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
            Otomatik pilot uyarıları ({oto.uyarilar!.length})
          </summary>
          <ul style={{ margin: '6px 0 0 18px', padding: 0 }}>
            {oto.uyarilar!.map((u, idx) => (
              <li key={idx} className="hint warn-text">{u}</li>
            ))}
          </ul>
        </details>
      )}

      {d2Open && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Durak 2 Onay Kartı">
          <div className="modal" style={{ maxWidth: 540 }}>
            <div className="modal-head">
              <div>
                <strong>Durak 2: Müzik + Çekim + Kurgu Onayı</strong>
                <div className="hint">{h3PlaniVar
                  ? 'Önce GPU planını seçin ve onaylayın; MLX-Serve modelleri çekim öncesi otomatik boşaltılır.'
                  : 'GPU planını gözden geçirip onaylayın; MLX-Serve modelleri çekim öncesi otomatik boşaltılır.'}</div>
              </div>
              <button className="btn btn-ghost btn-sm" onClick={() => setD2Open(false)}>Kapat</button>
            </div>
            <div className="modal-body">
              {!h3PlaniVar && (
                <div className="hint" data-testid="h3-yok-notu" role="note">
                  H3 planı yok: çekim katmanı seçimi gerekmez (Blender çekimi 1280x720, H3 kullanılmaz).
                </div>
              )}
              {h3PlaniVar && (
              <div className="mode-toggle" style={{ gridTemplateColumns: 'repeat(3, 1fr)', marginBottom: 0 }}>
                {katmanList.map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    className={`mode-option ${d2Katman === opt.id ? 'active' : ''}`}
                    onClick={() => {
                      setD2Katman(opt.id);
                      void previewDurak2(opt.id);
                    }}
                  >
                    <div className="mode-option-title">{opt.label}</div>
                    <div className="mode-option-sub">{opt.sub}</div>
                  </button>
                ))}
              </div>
              )}

              {d2Loading && <p className="hint">GPU bütçesi ve adımlar hesaplanıyor…</p>}
              {d2BusyNotice && <div className="banner-warn" role="status" style={{ marginBottom: 0 }}><span>{d2BusyNotice}</span></div>}
              {d2Error && <div className="banner-danger" style={{ marginBottom: 0 }}><span>{d2Error}</span></div>}

              {d2LicenseBlocked && (
                <div className="banner-warn" style={{ marginBottom: 0 }}>
                  <span>MiniMax H3 lisans onayı (h3_lisans_kabul) verilmemiş. Pilot lisans onayını kendisi veremez.</span>
                  <button
                    type="button"
                    className="btn btn-sm btn-primary"
                    onClick={() => { setD2Open(false); onNavigateStage('brief'); }}
                  >
                    1 Brief&apos;e Git
                  </button>
                </div>
              )}

              {d2BlenderVar && (
                <div className="banner-warn" data-testid="blender-onay-notu" role="note" style={{ marginBottom: 0 }}>
                  <span>
                    Blender çekimi bu onayla başlar (H3 gerekmez). Süre tahmini aşağıdadır; bitince kurgu kendiliğinden çalışır,
                    hata olursa pilot çubuğunda hatanın nedeni görünür.
                  </span>
                </div>
              )}

              {d2Dry && (
                <div className="panel" style={{ padding: '10px 12px', display: 'flex', flexDirection: 'column', gap: 6 }}>
                  <div className="hint"><strong>Plan özeti:</strong> {d2Dry.ozet}</div>
                  {(typeof d2Dry.gpu_tahmin_dk === 'number' || (d2Dry.gpu_kalemleri || []).length > 0) && (
                    <div className="hint mono">
                      {(d2Dry.gpu_tahmin_dk ?? 0) > 0 || (d2Dry.gpu_kalemleri || []).length > 0
                        ? `Tahmini GPU süresi: ~${(d2Dry.gpu_tahmin_dk ?? 0).toFixed(1)} dk`
                        : 'GPU gerektiren adım yok: hazır take ve müzikler atlanır, yalnız ses ve kurgu çalışır.'}
                    </div>
                  )}
                  {(d2Dry.gpu_kalemleri || []).length > 0 && (
                    <ul className="plain-list hint" data-testid="gpu-kalemleri" style={{ margin: 0 }}>
                      {(d2Dry.gpu_kalemleri || []).map((k, i) => <li key={i} className="mono">{gpuKalemiMetni(k)}</li>)}
                    </ul>
                  )}
                  {(d2Dry.uyarilar || []).length > 0 && (
                    <div className="hint warn-text">{(d2Dry.uyarilar || []).join(' · ')}</div>
                  )}
                  {(d2Dry.planlanan_komutlar || d2Dry.calistirilan || []).length > 0 && (
                    <pre className="log-console" style={{ maxHeight: 140 }}>
                      {(d2Dry.planlanan_komutlar || d2Dry.calistirilan || []).map(formatCmdItem).join('\n')}
                    </pre>
                  )}
                </div>
              )}
            </div>
            <div className="modal-foot">
              <button className="btn btn-ghost" onClick={() => setD2Open(false)}>Vazgeç</button>
              <button
                className="btn btn-primary"
                disabled={d2Loading || d2LicenseBlocked || Boolean(d2Error) || Boolean(d2BusyNotice)}
                onClick={handleConfirmDurak2}
              >
                Onayla ve Başlat
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
