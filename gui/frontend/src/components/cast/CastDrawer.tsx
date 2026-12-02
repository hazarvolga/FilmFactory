import { useEffect, useState } from 'react';
import { mediaUrl } from '../../api';
import { CharacterKind } from './CharacterKind';
import { GUVENCE_ETIKET, dict, enOf, lightboxItems, refOf, titleOf, trOf, type Candidate, type CastGroup } from '../../lib/cast';
import { AutoText } from '../AutoText';
import { useLightbox } from '../Lightbox';
import { InfoTip } from '../InfoTip';
import { DrawerSources } from './DrawerSources';
import { RealismPanel } from './RealismPanel';
import { ObjectPlans } from './ObjectPlans';

interface Props {
  slug: string;
  group: CastGroup;
  id: string;
  notify: (msg: string) => void;
  onChanged: () => Promise<void>;
  /** Gerçekçilik paneli değişince kadro verisi (rozet dâhil) yenilenir; form yeniden yüklenmez, çekmece açık kalır. */
  onRealismChanged: () => Promise<void>;
  onBeforeRealism: () => Promise<unknown>;
  onApplyDescription: (en: string) => void;
  onFromPhoto: (dosya: string) => Promise<void>;
  /** Karakter türü (yalnız karakterlerde): sunucudaki etkin tür ve yönetmen tarafından açıkça seçilip seçilmediği. */
  karakter?: { tur: string; acik: boolean };
  /** Yalnız mekânlarda: 3B kaynak nesne bağlantısı (ör. amat_kalyonu · Ana güverte). */
  sourceObjectOptions?: string[];
  kaynakNesne?: string | null;
  bolge?: string | null;
  onSourceObjectChange?: (kaynakNesne: string, bolge: string) => void;
  value: unknown;
  candidates: Candidate[];
  busy: string | null;
  locking?: boolean;
  onClose: () => void;
  onPreview: () => void;
  onRevise: (dosya: string, note: string) => Promise<void>;
  onLock: (dosya: string) => Promise<void>;
  onUnlock: () => Promise<void>;
  onDelete: () => void;
  onTr: (text: string) => void;
  onTrBlur: (text: string) => void;
}

const REVISE_PLACEHOLDER: Record<CastGroup, string> = {
  characters: 'örnek: sakalı daha kısa olsun, kaftan koyu kırmızı',
  locations: 'örnek: ışık daha soğuk olsun, duvarlarda ince teknik ızgara ve minimalist mimari',
  objects: 'örnek: mat koyu grafit yüzey, teknik mavi çizgiler daha belirgin, sade grafik düzen',
  time_of_day: 'örnek: gölgeler daha yumuşak, alacakaranlık mavi tonu biraz daha sıcak',
};

