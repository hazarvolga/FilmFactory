import { mediaUrl } from '../api';
import { AutoText } from './AutoText';
import { ContinuitySuggest } from './ContinuitySuggest';

interface Props {
  slug: string;
  text: string;
  onChange: (text: string) => void;
  notify: (msg: string) => void;
  hasBrief: boolean;
  onGoBrief: () => void;
}

type Json = Record<string, unknown>;

const LOCKS: { key: string; label: string; help: string }[] = [
  { key: 'capture_lock', label: 'Kamera dili', help: 'Her karenin çekim dili: kamera, lens hissi, ışık. Her plana eklenir.' },
  { key: 'grade_lock', label: 'Renk dili', help: 'Renk ve kontrast. 4K master için nötr kalır, rengi DaVinci Resolve\'da verirsiniz.' },
  { key: 'audio_default', label: 'Varsayılan ses', help: 'Video modeline her planda verilen ses kuralı (ör. yalnızca ortam sesi).' },
];
const GROUPS: { key: string; label: string; help: string; placeholder: string; ornekId: string; ornekTarif: string }[] = [
  { key: 'characters', label: 'Karakterler', placeholder: 'örnek: yasli_balikci', ornekId: 'yasli_balikci',
    help: 'Filmde görünen kişi ve yaratıklar. Planlar hangi karakterin göründüğünü bu kısa adla belirtir; tarif her karede aynı kalır.',
    ornekTarif: 'elderly fisherman, weathered face, grey beard, yellow raincoat' },
  { key: 'locations', label: 'Mekânlar', placeholder: 'örnek: mutfak_pencere', ornekId: 'mutfak_pencere',
    help: 'Filmin geçtiği yerler. Aynı mekân her planda aynı görünsün diye bir kez tarif edilir.',
    ornekTarif: 'small kitchen with a large window, steamy glass, wooden table' },
  { key: 'time_of_day', label: 'Günün saatleri', placeholder: 'örnek: yagmurlu_sabah', ornekId: 'yagmurlu_sabah',
    help: 'Işığın ve havanın hâli. Aynı saatteki planlar aynı ışığı paylaşır.',
    ornekTarif: 'rainy early morning, soft grey overcast light, cool tones' },
];
const RULES: { key: string; label: string; help: string }[] = [
  { key: 'bakis_yonu', label: 'Bakış yönü kuralı', help: 'Karakterler kameraya mı bakar, işine mi? Üretilen kare bu kurala göre denetlenir.' },
  { key: 'anatomi', label: 'Anatomi kuralı', help: 'Uzuv sayısı ve duruş. Bozuk anatomiyi yakalamak için.' },
  { key: 'fizik', label: 'Fizik ve eşya kuralı', help: 'Havada duran tekerlek, sahte kıvılcım gibi mantık hataları için.' },
];
const ID_RE = /^[a-z0-9_]*$/;

/** Entries are plain text or {description|lock_tokens, ref, stres} (skill `gorsel onayla`); both are edited here. */
function tarifOf(value: unknown): string {
  if (typeof value === 'string') return value;
  if (value && typeof value === 'object') {
    const v = value as Record<string, unknown>;
    return String(v.description ?? v.lock_tokens ?? v.tarif ?? '');
  }
  return '';
}

function withTarif(value: unknown, tarif: string): unknown {
  if (value && typeof value === 'object') {
    const v = value as Record<string, unknown>;
    const key = 'description' in v || !('lock_tokens' in v) ? 'description' : 'lock_tokens';
    return { ...v, [key]: tarif };
  }
  return tarif;
}

function refOf(value: unknown): string | null {
  return value && typeof value === 'object' ? String((value as Record<string, unknown>).ref || '') || null : null;
}

