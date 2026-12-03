import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import type { IntentOverview, ShotItem, StoryboardData } from '../types';
import { ApprovalPanel } from './ApprovalPanel';
import { useLightbox } from './Lightbox';
import { ShotDetail } from './ShotDetail';
import { ShotViewer } from './ShotViewer';
import { StoryboardSteps } from './StoryboardSteps';
import { useJobSubscription } from '../hooks/useJob';
import { useShotOrder } from '../hooks/useShotOrder';
import { KeyframeGenerate } from './actions/KeyframeGenerate';
import { ShotContinuityChips } from './actions/ShotContinuityChips';
import { ShotEngineControls } from './actions/ShotEngineControls';
import { ShotGecisSecici } from './actions/ShotGecisSecici';
import { Select } from './ui/Select';
import { ViewTitle } from './ViewTitle';

interface Props {
  slug: string;
  refreshTick?: number;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
  /** Karar Odası: açılışta seçili plan (yoksa ilk plan seçilir: üçlü izleme alanı dolu açılır). */
  ilkPlan?: string;
  /** Karar Odası: seçim değişince adres çubuğuna yazmak için. */
  onPlanSec?: (id: string) => void;
  /** Karar Odası: kartta keyframe katmanı (taslak, orta, kilit) seçimi. */
  kfKatmanSecimi?: boolean;
  /** Onayın yazıldığı yer (eski Studio: KİLİT 1 adımı). */
  onayYazmaYeri?: string;
}