/** Side drawer: candidates side by side, a Turkish revision note, lock. */
export function CastDrawer({ slug, group, id, notify, onChanged, onRealismChanged, onBeforeRealism, onApplyDescription, onFromPhoto, karakter, sourceObjectOptions, kaynakNesne, bolge, onSourceObjectChange, value, candidates, busy, locking, onClose, onPreview, onRevise, onLock, onUnlock, onDelete, onTr, onTrBlur }: Props) {
  const ref = refOf(value);
  const [sel, setSel] = useState<string>(ref || candidates[0]?.rel_path || '');
  const lb = useLightbox();
  const [note, setNote] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);
  const first = candidates[0]?.rel_path;
  useEffect(() => { if (!sel || !candidates.some((c) => c.rel_path === sel)) setSel(ref || first || ''); }, [candidates, sel, ref, first]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape' && !document.querySelector('dialog[open]')) onClose(); };   // lightbox açıkken Esc yalnız onu kapatır
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  const openSelected = () => {
    const items = lightboxItems(slug, ref || null, candidates);
    const at = items.findIndex((x) => x.src === mediaUrl(slug, sel));
    lb.open(items, Math.max(at, 0), titleOf(id, value));
  };

  return (
    <>
      <div className="drawer-backdrop" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-label={`${id} kadro ayrıntısı`}>
        <div className="drawer-head">
          <h2>{titleOf(id, value)}</h2>
          <button className="btn btn-ghost btn-sm" onClick={onClose}>Kapat</button>
        </div>

        {lb.node}
        {sel ? (
          <div className="zoomable">
            <img className="drawer-main zoom-img" src={mediaUrl(slug, sel)} alt={`${id} seçili aday`} onClick={openSelected} />
            <button type="button" className="zoom-btn" aria-label={`${id} seçili adayı büyük pencerede aç`} onClick={openSelected}>⤢ Büyüt</button>
          </div>
        )
          : <div className="drawer-main empty"><span className="hint">Henüz aday yok. "Yeni aday üret" ile başlayın.</span></div>}

        {candidates.length > 0 && (
          <div className="cand-strip" role="listbox" aria-label="Adaylar">
            {candidates.map((c) => (
              <button key={c.rel_path} role="option" aria-selected={c.rel_path === sel}
                className={`cand ${c.rel_path === sel ? 'on' : ''} ${c.rel_path === ref ? 'locked' : ''}`} onClick={() => setSel(c.rel_path)}>
                <img src={mediaUrl(slug, c.rel_path)} alt={c.name} loading="lazy" />
                <span>{c.rel_path === ref ? 'Kilitli' : { aday: 'Aday', revize: 'Revize', storyboard: 'Storyboard', foto: 'Fotoğraf', turetilmis: 'Kaynaktan', iskeletten: 'İskeletten' }[c.kind]}</span>
                {c.guvence && <span className={`cast-chip guvence-${c.guvence}`} title={c.kontrol_gerekli ? 'Denetim iki kez tutmadı: gözle kontrol edin' : undefined}>{c.kontrol_gerekli ? 'kontrol gerekli' : GUVENCE_ETIKET[c.guvence]}{c.aci ? ` · ${c.aci.replace('_', ' ')}` : ''}</span>}
              </button>
            ))}
          </div>
        )}

        {group === 'locations' && sourceObjectOptions && sourceObjectOptions.length > 0 && onSourceObjectChange && (
          <div className="drawer-row">
            <label>
              3B Kaynak Nesne (Blender Master Set)
              {kaynakNesne && (
                <span className="cast-chip ok" style={{ marginLeft: 8 }}>
                  3D Kilitli: {kaynakNesne}{bolge ? ` · ${{ guverte: 'Ana güverte', alt_guverte: 'Alt güverte', ic: 'İç mekân', dis: 'Dış / Rıhtım' }[bolge] || bolge}` : ''}
                </span>
              )}
            </label>
            <div className="actions-row" style={{ gap: 8, flexWrap: 'wrap' }}>
              <select
                className="input-field"
                aria-label={`${id} çekmece 3B kaynak nesne`}
                style={{ width: 'auto' }}
                value={kaynakNesne || ''}
                onChange={(e) => onSourceObjectChange(e.target.value, e.target.value ? (bolge || 'guverte') : '')}
              >
                <option value="">Kendi seti</option>
                {sourceObjectOptions.map((oid) => (
                  <option key={oid} value={oid}>{oid}</option>
                ))}
              </select>
              {kaynakNesne && (
                <select
                  className="input-field"
                  aria-label={`${id} çekmece 3B bölge`}
                  style={{ width: 'auto' }}
                  value={bolge || 'guverte'}
                  onChange={(e) => onSourceObjectChange(kaynakNesne, e.target.value)}
                >
                  <option value="guverte">Ana güverte</option>
                  <option value="alt_guverte">Alt güverte</option>
                  <option value="ic">İç mekân</option>
                  <option value="dis">Dış / Rıhtım</option>
                </select>
              )}
            </div>
            <span className="hint">Bu seçim anında kaydedilir. Aşağıdaki "Bunu kilitle" düğmesi 2B görsel plakayı kilitler.</span>
          </div>
        )}

        <div className="drawer-row">
          <label htmlFor="cast-tr">
            Türkçe tarif <InfoTip text={enOf(value)} />
            {String(dict(value).tarif_kaynak || '') === 'otomatik' && (
              <span className="cast-chip oto-badge" style={{ marginLeft: 6 }}>Otomatik zenginleştirildi</span>
            )}
          </label>
          <AutoText id="cast-tr" value={trOf(value)} onChange={(e) => onTr(e.target.value)} onBlur={(e) => onTrBlur(e.target.value)} />
          {Boolean(dict(value).tarif_onceki) && (
            <span className="hint">Önceki kısa tarif: <span className="mono">{String(dict(value).tarif_onceki)}</span></span>
          )}
          {Boolean(dict(value).kontrol_gerekli) && (
            <span className="hint warn-text">Otomatik tür/görsel denetimi geçmedi; referans kilitlenmedi. Adayı kontrol edip elle kilitleyin.</span>
          )}
          <span className="hint">Metni değiştirirseniz yeni bir aday üretin. Önceki adaylar silinmez.</span>
        </div>

        <div className="drawer-row">
          <label htmlFor="cast-note">Revize isteği (Türkçe)</label>
          <AutoText id="cast-note" value={note} placeholder={REVISE_PLACEHOLDER[group]}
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
            ? <button className="btn btn-sm btn-ghost" disabled={!!locking || busy === `${group}/${id}`} onClick={() => onUnlock()}>{locking ? 'Açılıyor…' : 'Kilidi aç'}</button>
            : <button className="btn btn-primary" disabled={!!locking || busy === `${group}/${id}` || !sel} onClick={() => onLock(sel)}>{locking ? 'Kilitleniyor…' : 'Kilitle: bu referans olsun'}</button>}
        </div>
        {ref && <p className="hint">Kilitli: keyframe üretimi bu görseli referans alır. Kilidi açmak adayları silmez.</p>}

        {group === 'characters' && karakter && (
          <CharacterKind slug={slug} id={id} tur={karakter.tur} acik={karakter.acik} disabled={!!busy} notify={notify} onChanged={onChanged} />
        )}
        {group === 'objects' && <RealismPanel slug={slug} id={id} busy={busy} notify={notify} onChanged={onRealismChanged} onBefore={onBeforeRealism} onApplyDescription={onApplyDescription} onFromPhoto={onFromPhoto} />}
        <DrawerSources slug={slug} group={group} id={id} selected={candidates.find((c) => c.rel_path === sel)} busy={busy}
          notify={notify} onChanged={onChanged} onFromPhoto={onFromPhoto} />
        {group === 'objects' && <ObjectPlans slug={slug} id={id} notify={notify} />}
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
