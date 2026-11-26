import { useState } from 'react';
import { apiFetch } from '../api';

interface Props {
  onClose: () => void;
  onCreated: (slug: string) => void;
  notify: (msg: string) => void;
}

const SLUG_RE = /^[a-z0-9][a-z0-9_-]{1,60}$/; // guards.SLUG_RE ile ayni

/** Opens a new film folder through `sinema.py baslat`; the slug becomes the folder name. */
export function NewFilmModal({ onClose, onCreated, notify }: Props) {
  const [slug, setSlug] = useState('');
  const [title, setTitle] = useState('');
  const [busy, setBusy] = useState(false);
  const clean = slug.trim().toLowerCase();
  const valid = SLUG_RE.test(clean);

  const create = async () => {
    setBusy(true);
    try {
      const res = await apiFetch<{ slug: string }>('/api/projects', {
        method: 'POST', body: JSON.stringify({ slug: clean, title: title.trim() }),
      });
      notify(`Yeni film acildi: ${res.slug}`);
      onCreated(res.slug);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Proje olusturulamadi');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label="Yeni film">
      <div className="modal" style={{ maxWidth: 460 }}>
        <div className="modal-head">
          <strong>Yeni film</strong>
          <button className="btn btn-ghost btn-sm" onClick={onClose}>Kapat</button>
        </div>
        <div className="modal-body">
          <label className="sidebar-label" htmlFor="nf-title">Film basligi</label>
          <input id="nf-title" className="input-field" placeholder="ornegin: Yagmur Altinda" value={title}
            onChange={(e) => setTitle(e.target.value)} />
          <label className="sidebar-label" htmlFor="nf-slug">Klasor adi (kucuk harf, rakam, tire ya da alt cizgi)</label>
          <input id="nf-slug" className="input-field mono" placeholder="ornegin: yagmur-altinda" value={slug}
            onChange={(e) => setSlug(e.target.value)} aria-invalid={Boolean(slug) && !valid} />
          {slug && !valid && <p className="hint warn-text">En az 2 karakter; yalniz a-z, 0-9, tire ve alt cizgi.</p>}
        </div>
        <div className="modal-foot">
          <button className="btn btn-ghost" onClick={onClose}>Iptal</button>
          <button className="btn btn-primary" disabled={!valid || busy} onClick={create}>
            {busy ? 'Aciliyor...' : 'Filmi ac'}
          </button>
        </div>
      </div>
    </div>
  );
}
