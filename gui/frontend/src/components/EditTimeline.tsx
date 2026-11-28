import { useEffect, useMemo, useState } from 'react';
import { mediaUrl } from '../api';
import type { EditAudioLayer, EditClip, EditClipMeta } from '../types';

interface Props {
  slug: string;
  fps: number;
  klipler: EditClip[];
  clipMeta: EditClipMeta[];
  ses: EditAudioLayer[];
  currentTime: number;
  saving: boolean;
  onSeek: (sec: number) => void;
  onSave: (klipler: EditClip[], renderAfter: boolean) => Promise<void>;
}

interface PlacedClip {
  index: number;
  clip: EditClip;
  meta: EditClipMeta | undefined;
  giris: number;
  cikis: number;
  toplamKare: number;
  startSec: number;
  durSec: number;
  gecisSn: number;
}

const AUDIO_LANES: { rol: string; label: string; cls: string }[] = [
  { rol: 'music', label: 'A1 Müzik', cls: 'tl-music' },
  { rol: 'effects', label: 'A2 Efekt', cls: 'tl-effects' },
  { rol: 'ambience', label: 'A3 Ortam', cls: 'tl-ambience' },
];

export function EditTimeline({
  slug,
  fps,
  klipler,
  clipMeta,
  ses,
  currentTime,
  saving,
  onSeek,
  onSave,
}: Props) {
  const [draft, setDraft] = useState<EditClip[]>(klipler);
  const [selectedIdx, setSelectedIdx] = useState<number | null>(klipler.length > 0 ? 0 : null);
  const [dirty, setDirty] = useState(false);

  useEffect(() => {
    setDraft(klipler);
    setDirty(false);
    setSelectedIdx((prev) => (klipler.length === 0 ? null : prev != null && prev < klipler.length ? prev : 0));
  }, [klipler]);

  const metaByShot = useMemo(() => {
    const m = new Map<string, EditClipMeta>();
    for (const cm of clipMeta) {
      if (cm.shot) m.set(cm.shot, cm);
    }
    return m;
  }, [clipMeta]);

  const { placed, totalSec } = useMemo(() => {
    const list: PlacedClip[] = [];
    let t = 0;
    for (let i = 0; i < draft.length; i += 1) {
      const c = draft[i];
      const meta = c.shot ? metaByShot.get(c.shot) : undefined;
      const toplamKare = Math.max(meta?.toplam_kare || 90, c.cikis || 0, 24);
      const giris = Math.max(0, Math.min(c.giris ?? 0, toplamKare - 1));
      const cikis = Math.max(giris + 1, Math.min(c.cikis ?? toplamKare, toplamKare));
      const durSec = (cikis - giris) / fps;
      const gecisSn =
        i > 0 && (c.gecis === 'dissolve' || c.gecis === 'fade') && (c.gecis_sn || 0) > 0
          ? Math.min(c.gecis_sn || 0.25, durSec * 0.4)
          : 0;
      const startSec = Math.max(0, t - gecisSn);
      list.push({ index: i, clip: c, meta, giris, cikis, toplamKare, startSec, durSec, gecisSn });
      t = startSec + durSec;
    }
    return { placed: list, totalSec: Math.max(t, 0.5) };
  }, [draft, metaByShot, fps]);

  const pct = (sec: number) => `${Math.min(100, Math.max(0, (sec / totalSec) * 100))}%`;

  const updateClip = (idx: number, patch: Partial<EditClip>) => {
    setDraft((prev) => prev.map((c, i) => (i === idx ? { ...c, ...patch } : c)));
    setDirty(true);
  };

  const toggleTransition = (idx: number) => {
    if (idx <= 0) return;
    const cur = draft[idx];
    const hasDissolve = cur.gecis === 'dissolve' || cur.gecis === 'fade';
    const curSn = cur.gecis_sn || 0;
    if (!hasDissolve) {
      updateClip(idx, { gecis: 'dissolve', gecis_sn: 0.25 });
    } else if (curSn < 0.4) {
      updateClip(idx, { gecis: 'dissolve', gecis_sn: 0.5 });
    } else {
      updateClip(idx, { gecis: undefined, gecis_sn: undefined });
    }
  };

  const moveClip = (idx: number, dir: -1 | 1) => {
    const target = idx + dir;
    if (target < 0 || target >= draft.length) return;
    setDraft((prev) => {
      const next = [...prev];
      const [item] = next.splice(idx, 1);
      next.splice(target, 0, item);
      if (next[0]?.gecis) {
        next[0] = { ...next[0], gecis: undefined, gecis_sn: undefined };
      }
      return next;
    });
    setSelectedIdx(target);
    setDirty(true);
  };

  const handleTrackClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width <= 0) return;
    const ratio = Math.min(1, Math.max(0, (e.clientX - rect.left) / rect.width));
    onSeek(ratio * totalSec);
  };

  const ticks = useMemo(() => {
    const step = totalSec <= 12 ? 1 : totalSec <= 30 ? 2 : 5;
    const arr: number[] = [];
    for (let s = 0; s <= totalSec + 0.01; s += step) arr.push(s);
    return arr;
  }, [totalSec]);

  const active = selectedIdx != null ? placed[selectedIdx] : null;

  return (
    <div className="panel nle-panel">
      <div className="panel-title">
        <span>
          Zaman Çizelgesi ({placed.length} plan · {totalSec.toFixed(2)} sn · {fps} fps)
          {dirty && <span className="cast-chip st-review" style={{ marginLeft: 8 }}>Kaydedilmedi</span>}
        </span>
        <div className="actions-row" style={{ gap: 6 }}>
          <span className="mono hint" style={{ fontSize: 12 }}>
            {currentTime.toFixed(2)}s / {totalSec.toFixed(2)}s
          </span>
          {dirty && (
            <>
              <button
                className="btn btn-sm"
                disabled={saving}
                onClick={() => {
                  setDraft(klipler);
                  setDirty(false);
                }}
              >
                Vazgeç
              </button>
              <button className="btn btn-sm" disabled={saving} onClick={() => onSave(draft, false)}>
                {saving ? 'Kaydediliyor...' : 'Kaydet'}
              </button>
              <button className="btn btn-sm btn-primary" disabled={saving} onClick={() => onSave(draft, true)}>
                Kaydet ve Kurguyu Güncelle
              </button>
            </>
          )}
        </div>
      </div>

      {placed.length === 0 ? (
        <p className="hint">
          Henüz zaman çizelgesinde klip yok. Yukarıdan &quot;Seçili take&apos;lerden doldur&quot; butonuna basabilirsiniz.
        </p>
      ) : (
        <>
          <div className="nle-grid">
            {/* Zaman cetveli */}
            <div className="nle-row">
              <span className="tl-label mono">Zaman</span>
              <div className="nle-ruler" onClick={handleTrackClick} title="Oynatma konumuna atlamak için tıklayın">
                {ticks.map((t) => (
                  <span key={t} className="nle-tick" style={{ left: pct(t) }}>
                    {t}s
                  </span>
                ))}
                <span className="nle-playhead" style={{ left: pct(currentTime) }} />
              </div>
            </div>

            {/* V1 Video Kanalı */}
            <div className="nle-row">
              <span className="tl-label">V1 Video</span>
              <div className="nle-video-track" onClick={handleTrackClick}>
                {placed.map((p) => {
                  const thumb = p.meta?.thumb_rel_path ? mediaUrl(slug, p.meta.thumb_rel_path) : null;
                  const isSelected = selectedIdx === p.index;
                  return (
                    <div
                      key={`${p.clip.shot}-${p.index}`}
                      className={`nle-clip${isSelected ? ' is-selected' : ''}`}
                      style={{
                        left: pct(p.startSec),
                        width: pct(p.durSec),
                        backgroundImage: thumb
                          ? `linear-gradient(180deg, rgba(16,18,24,0.52), rgba(16,18,24,0.82)), url(${thumb})`
                          : undefined,
                      }}
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedIdx(p.index);
                        onSeek(p.startSec + 0.02);
                      }}
                      title={`${p.clip.shot} · ${p.durSec.toFixed(2)}s (${p.giris}–${p.cikis} kare)${p.meta?.notes_tr ? ` · ${p.meta.notes_tr}` : ''}`}
                    >
                      <span className="nle-clip-id mono">{p.clip.shot}</span>
                      <span className="nle-clip-dur mono">{p.durSec.toFixed(1)}s</span>
                    </div>
                  );
                })}

                {/* Klipler arası tıklanabilir geçiş rozetleri */}
                {placed.slice(1).map((p) => {
                  const isDissolve = p.gecisSn > 0;
                  return (
                    <button
                      key={`tr-${p.index}`}
                      type="button"
                      className={`nle-trans-badge${isDissolve ? ' is-dissolve' : ''}`}
                      style={{ left: pct(p.startSec + p.gecisSn / 2) }}
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleTransition(p.index);
                      }}
                      title={
                        isDissolve
                          ? `Dissolve ${p.gecisSn.toFixed(2)} sn — değiştirmek için tıklayın`
                          : 'Kesme (Cut) — Dissolve eklemek için tıklayın'
                      }
                    >
                      {isDissolve ? `◐ ${p.gecisSn.toFixed(2)}s` : '✂'}
                    </button>
                  );
                })}

                <span className="nle-playhead" style={{ left: pct(currentTime) }} />
              </div>
            </div>

            {/* A1/A2/A3 Ses Kanalları */}
            {AUDIO_LANES.map(({ rol, label, cls }) => {
              const rows = ses.filter((s) => s.rol === rol);
              if (rows.length === 0) return null;
              return (
                <div key={rol} className="nle-row">
                  <span className="tl-label">{label}</span>
                  <div className="tl-track nle-audio-track" onClick={handleTrackClick}>
                    {rows.map((s, idx) => {
                      const at = s.at ?? 0;
                      const width = s.sure ? pct(s.sure) : `calc(100% - ${pct(at)})`;
                      return (
                        <span
                          key={`${rol}-${idx}-${s.ad || s.dosya}`}
                          className={`tl-bar ${cls}`}
                          style={{ left: pct(at), width }}
                          title={`${s.not ? `${s.not} · ` : ''}${s.ad || s.dosya?.split('/').pop()} · ${at.toFixed(2)}s${s.sure ? ` · ${s.sure.toFixed(2)} sn` : ''}${s.gain_db != null ? ` · ${s.gain_db} dB` : ''}`}
                        />
                      );
                    })}
                    <span className="nle-playhead" style={{ left: pct(currentTime) }} />
                  </div>
                </div>
              );
            })}
          </div>

          {/* Seçili klip ince ayar şeridi */}
          {active && (
            <div className="nle-inspector">
              <div className="nle-inspector-head">
                <strong className="mono">{active.clip.shot}</strong>
                {active.meta?.notes_tr && <span className="hint">{active.meta.notes_tr}</span>}
                <span className="hint mono" style={{ marginLeft: 'auto' }}>
                  Toplam: {active.toplamKare} kare ({(active.toplamKare / fps).toFixed(2)} sn)
                </span>
              </div>
              <div className="nle-inspector-controls">
                <label className="nle-field">
                  <span>Giriş (kare)</span>
                  <input
                    type="number"
                    className="input-field"
                    min={0}
                    max={active.cikis - 1}
                    value={active.giris}
                    onChange={(e) => {
                      const val = Math.max(0, Math.min(Number(e.target.value) || 0, active.cikis - 1));
                      updateClip(active.index, { giris: val });
                    }}
                  />
                </label>
                <label className="nle-field">
                  <span>Çıkış (kare)</span>
                  <input
                    type="number"
                    className="input-field"
                    min={active.giris + 1}
                    max={active.toplamKare}
                    value={active.cikis}
                    onChange={(e) => {
                      const val = Math.max(active.giris + 1, Math.min(Number(e.target.value) || active.toplamKare, active.toplamKare));
                      updateClip(active.index, { cikis: val });
                    }}
                  />
                </label>
                {active.index > 0 && (
                  <label className="nle-field">
                    <span>Giriş Geçişi</span>
                    <select
                      className="input-field"
                      value={
                        active.gecisSn > 0
                          ? `dissolve:${active.gecisSn.toFixed(2)}`
                          : 'cut'
                      }
                      onChange={(e) => {
                        const v = e.target.value;
                        if (v === 'cut') {
                          updateClip(active.index, { gecis: undefined, gecis_sn: undefined });
                        } else {
                          const sn = Number(v.split(':')[1]) || 0.25;
                          updateClip(active.index, { gecis: 'dissolve', gecis_sn: sn });
                        }
                      }}
                    >
                      <option value="cut">Kesme (Cut)</option>
                      <option value="dissolve:0.25">Dissolve 0.25 sn (Sinematik)</option>
                      <option value="dissolve:0.50">Dissolve 0.50 sn (Yumuşak)</option>
                      <option value="dissolve:0.75">Dissolve 0.75 sn (Ağır)</option>
                    </select>
                  </label>
                )}
                <div className="nle-field" style={{ justifyContent: 'flex-end' }}>
                  <span>Sıra</span>
                  <div className="actions-row" style={{ gap: 4 }}>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={active.index === 0}
                      onClick={() => moveClip(active.index, -1)}
                    >
                      ← Sola
                    </button>
                    <button
                      type="button"
                      className="btn btn-sm"
                      disabled={active.index === placed.length - 1}
                      onClick={() => moveClip(active.index, 1)}
                    >
                      Sağa →
                    </button>
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
