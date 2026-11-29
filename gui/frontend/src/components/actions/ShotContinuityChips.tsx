import { useState } from 'react';
import { apiFetch } from '../../api';
import type { ContinuityOptions, ShotItem, StoryboardData } from '../../types';

interface Props {
  slug: string;
  shot: ShotItem;
  options?: ContinuityOptions;
  showEmptyHint?: boolean;
  notify: (msg: string) => void;
  onUpdated: (storyboard: StoryboardData) => void;
}

/** Click-to-toggle Mekân, Nesneler and Karakterler chips from continuity.json bound directly on a shot. */
export function ShotContinuityChips({ slug, shot, options, showEmptyHint = false, notify, onUpdated }: Props) {
  const [busy, setBusy] = useState(false);
  const locations = options?.locations || [];
  const objects = options?.objects || [];
  const characters = options?.characters || [];
  const linkedProps = shot.props || [];
  const linkedChars = shot.characters || [];
  // Kartı silinmiş kimlikler planda asılı kalabilir; ayrı gösterilir ve tek tıkla kaldırılır.
  const orphanChars = linkedChars.filter((c) => !characters.includes(c));

  if (locations.length === 0 && objects.length === 0 && characters.length === 0 && orphanChars.length === 0) {
    if (!showEmptyHint) return null;
    return (
      <p className="hint" style={{ marginTop: 6 }}>
        Görsel süreklilikte mekân veya nesne eklendiğinde buradan tek tıkla bağlayabilirsiniz.
      </p>
    );
  }

  const patchMeta = async (payload: { location?: string; props?: string[]; characters?: string[] }, label: string) => {
    if (busy) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ storyboard: StoryboardData }>(
        `/api/projects/${slug}/shots/${shot.id}/meta`,
        { method: 'PATCH', body: JSON.stringify(payload) },
      );
      onUpdated(res.storyboard);
      notify(label);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Süreklilik bağlantısı güncellenemedi');
    } finally {
      setBusy(false);
    }
  };

  const toggleLocation = (locId: string) => {
    const next = shot.location === locId ? '' : locId;
    patchMeta(
      { location: next },
      next ? `${shot.id} mekân bağlandı: ${locId}` : `${shot.id} mekân bağlantısı kaldırıldı.`,
    );
  };

  const toggleProp = (objId: string) => {
    const has = linkedProps.includes(objId);
    const next = has ? linkedProps.filter((x) => x !== objId) : [...linkedProps, objId];
    patchMeta(
      { props: next },
      has ? `${shot.id} nesne kaldırıldı: ${objId}` : `${shot.id} nesne bağlandı: ${objId}`,
    );
  };

  const toggleCharacter = (charId: string) => {
    const known = linkedChars.filter((c) => characters.includes(c));
    const has = known.includes(charId);
    const next = has ? known.filter((x) => x !== charId) : [...known, charId];
    patchMeta(
      { characters: next },
      has ? `${shot.id} karakter kaldırıldı: ${charId}` : `${shot.id} karakter bağlandı: ${charId}`,
    );
  };

  const dropOrphans = () => {
    patchMeta(
      { characters: linkedChars.filter((c) => characters.includes(c)) },
      `${shot.id} silinmiş karakter bağı kaldırıldı: ${orphanChars.join(', ')}`,
    );
  };

  return (
    <div className="shot-continuity">
      {(characters.length > 0 || orphanChars.length > 0) && (
        <div className="shot-cont-group">
          <span className="shot-cont-label">Karakterler</span>
          <div className="chip-row">
            {characters.map((ch) => {
              const active = linkedChars.includes(ch);
              return (
                <button
                  key={ch}
                  type="button"
                  disabled={busy}
                  aria-pressed={active}
                  className={`chip cont-chip cont-char ${active ? 'on' : ''}`}
                  title={active ? 'Karakteri plandan kaldırmak için tıklayın' : 'Bu plana karakter olarak bağla'}
                  onClick={() => toggleCharacter(ch)}
                >
                  {ch}
                </button>
              );
            })}
            {orphanChars.map((ch) => (
              <button
                key={`orphan-${ch}`}
                type="button"
                disabled={busy}
                className="chip cont-chip cont-orphan"
                title="Bu karakterin kartı silinmiş; bağı kaldırmak için tıklayın"
                onClick={dropOrphans}
              >
                {ch} (kart silinmiş) ×
              </button>
            ))}
          </div>
        </div>
      )}
      {locations.length > 0 && (
        <div className="shot-cont-group">
          <span className="shot-cont-label">Mekân</span>
          <div className="chip-row">
            {locations.map((loc) => {
              const active = shot.location === loc;
              return (
                <button
                  key={loc}
                  type="button"
                  disabled={busy}
                  aria-pressed={active}
                  className={`chip cont-chip cont-loc ${active ? 'on' : ''}`}
                  title={active ? 'Bağlantıyı kaldırmak için tıklayın' : 'Bu plana mekân olarak bağla'}
                  onClick={() => toggleLocation(loc)}
                >
                  {loc}
                </button>
              );
            })}
          </div>
        </div>
      )}
      {objects.length > 0 && (
        <div className="shot-cont-group">
          <span className="shot-cont-label">Nesneler</span>
          <div className="chip-row">
            {objects.map((obj) => {
              const active = linkedProps.includes(obj);
              return (
                <button
                  key={obj}
                  type="button"
                  disabled={busy}
                  aria-pressed={active}
                  className={`chip cont-chip cont-obj ${active ? 'on' : ''}`}
                  title={active ? 'Nesneyi plandan kaldırmak için tıklayın' : 'Bu plana nesne olarak bağla'}
                  onClick={() => toggleProp(obj)}
                >
                  {obj}
                </button>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
