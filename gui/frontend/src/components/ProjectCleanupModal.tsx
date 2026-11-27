import { useEffect, useState } from 'react';
import { apiFetch } from '../api';
import type { ProjectDiskInfo, ProjectSummary } from '../types';

export function formatBytes(bytes: number | undefined | null): string {
  const b = Math.max(0, Number(bytes) || 0);
  if (b >= 1024 ** 3) return `${(b / 1024 ** 3).toFixed(2)} GB`;
  if (b >= 1024 ** 2) return `${(b / 1024 ** 2).toFixed(b >= 100 * 1024 ** 2 ? 0 : 1)} MB`;
  if (b >= 1024) return `${(b / 1024).toFixed(0)} KB`;
  return `${b} B`;
}

interface Props {
  project: ProjectSummary;
  onClose: () => void;
  onCompleted: () => Promise<void> | void;
  notify: (msg: string) => void;
}

type CleanupMode = 'ara_dosyalar' | 'tum_proje';

interface CleanupResponse {
  ok: boolean;
  mode: CleanupMode;
  permanent: boolean;
  temizlenen_bayt?: number;
  silinen_bayt?: number;
  kazanilan_bayt?: number;
  toplam_bayt?: number;
}

/** Two-tier safe cleanup & deletion modal for a film project on #/pano and #/projeler. */
export function ProjectCleanupModal({ project, onClose, onCompleted, notify }: Props) {
  const [disk, setDisk] = useState<ProjectDiskInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [mode, setMode] = useState<CleanupMode>('ara_dosyalar');
  const [useTrash, setUseTrash] = useState(true);
  const [confirmSlug, setConfirmSlug] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setLoadError(null);
    apiFetch<ProjectDiskInfo>(`/api/projects/${encodeURIComponent(project.slug)}/disk`)
      .then((info) => {
        if (active) setDisk(info);
      })
      .catch((err: unknown) => {
        if (active) setLoadError(err instanceof Error ? err.message : 'Disk bilgisi okunamadı');
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [project.slug]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !busy) onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [busy, onClose]);

  const slugMatched = confirmSlug.trim() === project.slug;
  const canSubmit = !busy && !loading && (
    mode === 'ara_dosyalar'
      ? (disk ? disk.temizlenebilir_bayt > 0 : false)
      : slugMatched
  );

  const handleConfirm = async () => {
    if (!canSubmit) return;
    setBusy(true);
    try {
      const permanent = mode === 'tum_proje' ? !useTrash : false;
      const res = await apiFetch<CleanupResponse>(`/api/projects/${encodeURIComponent(project.slug)}/cleanup`, {
        method: 'POST',
        body: JSON.stringify({
          mode,
          confirm_slug: mode === 'tum_proje' ? confirmSlug.trim() : '',
          permanent,
        }),
      });
      const freed = res.temizlenen_bayt ?? res.silinen_bayt ?? res.kazanilan_bayt ?? (
        mode === 'ara_dosyalar' ? disk?.temizlenebilir_bayt : disk?.toplam_bayt
      ) ?? 0;
      const where = permanent ? 'kalıcı olarak silindi' : 'Çöp Sepeti\'ne taşındı';
      if (mode === 'ara_dosyalar') {
        notify(`${project.slug}: ${formatBytes(freed)} ara dosya temizlendi (${where}).`);
      } else {
        notify(`${project.slug} projesi ${where} (${formatBytes(freed)} açıldı).`);
      }
      await onCompleted();
      onClose();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Temizleme işlemi başarısız');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={`${project.slug} temizle veya sil`}>
      <div className="modal" style={{ maxWidth: 580 }}>
        <div className="modal-head">
          <div>
            <strong>Temizle / Sil: {project.display_title || project.title || project.slug}</strong>
            <div className="hint mono">
              {project.slug} · Toplam {formatBytes(disk?.toplam_bayt ?? project.disk_bytes)}
            </div>
          </div>
          <button className="btn btn-ghost btn-sm" disabled={busy} onClick={onClose}>Kapat</button>
        </div>

        <div className="modal-body">
          {loading && <p className="hint">Disk kullanımı hesaplanıyor…</p>}
          {loadError && <div className="banner-danger"><span>{loadError}</span></div>}

          <div className="cleanup-modes" role="radiogroup" aria-label="Temizleme yöntemi">
            <div
              role="radio"
              tabIndex={0}
              aria-checked={mode === 'ara_dosyalar'}
              className={`cleanup-option ${mode === 'ara_dosyalar' ? 'active' : ''}`}
              onClick={() => setMode('ara_dosyalar')}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setMode('ara_dosyalar'); }}
            >
              <div className="cleanup-option-head">
                <strong>1. Final Ürünü Bırak, Ara Dosyaları Temizle</strong>
                <span className="gate-badge pass">Güvenli</span>
              </div>
              {disk ? (
                <p className="cleanup-stats mono">
                  {formatBytes(disk.temizlenebilir_bayt)} ara dosya temizlenecek · {formatBytes(disk.korunacak_bayt)} final/proje korunacak
                </p>
              ) : (
                <p className="hint">Ara çekimler, keyframe&apos;ler ve geçici sesler Çöp Sepeti&apos;ne taşınır.</p>
              )}
              <p className="hint" style={{ marginTop: 4 }}>
                Korunanlar: <span className="mono">08_teslim/</span>, <span className="mono">09_arsiv/</span>, <span className="mono">00_brief/</span>, <span className="mono">02_senaryo/</span>, <span className="mono">continuity.json</span>, <span className="mono">STATE.md</span>, <span className="mono">onaylar.json</span>.
              </p>
              {disk && !disk.final_var && (
                <div className="banner-warn" style={{ marginTop: 8, marginBottom: 0 }}>
                  <span>Dikkat: Bu projede henüz final teslim videosu (08_teslim) yok.</span>
                </div>
              )}
              {disk && disk.temizlenebilir_bayt === 0 && (
                <p className="hint" style={{ marginTop: 6 }}>Temizlenecek ara dosya bulunmuyor.</p>
              )}
            </div>

            <div
              role="radio"
              tabIndex={0}
              aria-checked={mode === 'tum_proje'}
              className={`cleanup-option danger ${mode === 'tum_proje' ? 'active' : ''}`}
              onClick={() => setMode('tum_proje')}
              onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') setMode('tum_proje'); }}
            >
              <div className="cleanup-option-head">
                <strong>2. Tüm Projeyi Sil</strong>
                <span className="gate-badge flag">Tüm klasör</span>
              </div>
              <p className="hint">
                Tüm film klasörü ({formatBytes(disk?.toplam_bayt ?? project.disk_bytes)}) kaldırılır.
              </p>

              {mode === 'tum_proje' && (
                <div className="cleanup-confirm-box" onClick={(e) => e.stopPropagation()}>
                  <label className="cleanup-check">
                    <input
                      type="checkbox"
                      checked={useTrash}
                      onChange={(e) => setUseTrash(e.target.checked)}
                    />
                    <span>Çöp Sepeti&apos;ne taşı (geri alınabilir)</span>
                  </label>
                  {!useTrash && (
                    <div className="banner-danger" style={{ margin: '6px 0 0' }}>
                      <span>Kalıcı olarak silinir, geri alınamaz</span>
                    </div>
                  )}
                  <div style={{ marginTop: 8 }}>
                    <label className="sidebar-label" htmlFor="cleanup-slug-input" style={{ display: 'block' }}>
                      Onay için klasör adını yazın: <span className="mono" style={{ color: 'var(--text-primary)' }}>{project.slug}</span>
                    </label>
                    <input
                      id="cleanup-slug-input"
                      className="input-field mono"
                      placeholder={project.slug}
                      value={confirmSlug}
                      onChange={(e) => setConfirmSlug(e.target.value)}
                      autoComplete="off"
                    />
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="modal-foot">
          <button className="btn btn-ghost" disabled={busy} onClick={onClose}>Vazgeç</button>
          <button
            className={`btn ${mode === 'tum_proje' ? 'btn-danger' : 'btn-primary'}`}
            disabled={!canSubmit}
            onClick={handleConfirm}
          >
            {busy
              ? 'İşleniyor...'
              : mode === 'ara_dosyalar'
                ? 'Ara Dosyaları Temizle'
                : useTrash
                  ? 'Projeyi Çöp Sepeti\'ne Taşı'
                  : 'Kalıcı Olarak Sil'}
          </button>
        </div>
      </div>
    </div>
  );
}
