import { useState } from 'react';
import { apiFetch } from '../../api';
import type { PlanIceAktarSonuc } from '../../lib/story';

interface Props {
  slug: string;
  /** Yazılan anlatımı diske kaydeder (sunucu kayıtlı metni okur). */
  beforeRun: () => Promise<void>;
  notify: (msg: string) => void;
  /** Yazıldıktan sonra hikâye durumu yeniden okunur. */
  onWritten: () => void;
  disabled?: boolean;
}

/** Plan listesi / tam senaryo: özetlemeden plan ve sahne oluşturur. Önce kuru çalıştırma önizlemesi, sonra yönetmen onayıyla yazma. */
export function PlanIceAktar({ slug, beforeRun, notify, onWritten, disabled }: Props) {
  const [preview, setPreview] = useState<PlanIceAktarSonuc | null>(null);
  const [yeniden, setYeniden] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const url = `/api/projects/${slug}/story/plan-ice-aktar`;

  const run = async (yaz: boolean) => {
    setBusy(true);
    setError('');
    try {
      if (!yaz) await beforeRun();
      const r = await apiFetch<PlanIceAktarSonuc>(url, { method: 'POST', body: JSON.stringify({ yaz, ...(yeniden ? { yeniden: true } : {}) }) });
      if (!yaz) { setPreview(r); return; }
      setPreview(null);
      notify(`${r.planlar.length} plan ve ${r.sahneler} sahne yazıldı${r.yedek ? ` (yedek: ${r.yedek})` : ''}. Sahneleri Senaryo sekmesinde okuyup siz onaylayın.`);
      onWritten();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Plan ve sahneler oluşturulamadı';
      setError(msg);
      notify(msg);
    } finally { setBusy(false); }
  };

  return (
    <div className="empty-state col" data-testid="plan-ice-aktar">
      <span className="hint">Metniniz özetlenmeyecek; doğrudan plan ve sahnelere çevrilecek. Önce ne yazılacağını görürsünüz, siz onaylarsınız.</span>
      <label className="hint"><input type="checkbox" checked={yeniden} onChange={(e) => { setYeniden(e.target.checked); setPreview(null); }} /> Var olan plan ve sahnelerin üzerine yaz (yedek alınır)</label>
      <button className="btn btn-primary btn-sm" disabled={disabled || busy} onClick={() => { void run(false); }}>
        {busy && !preview ? 'Hazırlanıyor...' : 'Plan ve sahneleri oluştur (özetlemeden)'}
      </button>
      {error && <p className="hint warn-text" role="alert">{error}</p>}
      {preview && (
        <div className="banner-warn col" role="status">
          <b>Önizleme: {preview.planlar.length} plan, {preview.sahneler} sahne yazılacak</b>
          {preview.planlar.length > 0 && <span className="mono">{preview.planlar.join(', ')}</span>}
          {preview.atlanan.length > 0 ? (
            <ul>{preview.atlanan.map((a) => <li key={a.id}><span className="mono">{a.id}</span>: atlanacak, {a.neden}</li>)}</ul>
          ) : <span className="hint">Atlanan satır yok.</span>}
          {preview.planlar.length === 0 ? <span className="hint warn-text">Yazılacak plan bulunamadı.</span> : (
            <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => { void run(true); }}>
              {busy ? 'Yazılıyor...' : `Onayla ve yaz (${preview.planlar.length} plan)`}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
