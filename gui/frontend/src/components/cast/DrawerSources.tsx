import { useEffect, useState } from 'react';
import { apiFetch, mediaUrl } from '../../api';
import type { CastGroup, Candidate } from '../../lib/cast';

interface Kf { shot: string; purpose: string; rel_path: string }
interface Props {
  slug: string;
  group: CastGroup;
  id: string;
  selected: Candidate | undefined;
  busy: string | null;
  notify: (msg: string) => void;
  onChanged: () => Promise<void>;
  onFromPhoto: (dosya: string) => Promise<void>;
}

/** Extra sources for a cast entry: approved storyboard frames, a real photo, and (objects) the plans that show it. */
export function DrawerSources({ slug, group, id, selected, busy, notify, onChanged, onFromPhoto }: Props) {
  const [kf, setKf] = useState<{ linked: Kf[]; others: Kf[] } | null>(null);
  const [more, setMore] = useState(false);
  const base = `/api/projects/${slug}/cast/${group}/${id}`;

  useEffect(() => {
    apiFetch<{ linked: Kf[]; others: Kf[] }>(`${base}/keyframes`).then(setKf).catch(() => setKf({ linked: [], others: [] }));
  }, [base]);

  const adopt = async (k: Kf) => {
    try {
      await apiFetch(`${base}/adopt`, { method: 'POST', body: JSON.stringify({ rel_path: k.rel_path }) });
      await onChanged();
      notify(`${k.shot} karesi aday olarak eklendi.`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kare eklenemedi');
    }
  };

  const upload = async (file: File | undefined) => {
    if (!file) return;
    try {
      await apiFetch(`${base}/upload`, { method: 'POST', body: file, headers: { 'Content-Type': file.type || 'application/octet-stream' } });
      await onChanged();
      notify('Fotoğraf eklendi. Seçip "Fotoğrafı referans alarak üret" diyebilirsiniz.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Fotoğraf yüklenemedi');
    }
  };

  const grid = (list: Kf[]) => (
    <div className="kf-grid">
      {list.map((k) => (
        <button key={k.rel_path} className="kf" title={`${k.shot}: ${k.purpose}`} onClick={() => adopt(k)}>
          <img src={mediaUrl(slug, k.rel_path)} alt={k.shot} loading="lazy" />
          <span>{k.shot}</span>
        </button>
      ))}
    </div>
  );

  return (
    <>
      <div className="drawer-row">
        <label>Storyboard&apos;dan al</label>
        <span className="hint">Onaylı keyframe&apos;lerden biri aday olur (özgün kare değişmez). Bu kayıt hangi planlarda geçiyorsa önce onlar.</span>
        {kf && kf.linked.length > 0 && grid(kf.linked)}
        {kf && kf.linked.length === 0 && <span className="hint">Bu kayda bağlı plan yok.</span>}
        {kf && kf.others.length > 0 && (
          <>
            <button className="link-btn" onClick={() => setMore(!more)}>{more ? 'Diğer planları gizle' : `Diğer planlar (${kf.others.length})`}</button>
            {more && grid(kf.others)}
          </>
        )}
      </div>

      <div className="drawer-row">
        <label htmlFor="cast-foto">Gerçek fotoğraf (yer ya da nesne için)</label>
        <span className="hint">Gerçek bir yeri doğru çizdirmek için kendi fotoğrafınızı ekleyin; üretim onun şeklini ve oranlarını referans alır.</span>
        <div className="actions-row">
          <label htmlFor="cast-foto" className="btn btn-sm file-upload-btn">
            Fotoğraf seç (PNG / JPG / WebP)
          </label>
          <input id="cast-foto" className="sr-only" type="file" accept="image/png,image/jpeg,image/webp"
            onChange={(e) => { void upload(e.target.files?.[0]); e.target.value = ''; }} />
          {selected?.kind === 'foto' && (
            <button className="btn btn-sm" disabled={!!busy} onClick={() => onFromPhoto(selected.rel_path)}>
              Seçili fotoğrafı referans alarak üret
            </button>
          )}
        </div>
      </div>
    </>
  );
}
