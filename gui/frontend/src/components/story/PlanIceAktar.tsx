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
  /** Plan ve sahneler zaten aktarıldı: ana düğme yerine kapalı bir "Yeniden aktar" bölümü gösterilir. */
  aktarildi?: boolean;
}

/** Plan listesi / tam senaryo: özetlemeden plan ve sahne oluşturur. Önce kuru çalıştırma önizlemesi, sonra yönetmen onayıyla yazma. */
export function PlanIceAktar({ slug, beforeRun, notify, onWritten, disabled, aktarildi = false }: Props) {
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
      setYeniden(false);      // üzerine yaz seçeneği tek seferliktir: bir sonraki tıkta yanlışlıkla ezme olmasın
      notify(`${r.planlar.length} plan ve ${r.sahneler} sahne yazıldı${r.yedek ? ` (yedek: ${r.yedek})` : ''}. Sahneleri Senaryo sekmesinde okuyup siz onaylayın.`);
      onWritten();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Plan ve sahneler oluşturulamadı';
      setError(msg);
      notify(msg);
    } finally { setBusy(false); }
  };

  const aktarSatiri = (dugmeSinifi: string) => (
    <div className="plan-ice-satir">
      <button className={dugmeSinifi} disabled={disabled || busy} onClick={() => { void run(false); }}>
        {busy && !preview ? 'Hazırlanıyor...' : 'Plan ve sahneleri oluştur (özetlemeden)'}
      </button>
      <label className="hint"><input type="checkbox" checked={yeniden} onChange={(e) => { setYeniden(e.target.checked); setPreview(null); }} /> Var olanların üzerine yaz (yedek alınır)</label>
    </div>
  );

  return (
    <div className="empty-state col" data-testid="plan-ice-aktar">
      {aktarildi ? (
        <>
          <span className="hint" data-testid="plan-aktarildi">Plan ve sahneler aktarıldı. Sahneleri &quot;Sahneler ve senaryo&quot; sekmesinde okuyup onaylayın.</span>
          <details className="yeniden-aktar">
            <summary>Yeniden aktar (var olanların üzerine yazar)</summary>
            {aktarSatiri('btn btn-sm')}
          </details>
        </>
      ) : aktarSatiri('btn btn-primary btn-sm')}
      <span className="hint">Önce ne yazılacağını görürsünüz, siz onaylarsınız.</span>
      {error && <p className="hint warn-text" role="alert">{error}</p>}
      {preview && (
        <div className="banner-warn col" role="status">
          <b>Önizleme: {preview.planlar.length} plan, {preview.sahneler} sahne yazılacak</b>
          {preview.planlar.length > 0 && <span className="mono">{preview.planlar.join(', ')}</span>}
          {preview.atlanan.length > 0 ? (
            <ul>{preview.atlanan.map((a) => <li key={a.id}><span className="mono">{a.id}</span>: atlanacak, {a.neden}</li>)}</ul>
          ) : <span className="hint">Atlanan satır yok.</span>}
          {preview.planlar.length === 0 && preview.sahneler === 0 ? (
            <span className="hint warn-text">Aktarılacak yeni plan ya da sahne yok.{preview.atlanan.length === 0 && ' Her şey zaten aktarılmış.'}</span>
          ) : (
            <button className="btn btn-primary btn-sm" disabled={busy} onClick={() => { void run(true); }}>
              {busy ? 'Yazılıyor...' : `Onayla ve yaz (${preview.planlar.length} plan, ${preview.sahneler} sahne)`}
            </button>
          )}
        </div>
      )}
    </div>
  );
}
