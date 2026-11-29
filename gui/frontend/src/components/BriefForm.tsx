import { useEffect, useRef, useState, type ReactNode } from 'react';
import { apiFetch } from '../api';
import { FIELDS, ensureKurguLine, parseBrief, serializeBrief } from '../lib/brief';
import { AutoText } from './AutoText';
import { InfoTip } from './InfoTip';

export type BriefFormSection = 'anlatim' | 'temel' | 'ayrinti' | 'all';

interface Props {
  slug: string;
  briefMd: string;
  anlatim: string;
  /** Diskten yüklenen son kayıtlı anlatım: ilk yüklemede gereksiz PUT atılmasını önler. */
  savedAnlatim?: string;
  /** Yalnız belirli bir sekmeyi göstermek için; varsayılan 'all' (geriye uyumlu). */
  section?: BriefFormSection;
  onChange: (md: string) => void;
  onAnlatim: (text: string) => void;
  notify: (msg: string) => void;
  /** Called after the story text was saved and the brief draft came back (the story chain starts from there). */
  onDrafted?: () => void;
  /** Rendered between the required and the optional fields (territory and licence) in 'all' mode. */
  afterRequired?: ReactNode;
}

const DRAFT_KEY: Record<string, string> = { yasak: 'yasaklar' };
const MAX_ANLATIM = 30000;
const ANLATIM_KAYIT_GECIKME_MS = 600;
const TONE_VISUAL_KEYS = new Set(['izleyici', 'ton', 'kurgu', 'referans']);
const RULES_KEYS = new Set(['zorunlu', 'yasak']);
const AUDIO_DELIVERY_KEYS = new Set(['ses', 'muzik', 'teslim']);

type AyrintiSubTab = 'ton' | 'kurallar' | 'ses' | 'ozel';