/** continuity.json as a form; unknown keys are kept as they are. Raw JSON stays under "Ham JSON". */
export function ContinuityForm({ slug, text, onChange, notify, hasBrief, onGoBrief }: Props) {
  let data: Json | null = null;
  try {
    const parsed: unknown = JSON.parse(text);
    data = parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? (parsed as Json) : null;
  } catch {
    data = null;
  }
  const emit = (next: Json) => onChange(JSON.stringify(next, null, 2));

  const raw = (
    <details className={`panel ${data ? 'detail-only-block' : ''}`} open={!data}>
      <summary>Ham JSON (continuity.json)</summary>
      {!data && <p className="hint warn-text">JSON geçersiz; form gösterilemiyor. Düzeltin ya da kaydetmeyin.</p>}
      <textarea className="input-field mono" rows={16} value={text} onChange={(e) => onChange(e.target.value)}
        aria-label="continuity.json ham metni" spellCheck={false} />
    </details>
  );
  if (!data) return raw;
  const d = data;

  const group = (key: string): [string, unknown][] => Object.entries((d[key] as Json) || {});
  const setGroup = (key: string, entries: [string, unknown][]) => emit({ ...d, [key]: Object.fromEntries(entries) });
  const rules = (d.gorsel_kurallar as Json) || {};

  return (
    <div className="brief-form">
      <ContinuitySuggest slug={slug} data={d} onApply={emit} notify={notify} hasBrief={hasBrief} onGoBrief={onGoBrief} />
      {GROUPS.map((g, gi) => {
        const entries = group(g.key);
        const ids = entries.map(([k]) => k);
        return (
          <section key={g.key} className="panel">
            <div className="panel-title">
              <span>{gi + 1}. {g.label} ({entries.length})</span>
              <button className="btn btn-sm" onClick={() => setGroup(g.key, [...entries, [`yeni_${entries.length + 1}`, '']])}>
                + Ekle
              </button>
            </div>
            <p className="hint">{g.help}</p>
            {entries.length === 0 && (
              <div className="empty-state">
                <span className="hint">Henüz yok. Yukarıdaki "Brief'ten öner" ile doldurabilir ya da örnekle başlayabilirsiniz.</span>
                <button className="btn btn-sm btn-ghost" onClick={() => setGroup(g.key, [[g.ornekId, g.ornekTarif]])}>Örnek ekle</button>
              </div>
            )}
            {entries.map(([id, value], i) => {
              const dup = ids.indexOf(id) !== i;
              const bad = dup || !ID_RE.test(id);
              const tarif = tarifOf(value);
              const ref = refOf(value);
              return (
                <div key={i} className="cont-row">
                  <div className="brief-field">
                    <label htmlFor={`cid-${g.key}-${i}`}>Kısa ad</label>
                    <input id={`cid-${g.key}-${i}`} className="input-field mono" value={id} placeholder={g.placeholder}
                      aria-invalid={bad}
                      onChange={(e) => setGroup(g.key, entries.map((en, j) => (j === i ? [e.target.value, en[1]] : en)))} />
                  </div>
                  <div className="brief-field">
                    <label htmlFor={`ctar-${g.key}-${i}`}>Tarif (İngilizce, kısa)</label>
                    <AutoText id={`ctar-${g.key}-${i}`} value={tarif} placeholder="örnek: elderly fisherman, weathered face, yellow raincoat"
                      onChange={(e) => setGroup(g.key, entries.map((en, j) => (j === i ? [en[0], withTarif(en[1], e.target.value)] : en)))} />
                  </div>
                  <button className="btn btn-sm btn-ghost" aria-label={`${id} sil`}
                    onClick={() => setGroup(g.key, entries.filter((_, j) => j !== i))}>Sil</button>
                  {bad && (
                    <span className="hint warn-text">Kısa ad yalnız küçük harf, rakam ve alt çizgi içermeli ve tekrar etmemeli.</span>
                  )}
                  {ref && (
                    <span className="cont-ref">
                      <img src={mediaUrl(slug, ref)} alt={`${id} referans görseli`} loading="lazy" />
                      <span className="hint">Referans görseli onaylı; keyframe'ler bunu kullanır.</span>
                    </span>
                  )}
                </div>
              );
            })}
          </section>
        );
      })}

      <details className="panel">
        <summary>Gelişmiş: kamera, renk, ses ve kare denetimi kuralları (varsayılanlar hazır)</summary>
        <div className="brief-grid" style={{ marginTop: 12 }}>
          {LOCKS.map((l) => (
            <div key={l.key} className="brief-field wide">
              <label htmlFor={`c-${l.key}`}>{l.label}</label>
              <span className="hint">{l.help}</span>
              <AutoText id={`c-${l.key}`} value={String(d[l.key] ?? '')} onChange={(e) => emit({ ...d, [l.key]: e.target.value })} />
            </div>
          ))}
          {RULES.map((r) => (
            <div key={r.key} className="brief-field wide">
              <label htmlFor={`r-${r.key}`}>{r.label}</label>
              <span className="hint">{r.help}</span>
              <AutoText id={`r-${r.key}`} value={String(rules[r.key] ?? '')}
                onChange={(e) => emit({ ...d, gorsel_kurallar: { ...rules, [r.key]: e.target.value } })} />
            </div>
          ))}
        </div>
      </details>
      {raw}
    </div>
  );
}
