import { useState } from 'react';
import { mediaUrl } from '../../api';
import { enOf, refOf, titleOf, trOf, TUR_ETIKET, type Candidate } from '../../lib/cast';
import type { ContinuitySuggestion } from '../../types';
import { AutoText } from '../AutoText';

interface Props {
  slug: string;
  id: string;
  value: unknown;
  candidates: Candidate[];
  /** Gerçekçilik kritik nesne (sunucudan); tür rozette gösterilir. */
  kritik?: boolean;
  tur?: string;
  /** Yalnız nesne kartlarında: 3D .glb kilit yolu ve açı önizlemeleri. */
  isObject?: boolean;
  /** Yalnız mekân kartlarında: 3B geometriyi mevcut bir hero nesneden (ör. amat_kalyonu) miras alma. */
  sourceObjectOptions?: string[];
  kaynakNesne?: string | null;
  bolge?: string | null;
  onSourceObjectChange?: (kaynakNesne: string, bolge: string) => void;
  glbRelPath?: string | null;
  glbPreviews?: string[];
  cutoutUrl?: string | null;
  glbWorking?: boolean;
  onGenerateGlb?: () => void;
  onUploadGlb?: (file: File) => void;
  onInspectGlb?: () => void;
  onInspectCutout?: () => void;
  /** Görseli büyük pencerede (lightbox) aç. */
  onZoom?: () => void;
  /** Kartın .glb'si varsa: Blender'da aç ve düzenlenmiş çıkışı geri al. */
  onOpenBlender?: () => void;
  onTakeBlender?: () => void;
  /** AI ile Öner durumu ve dönen 3 öneri. */
  suggesting?: boolean;
  suggestions?: ContinuitySuggestion[];
  onSuggest?: () => void;
  onApplySuggestion?: (suggestion: ContinuitySuggestion) => void;
  onDismissSuggestions?: () => void;
  busy: string | null;
  working: boolean;
  onTr: (text: string) => void;
  onTrBlur: (text: string) => void;
  onOpen: () => void;
  onPreview: () => void;
  onDelete?: () => void;
  /** Karar Odası: kayıt zincirin önerisinden geldi ve henüz kaydedilmedi ("Taslaktan" rozeti). */
  taslak?: boolean;
  /** Karar Odası: İngilizce tarifi doğrudan düzenleme alanı (verilmezse eski görünüm). */
  onEn?: (text: string) => void;
}