/** Guided brief: tell the film in your own words (sentence to screenplay), check the filled fields, save. */
export function BriefForm({
  slug,
  briefMd: briefMdRaw,
  anlatim,
  savedAnlatim,
  section = 'all',
  onChange,
  onAnlatim,
  notify,
  onDrafted,
  afterRequired,
}: Props) {
  const briefMd = ensureKurguLine(briefMdRaw);
  const [drafting, setDrafting] = useState(false);
  const [drafted, setDrafted] = useState<Set<number>>(new Set());
  const [subTab, setSubTab] = useState<AyrintiSubTab>('ton');
  const rows = parseBrief(briefMd).filter((r) => r.key && r.key !== 'bolge');
  const meta = (key: string) => FIELDS.find((f) => f.key === key)!;
  const required = rows.filter((r) => meta(r.key).required);
  const optional = rows.filter((r) => !meta(r.key).required);
  const missing = required.filter((r) => !r.value.trim());
  // Lines this film's own brief has that the guided form does not know (e.g. AMAT: Görsel Dil, Dil & Ses): kept editable.
  const extra = parseBrief(briefMd).filter((r) => !r.key && r.label);
  const chars = anlatim.length;

  // Yazılan anlatım diske de yazılır (pilot ve süreklilik onu okur): "AI ile Üret"e doğrudan basılınca anlatım kaybolmasın.
  const kayitli = useRef(savedAnlatim ?? anlatim);
  useEffect(() => {
    if (savedAnlatim !== undefined) {
      kayitli.current = savedAnlatim;
    }
  }, [savedAnlatim, slug]);

  const anlatimKaydet = async (metin: string) => {
    if (!metin.trim() || metin === kayitli.current || metin.length > MAX_ANLATIM) return;
    try {
      await apiFetch(`/api/projects/${slug}/brief/anlatim`, { method: 'PUT', body: JSON.stringify({ metin }) });
      kayitli.current = metin;
    } catch {
      /* sessiz: "Brief'i doldur" ve "Brief'i kaydet" aynı metni yine yazar */
    }
  };
  useEffect(() => {
    const t = setTimeout(() => { void anlatimKaydet(anlatim); }, ANLATIM_KAYIT_GECIKME_MS);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [anlatim, slug]);

  const set = (index: number, value: string) => {
    onChange(serializeBrief(briefMd, { [index]: value }));
    if (drafted.has(index)) setDrafted(new Set([...drafted].filter((i) => i !== index)));
  };

  const draft = async () => {
    setDrafting(true);
    try {
      const res = await apiFetch<{ fields: Record<string, string> }>(`/api/projects/${slug}/brief/draft`, {
        method: 'POST', body: JSON.stringify({ cumle: anlatim, kaydet: true }),
      });
      kayitli.current = anlatim;
      const fills: Record<number, string> = {};
      for (const r of rows) {
        const v = res.fields[DRAFT_KEY[r.key] || r.key];
        if (v && !r.value.trim()) fills[r.index] = v;
      }
      onChange(serializeBrief(briefMd, fills));
      setDrafted(new Set(Object.keys(fills).map(Number)));
      notify(`${Object.keys(fills).length} alan dolduruldu. Kontrol edip "Brief'i kaydet" deyin; dolu alanlara dokunulmadı.`);
      onDrafted?.();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Taslak hazırlanamadı');
    } finally {
      setDrafting(false);
    }
  };

  // compact: the required-fields row, where a long field starts one line tall and grows as you type.
  const field = (r: (typeof rows)[number], compact = false) => {
    const m = meta(r.key);
    const id = `brief-${r.index}`;
    const common = {
      id, className: 'input-field', value: r.value, placeholder: r.hint || m.placeholder,
      'aria-invalid': m.required && !r.value.trim(),
    };
    return (
      <div key={r.index} className={`brief-field ${m.long ? 'wide' : ''}`}>
        <div className="brief-label-row">
          <label htmlFor={id}>
            {compact ? r.label.replace(/\s*\(.*\)\s*$/, '') : r.label}
            {m.required && <span className="req" aria-label="zorunlu"> *</span>}
          </label>
          {m.help && <InfoTip text={m.help} label={`${r.label} açıklaması`} prose />}
          {drafted.has(r.index) && <span className="draft-tag">Taslaktan</span>}
        </div>
        {m.long
          ? <AutoText {...common} rows={compact ? 1 : 2} onChange={(e) => set(r.index, e.target.value)} />
          : <input {...common} onChange={(e) => set(r.index, e.target.value)} />}
        {m.options && (
          <div className="chip-row" role="group" aria-label={`${r.label} seçenekleri`}>
            {m.options.map((o) => (
              <button key={o} type="button" className={`chip ${r.value === o ? 'on' : ''}`} aria-pressed={r.value === o}
                onClick={() => set(r.index, o)}>{o}</button>
            ))}
          </div>
        )}
      </div>
    );
  };

  const showAnlatim = section === 'all' || section === 'anlatim';
  const showTemel = section === 'all' || section === 'temel';
  const showAyrinti = section === 'all' || section === 'ayrinti';

  const toneVisualRows = optional.filter((r) => TONE_VISUAL_KEYS.has(r.key));
  const rulesRows = optional.filter((r) => RULES_KEYS.has(r.key));
  const audioDeliveryRows = optional.filter(
    (r) => AUDIO_DELIVERY_KEYS.has(r.key) || (!TONE_VISUAL_KEYS.has(r.key) && !RULES_KEYS.has(r.key)),
  );
  const activeSubTab: AyrintiSubTab = subTab === 'ozel' && extra.length === 0 ? 'ton' : subTab;

  return (
    <div className="brief-form">
      {showAnlatim && (
        <section className="panel story-panel">
          <div className="panel-title"><span>1. Filminizi anlatın</span></div>
          <p className="hint">
            Bir cümle, bir paragraf, sinopsis ya da tam senaryo yazabilir veya yapıştırabilirsiniz. Yerel dil modeli yalnızca
            metinde olanlardan brief alanlarını doldurur; yeni olay uydurmaz. Metniniz filmin klasörüne
            (<span className="mono">00_brief/anlatim.md</span>) kaydedilir ve görsel süreklilik önerisi de ondan beslenir.
          </p>
          <textarea className="input-field story-input" rows={section === 'anlatim' ? 9 : 6} value={anlatim} onChange={(e) => onAnlatim(e.target.value)}
            onBlur={(e) => { void anlatimKaydet(e.target.value); }}
            placeholder="örnek: Yağmurlu bir sabahı anlatan, 10 saniyelik sakin bir YouTube filmi. Kahve, pencere, şehir."
            aria-label="Filmin anlatımı" />
          <div className="actions-row story-actions">
            <span className={`hint mono ${chars > MAX_ANLATIM ? 'warn-text' : ''}`}>{chars.toLocaleString('tr-TR')} / {MAX_ANLATIM.toLocaleString('tr-TR')} karakter</span>
            <span style={{ flex: 1 }} />
            <button className="btn btn-primary" disabled={!anlatim.trim() || drafting || chars > MAX_ANLATIM} onClick={draft}>
              {drafting ? 'Hazırlanıyor...' : "Brief'i doldur"}
            </button>
          </div>
        </section>
      )}

      {showTemel && (
        <section className="panel">
          <div className="panel-title">
            <span>2. Zorunlu bilgileri kontrol edin</span>
            <span className={`gate-badge ${missing.length ? 'flag' : 'pass'}`}>
              {missing.length ? `${missing.length} alan boş` : 'Tamam'}
            </span>
          </div>
          <div className="brief-grid brief-grid-required">{required.map((r) => field(r, true))}</div>
        </section>
      )}

      {section === 'all' && afterRequired}

      {showAyrinti && section === 'ayrinti' && (
        <section className="panel brief-ayrinti-panel">
          <div className="brief-subtabs" role="tablist" aria-label="Yaratıcı ayrıntı alt sekmeleri">
            <button
              type="button"
              role="tab"
              aria-selected={activeSubTab === 'ton'}
              className={`brief-subtab-btn ${activeSubTab === 'ton' ? 'is-active' : ''}`}
              onClick={() => setSubTab('ton')}
            >
              <span>Ton & Görsel</span>
              <span className="brief-tab-badge">
                {toneVisualRows.filter((r) => r.value.trim()).length}/{toneVisualRows.length}
              </span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeSubTab === 'kurallar'}
              className={`brief-subtab-btn ${activeSubTab === 'kurallar' ? 'is-active' : ''}`}
              onClick={() => setSubTab('kurallar')}
            >
              <span>Kurallar</span>
              <span className="brief-tab-badge">
                {rulesRows.filter((r) => r.value.trim()).length}/{rulesRows.length}
              </span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeSubTab === 'ses'}
              className={`brief-subtab-btn ${activeSubTab === 'ses' ? 'is-active' : ''}`}
              onClick={() => setSubTab('ses')}
            >
              <span>Ses, Müzik & Teslimat</span>
              <span className="brief-tab-badge">
                {audioDeliveryRows.filter((r) => r.value.trim()).length}/{audioDeliveryRows.length}
              </span>
            </button>
            {extra.length > 0 && (
              <button
                type="button"
                role="tab"
                aria-selected={activeSubTab === 'ozel'}
                className={`brief-subtab-btn ${activeSubTab === 'ozel' ? 'is-active' : ''}`}
                onClick={() => setSubTab('ozel')}
              >
                <span>Özel Notlar</span>
                <span className="brief-tab-badge">{extra.length}</span>
              </button>
            )}
          </div>

          {activeSubTab === 'ton' && (
            <div className="brief-grid">{toneVisualRows.map((r) => field(r))}</div>
          )}

          {activeSubTab === 'kurallar' && (
            <div className="brief-grid">{rulesRows.map((r) => field(r))}</div>
          )}

          {activeSubTab === 'ses' && (
            <div className="brief-grid">{audioDeliveryRows.map((r) => field(r))}</div>
          )}

          {activeSubTab === 'ozel' && extra.length > 0 && (
            <>
              <p className="hint" style={{ marginBottom: 10 }}>
                Brief dosyanızdaki ek satırlar. Olduğu gibi korunur, buradan düzenleyebilirsiniz.
              </p>
              <div className="brief-grid">
                {extra.map((r) => (
                  <div key={r.index} className="brief-field wide">
                    <label htmlFor={`brief-${r.index}`}>{r.label}</label>
                    <AutoText id={`brief-${r.index}`} value={r.value} onChange={(e) => set(r.index, e.target.value)} />
                  </div>
                ))}
              </div>
            </>
          )}
        </section>
      )}

      {section === 'all' && extra.length > 0 && (
        <section className="panel">
          <div className="panel-title"><span>Bu filme özel notlar ({extra.length})</span></div>
          <p className="hint">Brief dosyanızdaki ek satırlar. Olduğu gibi korunur, buradan düzenleyebilirsiniz.</p>
          <div className="brief-grid">
            {extra.map((r) => (
              <div key={r.index} className="brief-field wide">
                <label htmlFor={`brief-${r.index}`}>{r.label}</label>
                <AutoText id={`brief-${r.index}`} value={r.value} onChange={(e) => set(r.index, e.target.value)} />
              </div>
            ))}
          </div>
        </section>
      )}

      {section === 'all' && (
        <details className="panel brief-optional">
          <summary>İsteğe bağlı ayrıntılar ({optional.filter((r) => r.value.trim()).length}/{optional.length} dolu)</summary>
          <div className="brief-grid">{optional.map((r) => field(r))}</div>
        </details>
      )}
    </div>
  );
}
