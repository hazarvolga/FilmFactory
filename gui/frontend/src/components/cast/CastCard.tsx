import { mediaUrl } from '../../api';
import { enOf, refOf, titleOf, trOf, TUR_ETIKET, type Candidate } from '../../lib/cast';
import { AutoText } from '../AutoText';

interface Props {
  slug: string;
  id: string;
  value: unknown;
  candidates: Candidate[];
  /** Gerçekçilik kritik nesne (sunucudan); tür rozette gösterilir. */
  kritik?: boolean;
  tur?: string;
  busy: string | null;
  working: boolean;
  onTr: (text: string) => void;
  onTrBlur: (text: string) => void;
  onOpen: () => void;
  onPreview: () => void;
}

/** One cast member as a card: big preview first, Turkish text, status, one row of actions. */
export function CastCard({ slug, id, value, candidates, kritik, tur, busy, working, onTr, onTrBlur, onOpen, onPreview }: Props) {
  const ref = refOf(value);
  const shown = ref || candidates[0]?.rel_path || null;
  const tr = trOf(value);
  const status = ref ? 'locked' : candidates.length ? 'pending' : 'none';
  const label = { locked: 'Kilitli', pending: 'Aday seçilmedi', none: 'Önizleme yok' }[status];
  return (
    <article className={`cast-card st-${status}`}>
      <button className="cast-thumb" onClick={onOpen} aria-label={`${id} ayrıntısını aç`}>
        {shown ? <img src={mediaUrl(slug, shown)} alt={`${id} önizleme`} loading="lazy" /> : <span className="hint">Önizleme henüz üretilmedi</span>}
        {working && <span className="cast-working">Üretiliyor…</span>}
      </button>
      <div className="cast-body">
        <div className="cast-head">
          <strong>{titleOf(id, value)}</strong>
          <span className={`cast-chip st-${status}`}>{label}</span>
          {!kritik && (tur === 'hayvan' || tur === 'yaratik') && <span className="cast-chip">{TUR_ETIKET[tur]}</span>}
          {kritik && (
            <span className="cast-chip realism-badge" title="Referans gerçek bir kaynak görselden türetilir">
              Gerçekçilik kritik{tur ? ` · ${TUR_ETIKET[tur] || tur}` : ''}
            </span>
          )}
        </div>
        <AutoText value={tr} placeholder={enOf(value) ? 'Türkçe tarif ekleyin (İngilizce tarif var)' : 'Türkçe tarif: kim, nasıl görünüyor?'}
          aria-label={`${id} Türkçe tarifi`} onChange={(e) => onTr(e.target.value)} onBlur={(e) => onTrBlur(e.target.value)} />
        <div className="cast-actions">
          <button className="btn btn-sm btn-primary" disabled={!!busy} onClick={onPreview}>
            {candidates.length ? 'Yeni aday üret' : 'Önizleme üret'}
          </button>
          <button className="btn btn-sm" disabled={!candidates.length && !ref} onClick={onOpen}>
            {ref ? 'Aç' : candidates.length ? 'Seç ve kilitle' : 'Aç'}
          </button>
        </div>
      </div>
    </article>
  );
}
