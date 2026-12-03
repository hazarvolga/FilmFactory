import { useCallback, useEffect, useRef, useState } from 'react';
import { apiFetch, mediaUrl } from '../api';
import type { MusicCandidate, MusicData, WaveformData } from '../types';
import { ApprovalPanel } from './ApprovalPanel';
import { MusicCueTools } from './actions/MusicCueTools';
import { useJobSubscriptions } from '../hooks/useJob';
import { YuklemeSeridi } from './YuklemeSeridi';
import { ViewTitle } from './ViewTitle';

interface Props {
  slug: string;
  refreshTick?: number;
  notify: (msg: string) => void;
  onJobStarted?: (jobId: string) => void;
  /** 13 adımdaki yeri: 6 Animatik (geçici müzik, tempo haritası) ya da 10 Skor (kesime göre son müzik). */
  asama?: 'animatik' | 'skor';
}

const ASAMA_METNI: Record<'animatik' | 'skor', { ad: string; metin: string }> = {
  animatik: { ad: 'Animatik', metin: 'Geçici müzik ve tempo haritası: animatik bu taslaklarla kurulur. Son skor, picture lock sonrası 10 Skor adımında yazılır.' },
  skor: { ad: 'Skor', metin: 'Kesime göre son müzik: picture lock sonrası cue sürelerini kurguya oturtup son adayı seçin.' },
};

