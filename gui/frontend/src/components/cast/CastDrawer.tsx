import { useEffect, useState } from 'react';
import { mediaUrl } from '../../api';
import { enOf, refOf, trOf, type Candidate } from '../../lib/cast';
import { AutoText } from '../AutoText';

interface Props {
  slug: string;
  id: string;
  value: unknown;
  candidates: Candidate[];
  busy: string | null;
  onClose: () => void;
  onPreview: () => void;
  onRevise: (dosya: string, note: string) => Promise<void>;
  onLock: (dosya: string) => Promise<void>;
  onUnlock: () => Promise<void>;
  onDelete: () => void;
  onTr: (text: string) => void;
  onTrBlur: (text: string) => void;
}

/** Side drawer: candidates side by side, a Turkish revision note, lock. */
export function CastDrawer({ slug, id, value, candidates, busy, onClose, onPreview, onRevise, onLock, onUnlock, onDelete, onTr, onTrBlur }: Props) {
  const ref = refOf(value);
  const [sel, setSel] = useState<string>(ref || candidates[0]?.rel_path || '');
  const [note, setNote] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const first = candidates[0]?.rel_path;
  useEffect(() => { if (!sel || !candidates.some((c) => c.rel_path === sel)) setSel(ref || first || ''); }, [candidates, sel, ref, first]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <>
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-label={`${id} kadro ayrıntısı`}>
        <div className="drawer-head">
          <h2>{id.replace(/_/g, ' ')}</h2>
          <button className="btn btn-ghost btn-sm" onClick={onClose}>Kapat</button>
        </div>

        {sel ? <img className="drawer-main" src={mediaUrl(slug, sel)} alt={`${id} seçili aday`} />
          : <div className="drawer-main empty"><span className="hint">Henüz aday yok. "Yeni aday üret" ile başlayın.</span></div>}

        {candidates.length > 0 && (
          <div className="cand-strip" role="listbox" aria-label="Adaylar">
            {candidates.map((c) => (
              <button key={c.rel_path} role="option" aria-selected={c.rel_path === sel}
                className={`cand ${c.rel_path === sel ? 'on' : ''} ${c.rel_path === ref ? 'locked' : ''}`} onClick={() => setSel(c.rel_path)}>
                <img src={mediaUrl(slug, c.rel_path)} alt={c.name} loading="lazy" />
                <span>{c.rel_path === ref ? 'Kilitli' : c.revize ? 'Revize' : 'Aday'}</span>
              </button>
            ))}
          </div>
        )}

        <div className="drawer-row">
          <label htmlFor="cast-tr">Türkçe tarif</label>
          <AutoText id="cast-tr" value={trOf(value)} onChange={(e) => onTr(e.target.value)} onBlur={(e) => onTrBlur(e.target.value)} />
          <span className="hint">Metni değiştirirseniz yeni bir aday üretin. Önceki adaylar silinmez.</span>
        </div>

        <div className="drawer-row">
          <label htmlFor="cast-note">Revize isteği (Türkçe)</label>
          <AutoText id="cast-note" value={note} placeholder="örnek: sakalı daha kısa olsun, kaftan koyu kırmızı"
            onChange={(e) => setNote(e.target.value)} />
          <button className="btn btn-sm" disabled={!!busy || !note.trim() || !sel}
            onClick={async () => { await onRevise(sel, note); setNote(''); }}>
            Bu notla yeniden üret
          </button>
          <span className="hint">Seçili adaydan düzenleme yapılır; yeni görsel yeni aday olarak eklenir.</span>
        </div>

        <div className="drawer-actions">
          <button className="btn btn-sm" disabled={!!busy} onClick={onPreview}>Yeni aday üret</button>
          {ref && ref === sel
            ? <button className="btn btn-sm btn-ghost" disabled={!!busy} onClick={() => onUnlock()}>Kilidi aç</button>
            : <button className="btn btn-primary" disabled={!!busy || !sel} onClick={() => onLock(sel)}>Kilitle: bu referans olsun</button>}
        </div>
        {ref && <p className="hint">Kilitli: keyframe üretimi bu görseli referans alır. Kilidi açmak adayları silmez.</p>}

        <details className="drawer-row">
          <summary>Modelin gördüğü İngilizce tarif</summary>
          <p className="mono hint">{enOf(value) || 'Henüz yok (Türkçe tarif yazınca çevrilir).'}</p>
        </details>
        <div className="drawer-foot">
          {confirmDelete
            ? <><span className="hint">Kayıt listeden kalkar, dosyalar durur.</span>
                <button className="btn btn-sm btn-danger" onClick={onDelete}>Evet, sil</button>
                <button className="btn btn-sm btn-ghost" onClick={() => setConfirmDelete(false)}>Vazgeç</button></>
            : <button className="btn btn-sm btn-ghost" onClick={() => setConfirmDelete(true)}>Bu kaydı sil</button>}
        </div>
      </aside>
    </>
  );
}
