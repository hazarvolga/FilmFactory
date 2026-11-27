import { useState } from 'react';
import { apiFetch } from '../api';

interface Props {
  onClose: () => void;
  onCreated: (slug: string) => void;
  notify: (msg: string) => void;
}

const SLUG_RE = /^[a-z0-9][a-z0-9_-]{1,60}$/; // guards.SLUG_RE ile aynı

const TR_MAP: Record<string, string> = {
  ç: 'c', Ç: 'c', ğ: 'g', Ğ: 'g', ı: 'i', İ: 'i', ö: 'o', Ö: 'o', ş: 's', Ş: 's', ü: 'u', Ü: 'u', â: 'a', î: 'i',
};

function toSlug(raw: string): string {
  return raw
    .replace(/[çÇğĞıİöÖşŞüÜâî]/g, (c) => TR_MAP[c] || c)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60);
}

/** Opens a new film folder through `sinema.py baslat`; the slug becomes the folder name. */
export function NewFilmModal({ onClose, onCreated, notify }: Props) {
  const [slug, setSlug] = useState('');
  const [slugEdited, setSlugEdited] = useState(false);
  const [title, setTitle] = useState('');
  const [busy, setBusy] = useState(false);
  const clean = slug.trim().toLowerCase();
  const valid = SLUG_RE.test(clean);

  const handleTitleChange = (val: string) => {
    setTitle(val);
    if (!slugEdited) {
      setSlug(toSlug(val));
    }
  };

  const handleSlugChange = (val: string) => {
    setSlugEdited(true);
    setSlug(val);
  };

  const create = async () => {
    setBusy(true);
    try {
      const res = await apiFetch<{ slug: string }>('/api/projects', {
        method: 'POST', body: JSON.stringify({ slug: clean, title: title.trim() }),
      });
      notify(`Yeni film açıldı: ${res.slug}`);
      onCreated(res.slug);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Proje oluşturulamadı');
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
          <label className="sidebar-label" htmlFor="nf-title">Film başlığı</label>
          <input id="nf-title" className="input-field" placeholder="örneğin: Yağmur Altında" value={title}
            onChange={(e) => handleTitleChange(e.target.value)} />
          <label className="sidebar-label" htmlFor="nf-slug">Klasör adı (küçük harf, rakam, tire ya da alt çizgi)</label>
          <input id="nf-slug" className="input-field mono" placeholder="örneğin: yagmur-altinda" value={slug}
            onChange={(e) => handleSlugChange(e.target.value)} aria-invalid={Boolean(slug) && !valid} />
          {slug && !valid && <p className="hint warn-text">En az 2 karakter; yalnız a-z, 0-9, tire ve alt çizgi.</p>}
        </div>
        <div className="modal-foot">
          <button className="btn btn-ghost" onClick={onClose}>İptal</button>
          <button className="btn btn-primary" disabled={!valid || busy} onClick={create}>
            {busy ? 'Açılıyor...' : 'Filmi aç'}
          </button>
        </div>
      </div>
    </div>
  );
}