export function BesteciView({ slug, refreshTick = 0, notify, onJobStarted, asama }: Props) {
  // Bileşen kapanınca açık iş akışları (SSE) da kapanır.
  const isAbone = useJobSubscriptions();
  const [music, setMusic] = useState<MusicData | null>(null);
  const [yukHata, setYukHata] = useState<string | null>(null);
  const [activeCueId, setActiveCueId] = useState<string>('1M1');
  const [activeFile, setActiveFile] = useState<string>('');
  const [waveform, setWaveform] = useState<WaveformData | null>(null);
  const [currentTime, setCurrentTime] = useState(0);
  const [duration, setDuration] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [cuePrompt, setCuePrompt] = useState('');
  const [cueBpm, setCueBpm] = useState('');
  const [cueKey, setCueKey] = useState('');
  const [cueGiris, setCueGiris] = useState('0');
  const [cueCikis, setCueCikis] = useState('35');
  const [savingCue, setSavingCue] = useState(false);
  const [autoPlanning, setAutoPlanning] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  // Seçili cue bir ref'ten okunur: cue değişimi `loadMusic`i yeniden yaratmasın (yoksa tüm GET /music yeniden
  // çekilir ve oynatıcı sıfırlanırdı).
  const aktifCueRef = useRef(activeCueId);
  aktifCueRef.current = activeCueId;
  const loadMusic = useCallback(async () => {
    try {
      const m = await apiFetch<MusicData>(`/api/projects/${slug}/music`);
      setMusic(m);
      setYukHata(null);
      if (m.cues.length > 0) {
        const cue = m.cues.find((c) => c.id === aktifCueRef.current) || m.cues[0];
        setActiveCueId(cue.id);
        const firstFile = cue.secili || cue.adaylar[0]?.rel_path || '';
        setActiveFile((prev) => prev || firstFile);
      }
    } catch (err: unknown) {
      const ileti = err instanceof Error ? err.message : 'Besteci verisi yuklenemedi';
      setYukHata(ileti);
      notify(ileti);
    }
  }, [slug, notify]);

  useEffect(() => {
    setActiveFile('');
    loadMusic();
  }, [slug, loadMusic]);

  useEffect(() => {
    if (refreshTick > 0) loadMusic();
  }, [refreshTick, loadMusic]);

  useEffect(() => {
    if (!activeCueId || !music?.cues.length) return;
    const qs = activeFile ? `?file=${encodeURIComponent(activeFile)}` : '';
    apiFetch<WaveformData>(`/api/projects/${slug}/music/cues/${activeCueId}/waveform${qs}`)
      .then(setWaveform)
      .catch(() => setWaveform(null));
  }, [slug, activeCueId, activeFile, music?.cues.length]);

  // Draw energy curve, VO valleys, and hit points
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !waveform) return;
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(300, Math.round(rect.width * dpr));
    canvas.height = Math.max(120, Math.round(rect.height * dpr));
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.scale(dpr, dpr);

    const w = rect.width;
    const h = rect.height;
    const dur = Math.max(1, duration || waveform.duration_s || 56);

    ctx.fillStyle = '#0a0908';
    ctx.fillRect(0, 0, w, h);

    // VO / dialogue windows
    ctx.fillStyle = 'rgba(94, 163, 119, 0.14)';
    for (const [s, e] of waveform.vo_windows || []) {
      const x1 = (s / dur) * w;
      const x2 = (e / dur) * w;
      ctx.fillRect(x1, 0, Math.max(2, x2 - x1), h);
    }

    // Energy curve bars
    const curve = waveform.energy_curve || [];
    const midY = h * 0.56;
    const maxAmp = h * 0.36;
    const progressRatio = Math.min(1, currentTime / dur);
    for (let i = 0; i < curve.length; i++) {
      const ratio = i / Math.max(1, curve.length);
      const x = ratio * w;
      const bw = Math.max(1.5, w / curve.length - 1);
      const barH = Math.max(4, curve[i] * maxAmp);
      ctx.fillStyle = ratio <= progressRatio ? '#d9a452' : 'rgba(242, 236, 225, 0.28)';
      ctx.fillRect(x, midY - barH, bw, barH * 2);
    }

    // Hit markers
    for (const hit of waveform.hit_points || []) {
      const hx = (hit.t / dur) * w;
      ctx.strokeStyle = hit.oncelik === 1 ? '#e6b86a' : 'rgba(217,164,82,0.5)';
      ctx.lineWidth = hit.oncelik === 1 ? 1.5 : 1;
      ctx.beginPath();
      ctx.moveTo(hx, 14);
      ctx.lineTo(hx, h - 18);
      ctx.stroke();

      ctx.fillStyle = '#e6b86a';
      ctx.font = '10px ui-monospace, Menlo, monospace';
      ctx.fillText(`${hit.t}s`, Math.min(w - 30, hx + 3), 12);
    }

    // Playhead
    const px = progressRatio * w;
    ctx.strokeStyle = '#fff';
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(px, 0);
    ctx.lineTo(px, h);
    ctx.stroke();
  }, [waveform, currentTime, duration]);

  const activeCue = music?.cues.find((c) => c.id === activeCueId) || music?.cues[0];

  useEffect(() => {
    if (!activeCue) return;
    setCuePrompt(activeCue.prompt || activeCue.gorev || '');
    setCueBpm(activeCue.bpm != null ? String(activeCue.bpm) : '');
    setCueKey(activeCue.keyscale || '');
    setCueGiris(String(activeCue.giris ?? 0));
    setCueCikis(String(activeCue.cikis ?? 35));
  }, [activeCue?.id, activeCue?.prompt, activeCue?.gorev, activeCue?.bpm, activeCue?.keyscale, activeCue?.giris, activeCue?.cikis]);

  const handleAutoPlan = async () => {
    setAutoPlanning(true);
    try {
      const res = await apiFetch<{ created: string[]; music: MusicData }>(`/api/projects/${slug}/music/auto-plan`, {
        method: 'POST',
      });
      setMusic(res.music);
      notify(res.created.length ? `Müzik planı oluşturuldu (${res.created.join(', ')}).` : 'Müzik planı zaten mevcut.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Müzik planı oluşturulamadı');
    } finally {
      setAutoPlanning(false);
    }
  };

  const handleSaveCue = async () => {
    if (!activeCue) return;
    setSavingCue(true);
    try {
      const payload: Record<string, unknown> = {
        prompt: cuePrompt.trim(),
        keyscale: cueKey.trim(),
      };
      if (cueBpm.trim() && !Number.isNaN(Number(cueBpm))) payload.bpm = Number(cueBpm);
      if (cueGiris.trim() && !Number.isNaN(Number(cueGiris))) payload.giris = Number(cueGiris);
      if (cueCikis.trim() && !Number.isNaN(Number(cueCikis))) payload.cikis = Number(cueCikis);
      const res = await apiFetch<{ music: MusicData }>(`/api/projects/${slug}/music/cues/${encodeURIComponent(activeCue.id)}`, {
        method: 'PUT',
        body: JSON.stringify(payload),
      });
      setMusic(res.music);
      notify(`${activeCue.id} cue parametreleri kaydedildi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Cue kaydedilemedi');
    } finally {
      setSavingCue(false);
    }
  };

  const handleTogglePlay = () => {
    const audio = audioRef.current;
    if (!audio || !activeFile) return;
    if (audio.paused) {
      audio.play().catch(() => undefined);
    } else {
      audio.pause();
    }
  };

  const handleScrub = (clientX: number) => {
    const canvas = canvasRef.current;
    const audio = audioRef.current;
    if (!canvas || !audio) return;
    const rect = canvas.getBoundingClientRect();
    const ratio = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
    const targetDur = duration || waveform?.duration_s || 56;
    audio.currentTime = ratio * targetDur;
    setCurrentTime(audio.currentTime);
  };

  const handleGenerateMetin = async () => {
    if (!activeCue) return;
    try {
      const dry = await apiFetch<{ confirm_token: string | null; gate_error?: string }>(
        `/api/projects/${slug}/music/cues/${activeCue.id}/generate`,
        { method: 'POST', body: JSON.stringify({ mod: 'metin', aday: 1, dry_run: true }) },
      );
      if (!dry.confirm_token) {
        notify(`Tema kapisi kapali: ${dry.gate_error || 'once temayi onaylayin'}`);
        return;
      }
      const started = await apiFetch<{ job_id: string }>(
        `/api/projects/${slug}/music/cues/${activeCue.id}/generate`,
        {
          method: 'POST',
          body: JSON.stringify({ mod: 'metin', aday: 1, dry_run: false, confirm_token: dry.confirm_token }),
        },
      );
      onJobStarted?.(started.job_id);
      notify('ACE-Step ile yeni metin aday uretimi baslatildi...');
      isAbone(started.job_id, (ev) => {
        if (ev.type === 'done') loadMusic();
      });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Muzik uretimi baslatilamadi');
    }
  };

  const handleQC = async () => {
    if (!activeCue) return;
    try {
      const res = await apiFetch<{ music: MusicData }>(
        `/api/projects/${slug}/music/cues/${activeCue.id}/qc`,
        { method: 'POST' },
      );
      setMusic(res.music);
      notify('Aday olcumleri (tempo, LUFS, LRA, VO bandi) guncellendi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'QC basarisiz');
    }
  };

  const handleSelectCandidate = async (cand: MusicCandidate) => {
    if (!activeCue) return;
    try {
      const res = await apiFetch<{ music: MusicData }>(
        `/api/projects/${slug}/music/cues/${activeCue.id}/select`,
        { method: 'POST', body: JSON.stringify({ dosya: cand.rel_path }) },
      );
      setMusic(res.music);
      setActiveFile(cand.rel_path);
      notify(`${cand.name} aktif cue olarak secildi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Secim hatasi');
    }
  };

  const handleMerge = async () => {
    try {
      const res = await apiFetch<{ music: MusicData }>(`/api/projects/${slug}/music/merge`, {
        method: 'POST',
      });
      setMusic(res.music);
      notify('MX_tam.wav birlestirildi ve edit.json ses seridine islendi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Birlestirme hatasi');
    }
  };

  // İlk okuma sürerken ya da başarısızken "cue sheet yok" denmez: yükleniyor / kalıcı hata şeridi.
  if (!music) return <YuklemeSeridi yukleniyor={!music && !yukHata} hata={yukHata} onTekrar={() => { void loadMusic(); }} />;
  if (music.cues.length === 0) {
    return (
      <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'flex-start' }}>
        <h2 className="view-title">Besteci (Music-First)</h2>
        <p className="view-subtitle">
          Bu proje için henüz <span className="mono">06_ses/cue_sheet.json</span> bulunmuyor. Brief ve plan sürelerinden otomatik müzik planı oluşturabilirsiniz.
        </p>
        <button className="btn btn-primary" disabled={autoPlanning} onClick={handleAutoPlan}>
          {autoPlanning ? 'Oluşturuluyor...' : "Brief'ten Müzik Planı Oluştur"}
        </button>
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      {yukHata && <YuklemeSeridi yukleniyor={!music && !yukHata} hata={yukHata} onTekrar={() => { void loadMusic(); }} />}
      {asama && (
        <p className="besteci-asama" data-asama={asama}><strong>{ASAMA_METNI[asama].ad}:</strong> {ASAMA_METNI[asama].metin}</p>
      )}
      <div className="view-header" style={{ marginBottom: 0 }}>
        <div>
          <ViewTitle className="view-title">
            Besteci (Music-First) · Cue {activeCue?.id} ({activeCue?.bpm || 72} BPM · {activeCue?.keyscale})
          </ViewTitle>
          <p className="view-subtitle">{activeCue?.gorev}</p>
        </div>
        <div className="actions-row">
          {!music.score_plan_present && (
            <button className="btn" disabled={autoPlanning} onClick={handleAutoPlan}>
              {autoPlanning ? 'Oluşturuluyor...' : "Brief'ten Müzik Planı Oluştur"}
            </button>
          )}
          <button className="btn" onClick={handleQC}>Ölçümleri Yenile (QC)</button>
          <button className="btn" onClick={handleGenerateMetin}>Yeni Aday Üret (--mod metin)</button>
          <button className="btn btn-primary" onClick={handleMerge}>Kilitle ve MX_tam Birleştir</button>
        </div>
      </div>

      {music.cues.length > 1 && (
        <div className="pill-group" role="tablist" aria-label="Müzik cue seçici">
          {music.cues.map((c) => (
            <button
              key={c.id}
              type="button"
              role="tab"
              aria-selected={c.id === activeCue?.id}
              className={`filter-pill ${c.id === activeCue?.id ? 'active' : ''}`}
              onClick={() => {
                setActiveCueId(c.id);
                setActiveFile(c.secili || c.adaylar[0]?.rel_path || '');
              }}
            >
              {c.id} ({c.giris}s–{c.cikis}s)
            </button>
          ))}
        </div>
      )}

      {activeCue && (
        <div className="panel" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div className="panel-title" style={{ marginBottom: 0 }}>
            <span>Cue Parametreleri ({activeCue.id})</span>
            <button className="btn btn-sm" disabled={savingCue} onClick={handleSaveCue}>
              {savingCue ? 'Kaydediliyor...' : 'Cue Kaydet'}
            </button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 90px 120px 80px 80px', gap: 8, alignItems: 'end' }}>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="sidebar-label">Müzik Prompt / Tarz</span>
              <input className="input-field" value={cuePrompt} onChange={(e) => setCuePrompt(e.target.value)}
                placeholder="örn. minimal modern synth pulse, no vocals, instrumental" />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="sidebar-label">BPM</span>
              <input className="input-field mono" value={cueBpm} onChange={(e) => setCueBpm(e.target.value)} />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="sidebar-label">Ton</span>
              <input className="input-field" value={cueKey} onChange={(e) => setCueKey(e.target.value)} placeholder="D minor" />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="sidebar-label">Giriş (sn)</span>
              <input className="input-field mono" value={cueGiris} onChange={(e) => setCueGiris(e.target.value)} />
            </label>
            <label style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              <span className="sidebar-label">Çıkış (sn)</span>
              <input className="input-field mono" value={cueCikis} onChange={(e) => setCueCikis(e.target.value)} />
            </label>
          </div>
        </div>
      )}

      <ApprovalPanel
        slug={slug}
        gate={`tema ${activeCue?.tema || 'A'}`}
        title={`Tema ${activeCue?.tema || 'A'} Onayi`}
        notify={notify}
      />

      {activeCue && (
        <MusicCueTools slug={slug} cue={activeCue} notify={notify} onMusic={setMusic} onJobStarted={onJobStarted} />
      )}

      {!music.fsq_available && (
        <div className="banner-warn">
          <span>
            ACE-Step Durumu: <strong className="mono">fsq.safetensors</strong> eksik oldugu icin{' '}
            <strong>Cover / Repaint</strong> modlari guvenlik icin kilitli; yalniz <strong>Metin (--mod metin)</strong> modu aktif.
          </span>
        </div>
      )}

      <div className="wave-card">
        <div className="actions-row" style={{ justifyContent: 'space-between', marginBottom: 12 }}>
          <div className="actions-row">
            <button className="btn btn-sm" onClick={handleTogglePlay} disabled={!activeFile}>
              {playing ? 'Duraklat' : 'Dinle'}
            </button>
            <span className="mono" style={{ fontSize: 12 }}>
              {activeFile ? activeFile.split('/').pop() : 'Ses yok'} · {currentTime.toFixed(1)}s / {(duration || waveform?.duration_s || 0).toFixed(1)}s
            </span>
          </div>
          {music.mx_tam_rel && (
            <button className="btn btn-sm" onClick={() => setActiveFile(music.mx_tam_rel!)}>
              MX_tam.wav Dinle
            </button>
          )}
        </div>

        <audio
          ref={audioRef}
          src={activeFile ? mediaUrl(slug, activeFile) : undefined}
          onTimeUpdate={(e) => setCurrentTime(e.currentTarget.currentTime)}
          onLoadedMetadata={(e) => setDuration(e.currentTarget.duration)}
          onPlay={() => setPlaying(true)}
          onPause={() => setPlaying(false)}
          onEnded={() => setPlaying(false)}
        />

        <div
          className="wave-canvas-wrap"
          onClick={(e) => handleScrub(e.clientX)}
          title="Zaman cizelgesinde atlamak icin tiklayin"
        >
          <canvas ref={canvasRef} />
        </div>

        <div className="wave-legend">
          <div className="legend-item">
            <span className="legend-swatch" style={{ background: '#d9a452' }} />
            <span>librosa RMS Enerji Egrisi ({waveform?.bpm || activeCue?.bpm} BPM)</span>
          </div>
          <div className="legend-item">
            <span className="legend-swatch" style={{ background: 'rgba(94, 163, 119, 0.45)' }} />
            <span>VO / Anlatim Pencereleri ({waveform?.vo_windows?.length || 0} aralik)</span>
          </div>
          <div className="legend-item">
            <span className="legend-swatch" style={{ background: '#e6b86a' }} />
            <span>Hit Noktalari ({waveform?.hit_points?.length || 0})</span>
          </div>
        </div>
      </div>

      <div className="candidates-grid">
        {(activeCue?.adaylar || []).map((cand) => {
          const isPreview = activeFile === cand.rel_path;
          return (
            <div
              key={cand.rel_path}
              className={`cand-card ${cand.selected ? 'selected' : ''}`}
              onClick={() => setActiveFile(cand.rel_path)}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong className="mono">{cand.name}</strong>
                {cand.selected ? (
                  <span className="gate-chip gate-done">Kilitli Secim</span>
                ) : isPreview ? (
                  <span className="gate-chip gate-next">Dinleniyor</span>
                ) : null}
              </div>

              <div className="metric-pills">
                <span className="metric-pill">Puan <strong>{cand.puan ?? '-'}</strong></span>
                <span className="metric-pill">BPM <strong>{cand.bpm ?? '-'}</strong></span>
                <span className="metric-pill">LUFS <strong>{cand.lufs ?? '-'}</strong></span>
                <span className="metric-pill">LRA <strong>{cand.lra ?? '-'}</strong></span>
                <span className="metric-pill">Ton <strong>{cand.ton ?? '-'}</strong></span>
                <span className="metric-pill">VO Bandi <strong>{cand.vo_band_orani ?? '-'}</strong></span>
              </div>

              <div className="actions-row" style={{ justifyContent: 'space-between', marginTop: 'auto' }}>
                <button
                  className="btn btn-sm"
                  onClick={(e) => {
                    e.stopPropagation();
                    setActiveFile(cand.rel_path);
                    setTimeout(() => audioRef.current?.play().catch(() => undefined), 50);
                  }}
                >
                  Cal
                </button>
                <button
                  className={`btn btn-sm ${cand.selected ? 'btn-ghost' : ''}`}
                  disabled={cand.selected}
                  onClick={(e) => {
                    e.stopPropagation();
                    handleSelectCandidate(cand);
                  }}
                >
                  {cand.selected ? 'Secili' : 'Bu Adayi Sec'}
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