export function StoryboardView({ slug, refreshTick = 0, notify, onJobStarted, ilkPlan, onPlanSec, kfKatmanSecimi = false,
  onayYazmaYeri = 'KİLİT 1 (Ön prodüksiyon onayı)' }: Props) {
  const [data, setData] = useState<StoryboardData | null>(null);
  const [filter, setFilter] = useState<string>('ALL');
  const [editShot, setEditShot] = useState<ShotItem | null>(null);
  const [editTargetRel, setEditTargetRel] = useState<string | null>(null);
  const [instructionEn, setInstructionEn] = useState('');
  const [editMode, setEditMode] = useState<'duzelt' | 'detay'>('duzelt');
  const [dragBox, setDragBox] = useState<{ x: number; y: number; w: number; h: number } | null>(null);
  const [dragging, setDragging] = useState<{ startX: number; startY: number } | null>(null);
  const [busyJobLog, setBusyJobLog] = useState<string[]>([]);
  const stageRef = useRef<HTMLDivElement | null>(null);
  // Real pixel size of the keyframe being edited: older films keep 1344x560 frames while the spec says 1344x576.
  const [imgDims, setImgDims] = useState<[number, number] | null>(null);
  const [selectedId, setSelectedIdRaw] = useState<string | null>(ilkPlan ?? null);
  const ilkSecim = ilkPlan !== undefined || Boolean(onPlanSec);
  const setSelectedId = useCallback((id: string | null) => {
    setSelectedIdRaw(id);
    if (id) onPlanSec?.(id);
  }, [onPlanSec]);
  const [intent, setIntent] = useState<IntentOverview | null>(null);
  const [approvingAllNiyet, setApprovingAllNiyet] = useState(false);
  const [showHeaderTools, setShowHeaderTools] = useState<boolean>(() => {
    try { return localStorage.getItem('ff_sb_header') === '1'; } catch { return false; }
  });
  const toggleHeaderTools = () => {
    setShowHeaderTools((prev) => {
      const next = !prev;
      try { localStorage.setItem('ff_sb_header', next ? '1' : '0'); } catch { /* ignore */ }
      return next;
    });
  };
  const ord = useShotOrder(slug, data, setData, notify);
  const { subscribe: subscribeJob } = useJobSubscription();
  const approvalKey = useMemo(() => [data, intent], [data, intent]);

  const loadIntent = useCallback(async () => {
    try {
      setIntent(await apiFetch<IntentOverview>(`/api/projects/${slug}/intent`));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Niyet kartlari okunamadi');
    }
  }, [slug, notify]);

  useEffect(() => {
    setSelectedIdRaw(ilkPlan ?? null);
    loadIntent();
    // ilkPlan yalnız açılışta okunur; sonraki seçimler kullanıcınındır.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [loadIntent]);

  const load = useCallback(async () => {
    try {
      const sb = await apiFetch<StoryboardData>(`/api/projects/${slug}/storyboard`);
      setData(sb);
      if (ilkSecim) setSelectedIdRaw((onceki) => (onceki && sb.shots.some((s) => s.id === onceki) ? onceki : sb.shots[0]?.id ?? null));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Storyboard yuklenemedi');
    }
  }, [slug, notify, ilkSecim]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (refreshTick > 0) {
      load();
      loadIntent();
    }
  }, [refreshTick, load, loadIntent]);

  const toggleGate = async (shot: ShotItem, key: 'bakis_yonu' | 'anatomi' | 'fizik') => {
    const next = { ...shot.gates, [key]: !shot.gates[key] };
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shot.id}/gate`,
        {
          method: 'PATCH',
          body: JSON.stringify({ gates: next }),
        },
      );
      setData(res.storyboard);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kapi guncellenemedi');
    }
  };

  const selectCandidate = async (shot: ShotItem, relPath: string) => {
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shot.id}/gate`,
        {
          method: 'PATCH',
          body: JSON.stringify({ keyframe: relPath }),
        },
      );
      setData(res.storyboard);
      notify(`${shot.id} aktif keyframe guncellendi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Keyframe secilemedi');
    }
  };

  const handleApproveAllNiyet = async () => {
    setApprovingAllNiyet(true);
    try {
      const res = await apiFetch<{ approved: string[]; intent: IntentOverview }>(
        `/api/projects/${slug}/approvals/niyet/all`,
        { method: 'POST', body: JSON.stringify({ note: 'Toplu onay' }) },
      );
      setIntent(res.intent);
      await load();
      notify(`${res.approved.length} plan niyeti toplu olarak onaylandı.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Toplu niyet onayı başarısız');
    } finally {
      setApprovingAllNiyet(false);
    }
  };

  const handleBuildBoard = async () => {
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/storyboard/board`, {
        method: 'POST',
      });
      onJobStarted?.(res.job_id);
      notify('Storyboard paftasi olusturuluyor...');
      subscribeJob(res.job_id, (ev) => {
        if (ev.type === 'done') {
          load();
          notify('Storyboard paftasi tamamlandi.');
        } else if (ev.type === 'error') {
          notify(ev.line || 'Storyboard paftasi olusturulurken hata olustu.');
        }
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Pafta hatasi');
    }
  };

  const handleBuildAnimatic = async () => {
    try {
      const res = await apiFetch<{ job_id: string }>(`/api/projects/${slug}/storyboard/animatic`, {
        method: 'POST',
        body: JSON.stringify({ zoom: 1.06 }),
      });
      onJobStarted?.(res.job_id);
      notify('Animatik video derleniyor...');
      subscribeJob(res.job_id, (ev) => {
        if (ev.type === 'done') {
          load();
          notify('Animatik hazir.');
        } else if (ev.type === 'error') {
          notify(ev.line || 'Animatik derlenirken hata olustu.');
        }
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Animatik hatasi');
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

  const openRegionalModal = (shot: ShotItem, targetRelPath?: string) => {
    setEditShot(shot);
    setEditTargetRel(targetRelPath || shot.keyframe || null);
    setInstructionEn('');
    setImgDims(null);
    const [w, h] = (data?.aspect_specs.keyframe_res || '1344x576').split('x').map(Number);
    setDragBox({
      x: Math.round(w * 0.25),
      y: Math.round(h * 0.2),
      w: Math.round(w * 0.35),
      h: Math.round(h * 0.45),
    });
  };

  const editDims = (): [number, number] =>
    imgDims || (data?.aspect_specs.keyframe_res || '1344x576').split('x').map(Number) as [number, number];

  const toImageCoords = (clientX: number, clientY: number) => {
    const el = stageRef.current;
    if (!el || !data) return { ix: 0, iy: 0, maxW: 1344, maxH: 576 };
    const rect = el.getBoundingClientRect();
    const [maxW, maxH] = editDims();
    const rx = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
    const ry = Math.max(0, Math.min(1, (clientY - rect.top) / rect.height));
    return { ix: Math.round(rx * maxW), iy: Math.round(ry * maxH), maxW, maxH };
  };

  const submitRegionalEdit = async () => {
    const srcRel = editTargetRel || editShot?.keyframe;
    if (!editShot || !srcRel || !dragBox || !instructionEn.trim()) return;
    try {
      const dry = await apiFetch<{ confirm_token: string; bolge: string }>(
        `/api/projects/${slug}/keyframes/regional-edit`,
        {
          method: 'POST',
          body: JSON.stringify({
            shot_id: editShot.id,
            source_rel_path: srcRel,
            mode: editMode,
            box: dragBox,
            instruction_en: instructionEn.trim(),
            dry_run: true,
          }),
        },
      );
      const startRes = await apiFetch<{ job_id: string }>(
        `/api/projects/${slug}/keyframes/regional-edit`,
        {
          method: 'POST',
          body: JSON.stringify({
            shot_id: editShot.id,
            source_rel_path: srcRel,
            mode: editMode,
            box: dragBox,
            instruction_en: instructionEn.trim(),
            dry_run: false,
            confirm_token: dry.confirm_token,
          }),
        },
      );
      setEditShot(null);
      setEditTargetRel(null);
      setBusyJobLog([`Bolgesel duzeltme basladi (${dry.bolge})...`]);
      onJobStarted?.(startRes.job_id);
      subscribeJob(startRes.job_id, (ev) => {
        if (ev.line) setBusyJobLog((prev) => [...prev.slice(-14), ev.line!]);
        if (ev.type === 'done') {
          load();
          notify(`${editShot.id} bolgesel duzeltmesi tamamlandi.`);
        } else if (ev.type === 'error') {
          notify(ev.line || `${editShot.id} bolgesel duzeltmesi hata ile sonlandi.`);
        }
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Bolgesel duzeltme basarisiz');
    }
  };

  const shots = data?.shots || [];
  const filtered = shots.filter((s) => {
    if (filter === 'ALL') return true;
    if (filter === 'UNCHECKED') return !(s.gates.bakis_yonu && s.gates.anatomi && s.gates.fizik);
    return s.priority === filter;
  });

  const is21x9 = data?.aspect === '21:9';
  const ratioClass = is21x9 ? 'ratio-21x9' : 'ratio-16x9';
  const canReorder = filter === 'ALL';
  const orderChangedAt = data?.order_changed_at ?? null;
  const animaticStale = Boolean(orderChangedAt && data?.animatics?.[0]?.mtime && data.animatics[0].mtime! < orderChangedAt);
  const latestAnimatic = data?.animatics?.[0];
  const lb = useLightbox();
  /** Gorunen planlarin keyframe'leri sirayla: lightbox'ta ok tuslariyla sekans boyunca gezilir. */
  const openFrame = (shotId: string) => {
    const kareli = filtered.filter((s) => s.keyframe);
    lb.open(kareli.map((s) => ({ src: mediaUrl(slug, s.keyframe!), caption: `${s.id}${s.purpose ? ` · ${s.purpose}` : ''}` })),
      Math.max(kareli.findIndex((s) => s.id === shotId), 0), 'Storyboard keyframe\'leri');
  };

  const selectedShot = selectedId ? shots.find((x) => x.id === selectedId) || null : null;
  const selectedIntent = selectedShot ? intent?.shots.find((x) => x.id === selectedShot.id) || null : null;

  return (
    <div className="storyboard-view">
      {lb.node}
      <div className="view-header" style={{ marginBottom: showHeaderTools ? 12 : 8 }}>
        <div>
          <ViewTitle className="view-title" style={{ fontSize: showHeaderTools ? undefined : 15 }}>
            Storyboard ({shots.length} Plan)
          </ViewTitle>
          {showHeaderTools && (
            <p className="view-subtitle">
              Gerçek kareler üzerinden Bakış Yönü, Anatomi ve Fizik onayı. Beğenilen karede yalnız sorunlu bölge düzeltilir.
            </p>
          )}
        </div>
        <div className="actions-row" style={{ gap: 6 }}>
          <button className="btn btn-sm" onClick={handleBuildBoard}>Pafta Oluştur</button>
          <button className="btn btn-sm btn-primary" onClick={handleBuildAnimatic}>Animatik Derle</button>
          <button
            type="button"
            className="btn btn-sm btn-ghost"
            aria-expanded={showHeaderTools}
            onClick={toggleHeaderTools}
          >
            {showHeaderTools ? 'Onay & Adımları Gizle ▴' : 'Onay & Adımları Göster ▾'}
          </button>
        </div>
      </div>

      {showHeaderTools && data && (
        <StoryboardSteps
          data={data}
          intent={intent}
          onBuildBoard={handleBuildBoard}
          onApproveAllNiyet={handleApproveAllNiyet}
          approvingAllNiyet={approvingAllNiyet}
        />
      )}

      {showHeaderTools && (
        <ApprovalPanel
          slug={slug}
          gate="storyboard"
          title="Storyboard Onayı"
          yazmaYeri={onayYazmaYeri}
          notify={notify}
          refreshKey={approvalKey}
          showGrammar
          onChange={() => load()}
        />
      )}

      {(data?.undo_available || animaticStale) && (
        <div className="banner-warn order-banner">
          <span>
            {animaticStale ? 'Plan sirasi degisti: animatik ve pafta eski sirada. ' : 'Plan sirasi degistirildi. '}
            Kimlikler (sc..._sh...) degismez.
          </span>
          <span className="actions-row">
            {animaticStale && <button className="btn btn-sm" onClick={handleBuildAnimatic}>Animatigi yeniden derle</button>}
            {animaticStale && <button className="btn btn-sm" onClick={handleBuildBoard}>Paftayi yeniden olustur</button>}
            {data?.undo_available && (
              <button className="btn btn-sm" disabled={ord.saving} onClick={ord.undo}>Son sira degisikligini geri al</button>
            )}
          </span>
        </div>
      )}

      <ShotViewer
        slug={slug}
        shots={shots}
        selectedId={selectedId}
        selectedIntent={selectedIntent}
        ratioClass={ratioClass}
        refreshTick={refreshTick}
        animatic={latestAnimatic || null}
        stale={animaticStale}
        onClearSelection={() => setSelectedId(null)}
        onReveal={handleReveal}
        onRegionalEdit={openRegionalModal}
        notify={notify}
        onJobStarted={onJobStarted}
      />

      {busyJobLog.length > 0 && (
        <div className="log-console" style={{ marginBottom: 16 }}>
          {busyJobLog.join('\n')}
        </div>
      )}

      <div className="filter-bar">
        <div className="pill-group">
          {[
            ['ALL', `Tüm Planlar (${shots.length})`],
            ['HERO', 'HERO'],
            ['ESSENTIAL', 'ESSENTIAL'],
            ['UNCHECKED', 'Onay Bekleyenler'],
          ].map(([key, label]) => (
            <button
              key={key}
              className={`filter-pill ${filter === key ? 'active' : ''}`}
              onClick={() => setFilter(key)}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="mono" style={{ fontSize: 11, color: 'var(--text-secondary)' }}>
          {data?.aspect} · Keyframe {data?.aspect_specs.keyframe_res} · Master {data?.aspect_specs.master_res}
        </div>
      </div>

      <div className={`storyboard-workspace ${selectedShot ? 'has-detail' : ''}`}>
        <div className={`storyboard-grid ${selectedShot ? 'is-rail' : ''}`}>
        {filtered.map((shot, idx) => {
          const allOk = shot.gates.bakis_yonu && shot.gates.anatomi && shot.gates.fizik;
          return (
            <article key={shot.id}
              {...(canReorder ? ord.cardProps(shot.id, idx) : {})}
              className={`shot-card ${selectedId === shot.id ? 'selected' : ''} ${ord.dragId === shot.id ? 'dragging' : ''} ${
                ord.dragId && ord.dropIndex === idx ? 'drop-before' : ''} ${
                ord.dragId && idx === filtered.length - 1 && ord.dropIndex === idx + 1 ? 'drop-after' : ''}`}
              tabIndex={0} role="button" aria-pressed={selectedId === shot.id}
              aria-label={`${shot.id} ayrintisini ac`}
              onClick={(e) => {
                if ((e.target as HTMLElement).closest('button, select, input')) return;
                setSelectedId(shot.id);
              }}
              onKeyDown={(e) => { if (e.key === 'Enter' && e.target === e.currentTarget) setSelectedId(shot.id); }}>
              <div className={`shot-frame-wrap ${ratioClass}`}>
                {shot.engine === 'blender' && shot.latest_blender_mp4 ? (
                  <video
                    src={mediaUrl(slug, shot.latest_blender_mp4)}
                    controls
                    muted
                    playsInline
                    preload="metadata"
                    style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
                  />
                ) : shot.engine === 'kod' && shot.latest_kod_mp4 ? (
                  <video
                    src={mediaUrl(slug, shot.latest_kod_mp4)}
                    controls
                    muted
                    playsInline
                    preload="metadata"
                    style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
                  />
                ) : shot.keyframe ? (
                  <>
                    <img src={mediaUrl(slug, shot.keyframe)} alt={shot.purpose || shot.id} loading="lazy" />
                    <button type="button" className="zoom-btn" onClick={(e) => { e.stopPropagation(); openFrame(shot.id); }}
                      aria-label={`${shot.id} keyframe'ini büyük pencerede aç`} title="Büyüt">⤢</button>
                  </>
                ) : shot.latest_kod_mp4 ? (
                  <video
                    src={mediaUrl(slug, shot.latest_kod_mp4)}
                    controls
                    muted
                    playsInline
                    preload="metadata"
                    style={{ width: '100%', height: '100%', objectFit: 'cover', display: 'block' }}
                  />
                ) : (
                  <div style={{ display: 'grid', placeItems: 'center', height: '100%', color: 'var(--text-muted)' }}>
                    {shot.engine === 'kod' ? 'Kodla üretilmeyi bekliyor' : shot.engine === 'blender' ? 'Blender çekimi bekleniyor' : 'Keyframe bekleniyor'}
                  </div>
                )}
                <div className="frame-overlay-top">
                  <div className="frame-overlay-group">
                    <span className={`frame-tag ${shot.priority === 'HERO' ? 'hero' : ''}`}>
                      {shot.id} · {shot.priority}
                    </span>
                    <span className="frame-tag">{shot.duration_s}s</span>
                    {shot.blender_plan && <span className="frame-tag">3B sahne · {shot.blender_plan.durum}</span>}
                  </div>
                  <div className="frame-overlay-group">
                    {(() => {
                      const it = intent?.shots.find((x) => x.id === shot.id);
                      return it && (it.two_frame || it.end_keyframe)
                        ? <span className="frame-tag flf2v" title="Başlangıç ve bitiş karesiyle çekilir">FLF2V{it.end_keyframe ? '' : ' · son kare eksik'}</span> : null;
                    })()}
                    {intent?.zorunlu && (() => {
                      const st = intent.shots.find((x) => x.id === shot.id)?.state;
                      return <span className={`frame-tag niyet-${st || 'yok'}`}>niyet: {st === 'ok' ? 'onaylı' : st || 'yok'}</span>;
                    })()}
                  </div>
                </div>
                {(shot.keyframe_kontrol === 'gerekli' || allOk || shot.approval_status === 'bayat') && (
                  <div className="frame-overlay-bot">
                    {shot.keyframe_kontrol === 'gerekli' && (
                      <span className="frame-tag niyet-eksik" title={Object.entries(shot.keyframe_denetim || {}).map(([n, d]) =>
                        `${n}: ${d.maddeler.filter((m) => !m.uygun).map((m) => `${m.ad} (${m.gozlem})`).join(', ') || 'uyum düşük'}`).join(' · ') || 'Kişi sayısı ya da nesne yapısı denetimden geçmedi'}>
                        Denetim gerekli
                      </span>
                    )}
                    <span className={`frame-tag ${allOk ? 'pass' : ''}`}>
                      {allOk ? '3/3 Geçti' : shot.approval_status === 'bayat' ? 'Bayat' : ''}
                    </span>
                  </div>
                )}
              </div>

              <div className="shot-body">
                <div className="shot-head-row">
                  <div className="shot-head-meta">
                    <div className="shot-purpose" title={shot.purpose || shot.id}>{shot.purpose || shot.id}</div>
                    <div className="shot-desc" title={`${shot.size} · ${shot.angle} · ${shot.move}`}>
                      {shot.size} · {shot.angle} · {shot.move}
                    </div>
                  </div>
                  <ShotEngineControls
                    slug={slug}
                    shotId={shot.id}
                    engine={shot.engine}
                    kodSablon={shot.kod_sablon}
                    mimari={shot.mimari}
                    compact
                    notify={notify}
                    onUpdated={setData}
                    onJobStarted={onJobStarted}
                  />
                </div>

                <ShotContinuityChips
                  slug={slug}
                  shot={shot}
                  options={data?.continuity_options}
                  compact
                  notify={notify}
                  onUpdated={setData}
                />

                {(data?.shots || []).findIndex((x) => x.id === shot.id) > 0 && (
                  <ShotGecisSecici slug={slug} shotId={shot.id} gecis={shot.gecis} notify={notify} onUpdated={setData} />
                )}

                {shot.engine !== 'blender' && (
                <div className="gate-row">
                  <button
                    className={`gate-badge ${shot.gates.bakis_yonu ? 'pass' : 'flag'}`}
                    onClick={() => toggleGate(shot, 'bakis_yonu')}
                  >
                    {shot.gates.bakis_yonu ? '✓ ' : '· '}Bakış Yönü
                  </button>
                  <button
                    className={`gate-badge ${shot.gates.anatomi ? 'pass' : 'flag'}`}
                    onClick={() => toggleGate(shot, 'anatomi')}
                  >
                    {shot.gates.anatomi ? '✓ ' : '· '}Anatomi
                  </button>
                  <button
                    className={`gate-badge ${shot.gates.fizik ? 'pass' : 'flag'}`}
                    onClick={() => toggleGate(shot, 'fizik')}
                  >
                    {shot.gates.fizik ? '✓ ' : '· '}Fizik / Prop
                  </button>
                </div>
                )}

                <div className="shot-foot">
                  <div className="shot-actions">
                    {canReorder && (
                      <span className="order-btns">
                        <button className="btn btn-sm" aria-label={`${shot.id} bir öne taşı`} disabled={idx === 0 || ord.saving}
                          onClick={() => ord.move(shot.id, -1)}>&larr;</button>
                        <button className="btn btn-sm" aria-label={`${shot.id} bir arkaya taşı`}
                          disabled={idx === filtered.length - 1 || ord.saving} onClick={() => ord.move(shot.id, 1)}>&rarr;</button>
                      </span>
                    )}
                    {shot.engine !== 'blender' && (
                      <KeyframeGenerate slug={slug} shotId={shot.id} notify={notify} katmanSecimi={kfKatmanSecimi}
                        onDone={() => { load(); loadIntent(); }} onJobStarted={onJobStarted} />
                    )}
                    {shot.engine !== 'blender' && shot.keyframe && (
                      <button
                        className="btn btn-sm"
                        onClick={() => openRegionalModal(shot)}
                      >
                        Bölgesel Düzelt
                      </button>
                    )}
                  </div>
                  <div className="shot-file">
                    {shot.candidates.length > 1 ? (
                      <Select className="shot-file-select mono" aria-label={`${shot.id} aktif keyframe`}
                        value={shot.keyframe || ''} onChange={(v) => selectCandidate(shot, v)}>
                        {shot.candidates.map((c) => <option key={c.rel_path} value={c.rel_path}>{c.name}</option>)}
                      </Select>
                    ) : (
                      <span className="mono">
                        {shot.candidates[0]?.name
                          || (shot.engine === 'blender' && shot.latest_blender_mp4
                            ? `${shot.latest_blender_mp4.split('/').pop()} (${shot.blender_take_count || 1} Blender take)`
                            : shot.latest_kod_mp4
                            ? `${shot.latest_kod_mp4.split('/').pop()} (${shot.kod_take_count || 1} kod take)`
                            : shot.engine === 'kod' ? 'Henüz kod çıktısı yok' : shot.engine === 'blender' ? 'Henüz Blender çekimi yok' : 'Henüz keyframe yok')}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            </article>
          );
        })}
        </div>

        {selectedShot && (
          <div className="storyboard-detail-pane">
            <ShotDetail
              slug={slug}
              shot={selectedShot}
              intent={selectedIntent}
              continuityOptions={data?.continuity_options}
              ratioClass={ratioClass}
              inline
              notify={notify}
              onIntent={(o) => { setIntent(o); load(); }}
              onStoryboard={setData}
              reload={() => { load(); loadIntent(); }}
              onClose={() => setSelectedId(null)}
              onJobStarted={onJobStarted}
            />
          </div>
        )}
      </div>

      {editShot && (editTargetRel || editShot.keyframe) && data && (
        <div className="modal-backdrop">
          <div className="modal">
            <div className="modal-head">
              <div>
                <strong>Bölgesel Keyframe Düzeltme ({editShot.id})</strong>
                <div style={{ fontSize: 11.5, color: 'var(--text-secondary)' }}>
                  Fotokopi Yasağı: Sıfırdan kare üretilmez; eski sürüm _eski_vN altına arşivlenir.
                </div>
              </div>
              <button className="btn btn-ghost btn-sm" onClick={() => { setEditShot(null); setEditTargetRel(null); }}>Kapat</button>
            </div>
            <div className="modal-body">
              {(() => {
                const it = intent?.shots.find((x) => x.id === editShot.id);
                const endRel = it?.end_keyframe;
                if (!editShot.keyframe || !endRel) return null;
                return (
                  <div className="pill-group">
                    <button
                      type="button"
                      className={`filter-pill ${(editTargetRel || editShot.keyframe) === editShot.keyframe ? 'active' : ''}`}
                      onClick={() => setEditTargetRel(editShot.keyframe!)}
                    >
                      1 · İlk Kare
                    </button>
                    <button
                      type="button"
                      className={`filter-pill ${editTargetRel === endRel ? 'active' : ''}`}
                      onClick={() => setEditTargetRel(endRel)}
                    >
                      3 · Son Kare (FLF2V)
                    </button>
                  </div>
                );
              })()}
              <div
                ref={stageRef}
                className={`edit-stage ${ratioClass}`}
                onMouseDown={(e) => {
                  const { ix, iy } = toImageCoords(e.clientX, e.clientY);
                  setDragging({ startX: ix, startY: iy });
                  setDragBox({ x: ix, y: iy, w: 12, h: 12 });
                }}
                onMouseMove={(e) => {
                  if (!dragging) return;
                  const { ix, iy } = toImageCoords(e.clientX, e.clientY);
                  setDragBox({
                    x: Math.min(dragging.startX, ix),
                    y: Math.min(dragging.startY, iy),
                    w: Math.max(16, Math.abs(ix - dragging.startX)),
                    h: Math.max(16, Math.abs(iy - dragging.startY)),
                  });
                }}
                onMouseUp={() => setDragging(null)}
              >
                <img src={mediaUrl(slug, (editTargetRel || editShot.keyframe)!)} alt={editShot.id}
                  onLoad={(e) => setImgDims([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])} />
                {dragBox && (() => {
                  const [maxW, maxH] = editDims();
                  return (
                    <div
                      className="mask-rect"
                      style={{
                        left: `${(dragBox.x / maxW) * 100}%`,
                        top: `${(dragBox.y / maxH) * 100}%`,
                        width: `${(dragBox.w / maxW) * 100}%`,
                        height: `${(dragBox.h / maxH) * 100}%`,
                      }}
                    />
                  );
                })()}
              </div>

              <div className="actions-row" style={{ justifyContent: 'space-between' }}>
                <span className="mono" style={{ fontSize: 11, color: 'var(--amber)' }}>
                  Secili Bolge (--bolge): {dragBox ? `${dragBox.x},${dragBox.y},${dragBox.w},${dragBox.h}` : '-'}
                </span>
                <div className="pill-group">
                  <button
                    className={`filter-pill ${editMode === 'duzelt' ? 'active' : ''}`}
                    onClick={() => setEditMode('duzelt')}
                  >
                    Duzelt (gorsel duzelt)
                  </button>
                  <button
                    className={`filter-pill ${editMode === 'detay' ? 'active' : ''}`}
                    onClick={() => setEditMode('detay')}
                  >
                    Yuksek Detay (gorsel detay)
                  </button>
                </div>
              </div>

              <textarea
                className="input-field"
                rows={3}
                placeholder="Ingilizce bolgesel duzeltme talimati (ornegin: remove unintended sparks from cannon muzzle, keep surrounding dark timber identical)"
                value={instructionEn}
                onChange={(e) => setInstructionEn(e.target.value)}
              />
            </div>
            <div className="modal-foot">
              <button className="btn btn-ghost" onClick={() => setEditShot(null)}>Iptal</button>
              <button
                className="btn btn-primary"
                disabled={!instructionEn.trim()}
                onClick={submitRegionalEdit}
              >
                Yalniz Secili Bolgeyi Duzelt
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