/** One cast member as a card: big preview first, Turkish text, status, one row of actions. */
export function CastCard({
  slug,
  id,
  value,
  candidates,
  kritik,
  tur,
  isObject,
  sourceObjectOptions,
  kaynakNesne,
  bolge,
  onSourceObjectChange,
  glbRelPath,
  glbPreviews,
  cutoutUrl,
  glbWorking,
  onGenerateGlb,
  onUploadGlb,
  onInspectGlb,
  onInspectCutout,
  onZoom,
  onOpenBlender,
  onTakeBlender,
  suggesting,
  suggestions,
  onSuggest,
  onApplySuggestion,
  onDismissSuggestions,
  busy,
  working,
  onTr,
  onTrBlur,
  onOpen,
  onPreview,
  onDelete,
  taslak,
  onEn,
}: Props) {
  const [confirmDel, setConfirmDel] = useState(false);
  const ref = refOf(value);
  const shown = ref || candidates[0]?.rel_path || null;
  const tr = trOf(value);
  const status = ref ? 'locked' : candidates.length ? 'pending' : 'none';
  const label = { locked: 'Kilitli', pending: 'Aday seçilmedi', none: 'Önizleme yok' }[status];
  // Görsele tıklamak büyük pencereyi açar; ayrıntı çekmecesi başlıktan ve "Aç" düğmesinden açılır.
  const zoomable = Boolean(onZoom && shown);
  return (
    <article className={`cast-card st-${status}`}>
      <button
        type="button"
        className={`cast-thumb ${zoomable ? 'is-zoom' : ''}`}
        onClick={zoomable ? onZoom : onOpen}
        aria-label={zoomable ? `${id} görselini büyük pencerede aç` : `${id} ayrıntısını aç`}
      >
        {shown ? <img src={mediaUrl(slug, shown)} alt={`${id} önizleme`} loading="lazy" /> : <span className="hint">Önizleme henüz üretilmedi</span>}
        {zoomable && <span className="zoom-hint" aria-hidden="true">⤢ Büyüt</span>}
        {(working || glbWorking) && <span className="cast-working">{glbWorking ? '3D üretiliyor…' : 'Üretiliyor…'}</span>}
      </button>
      <div className="cast-body">
        <div className="cast-head">
          <button type="button" className="cast-title-btn" onClick={onOpen} aria-label={`${id} ayrıntılarını ve adaylarını aç`}>
            <strong>{titleOf(id, value)}</strong>
          </button>
          <span className={`cast-chip st-${status}`}>{label}</span>
          {taslak && <span className="cast-chip st-pending">Taslaktan</span>}
          {glbRelPath && (
            <button
              type="button"
              className={`cast-chip st-glb ${onInspectGlb ? 'is-clickable' : ''}`}
              title={`${glbRelPath} — İnteraktif 3D İnceleyiciyi aç`}
              onClick={onInspectGlb}
            >
              3D Kilitli (.glb)
            </button>
          )}
          {!kritik && (tur === 'hayvan' || tur === 'yaratik') && <span className="cast-chip">{TUR_ETIKET[tur]}</span>}
          {kritik && (
            <span className="cast-chip realism-badge" title="Referans gerçek bir kaynak görselden türetilir">
              Gerçekçilik kritik{tur ? ` · ${TUR_ETIKET[tur] || tur}` : ''}
            </span>
          )}
        </div>
        <AutoText
          value={tr}
          placeholder={enOf(value) ? 'Türkçe tarif ekleyin (İngilizce tarif var)' : 'Türkçe tarif: kim, nasıl görünüyor?'}
          aria-label={`${id} Türkçe tarifi`}
          onChange={(e) => onTr(e.target.value)}
          onBlur={(e) => onTrBlur(e.target.value)}
        />
        {onEn && (
          <details className="cast-en">
            <summary className="hint">İngilizce tarif</summary>
            <AutoText value={enOf(value)} aria-label={`${id} İngilizce tarifi`} placeholder="Boş bırakırsanız Türkçe tariften çevrilir"
              onChange={(e) => onEn(e.target.value)} />
          </details>
        )}

        {sourceObjectOptions && sourceObjectOptions.length > 0 && onSourceObjectChange && (
          <div className="actions-row" style={{ gap: 6, flexWrap: 'wrap', alignItems: 'center', marginTop: 4 }}>
            <span className="hint" style={{ fontSize: 11 }}>3B Kaynak:</span>
            <select
              className="input-field"
              aria-label={`${id} 3B kaynak nesne`}
              style={{ width: 'auto', padding: '2px 6px', fontSize: 12 }}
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
                aria-label={`${id} 3B bölge`}
                style={{ width: 'auto', padding: '2px 6px', fontSize: 12 }}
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
        )}

        {suggestions && suggestions.length > 0 && (
          <div className="cast-suggest-box">
            <div className="cast-suggest-head">
              <span className="hint">AI Önerileri (uygulamak için seçin)</span>
              {onDismissSuggestions && (
                <button
                  type="button"
                  className="btn btn-ghost btn-sm"
                  style={{ padding: '1px 6px' }}
                  onClick={onDismissSuggestions}
                  aria-label="Önerileri kapat"
                >
                  ×
                </button>
              )}
            </div>
            <div className="cast-suggest-list">
              {suggestions.map((s, idx) => (
                <button
                  key={`${s.title_tr}-${idx}`}
                  type="button"
                  className="cast-suggest-item"
                  onClick={() => onApplySuggestion?.(s)}
                  title={s.desc_en}
                >
                  <strong>{s.title_tr}</strong>
                  <span>{s.desc_tr}</span>
                </button>
              ))}
            </div>
          </div>
        )}

        {((glbPreviews && glbPreviews.length > 0) || cutoutUrl) && (
          <div
            className={`cast-glb-previews ${onInspectGlb ? 'is-clickable' : ''}`}
            aria-label={`${id} 3D açı önizlemeleri`}
            title={onInspectGlb ? 'İnteraktif 3D İnceleyiciyi aç' : undefined}
            onClick={onInspectGlb}
          >
            {cutoutUrl && (
              <button
                type="button"
                className="cast-cutout-btn"
                style={{ padding: 0, border: 'none', background: 'none', cursor: 'pointer', flex: '0 0 auto' }}
                title="3B kesim (.cutout.png)"
                aria-label={`${id} 3B kesim (.cutout.png)`}
                onClick={(e) => {
                  e.stopPropagation();
                  onInspectCutout?.();
                }}
              >
                <img
                  src={cutoutUrl.startsWith('/') ? cutoutUrl : mediaUrl(slug, cutoutUrl)}
                  alt={`${id} 3B kesim (.cutout.png)`}
                  loading="lazy"
                  title="3B kesim (.cutout.png)"
                />
              </button>
            )}
            {(glbPreviews || []).slice(0, 6).map((rel) => (
              <img
                key={rel}
                src={mediaUrl(slug, rel)}
                alt={`${id} 3D açı`}
                loading="lazy"
                title={rel.split('/').pop()}
              />
            ))}
          </div>
        )}

        <div className="cast-actions">
          <button className="btn btn-sm btn-primary" disabled={!!busy} onClick={onPreview}>
            {candidates.length ? 'Yeni aday üret' : 'Önizleme üret'}
          </button>
          {onSuggest && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={suggesting}
              onClick={onSuggest}
              title="Film brief'ine göre FLUX'a optimize 3 sinematik tarif öner"
            >
              {suggesting ? 'Öneriliyor…' : '✨ AI ile Öner'}
            </button>
          )}
          {glbRelPath && onInspectGlb && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={onInspectGlb}
              title="Üretilen 3D .glb modelini fareyle 360° döndürerek incele"
            >
              3D İncele
            </button>
          )}
          {onGenerateGlb && (() => {
            const icMekan = !isObject && /\b(kamara|guverte|güverte|tavlon|cabin|deck|room|oda|koridor|salon|interior)\b/i.test(`${id} ${tr} ${enOf(value)}`);
            return (
              <button
                type="button"
                className="btn btn-sm"
                disabled={!!busy || !!glbWorking}
                onClick={onGenerateGlb}
                title={icMekan
                  ? 'İç mekân ve güvertelerde tek kare 3B yerine 3B Set & Kat Planı (Blender) önerilir'
                  : 'Onaylı veya üretilmiş 2D görselden yerel Hunyuan3D ile 3D .glb modeli üret'}
              >
                {glbWorking ? '3D üretiliyor…' : icMekan ? '3D .glb Üret (Blender önerilir)' : '3D .glb Üret'}
              </button>
            );
          })()}
          {glbRelPath && onOpenBlender && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={!!glbWorking}
              onClick={onOpenBlender}
              title="Kartın 3D .glb modelini Blender'da aç; düzenleyince Dosya > Dışa Aktar > glTF ile panodaki yola kaydet"
            >
              Blender'da aç
            </button>
          )}
          {glbRelPath && onTakeBlender && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={!!glbWorking}
              onClick={onTakeBlender}
              title="Blender'dan dışa aktarılan .glb'yi doğrula ve bu karta kilitle (eski sürüm .bak olur)"
            >
              Blender'dan güncelle
            </button>
          )}
          {onUploadGlb && (
            <label
              className="btn btn-sm"
              style={{ cursor: 'pointer' }}
              title="Meshy / Mixamo / Blender animasyonlu veya statik .glb 3B model yükle"
            >
              3D .glb Yükle
              <input
                type="file"
                accept=".glb"
                style={{ display: 'none' }}
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  e.target.value = '';
                  if (f) onUploadGlb(f);
                }}
              />
            </label>
          )}
          <button className="btn btn-sm" disabled={!candidates.length && !ref} onClick={onOpen}>
            {ref ? 'Aç' : candidates.length ? 'Seç ve kilitle' : 'Aç'}
          </button>
          {onDelete && (
            confirmDel ? (
              <span className="actions-row" style={{ gap: 4 }}>
                <button
                  type="button"
                  className="btn btn-sm btn-danger"
                  disabled={!!busy}
                  onClick={() => { setConfirmDel(false); onDelete(); }}
                >
                  Silmeyi Onayla
                </button>
                <button type="button" className="btn btn-sm btn-ghost" onClick={() => setConfirmDel(false)}>
                  Vazgeç
                </button>
              </span>
            ) : (
              <button
                type="button"
                className="btn btn-sm btn-ghost"
                disabled={!!busy}
                onClick={() => setConfirmDel(true)}
                title={`${id} kartını sil`}
              >
                Sil
              </button>
            )
          )}
        </div>
      </div>
    </article>
  );
}
