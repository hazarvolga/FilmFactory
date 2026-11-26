import { useState } from 'react';
import { apiFetch } from '../api';
import { AutoText } from './AutoText';
import { CastGallery } from './cast/CastGallery';
import { ContinuitySuggest } from './ContinuitySuggest';

interface Props {
  slug: string;
  text: string;
  onChange: (text: string) => void;
  notify: (msg: string) => void;
  hasBrief: boolean;
  onGoBrief: () => void;
  onSave: () => Promise<boolean>;
  onReload: () => Promise<void>;
}

type Json = Record<string, unknown>;

const LOCKS: { key: string; label: string; help: string }[] = [
  { key: 'capture_lock', label: 'Kamera dili', help: 'Her karenin çekim dili: kamera, lens hissi, ışık. Her plana eklenir.' },
  { key: 'grade_lock', label: 'Renk dili', help: "Renk ve kontrast. 4K master için nötr kalır, rengi DaVinci Resolve'da verirsiniz." },
  { key: 'audio_default', label: 'Varsayılan ses', help: 'Video modeline her planda verilen ses kuralı (ör. yalnızca ortam sesi).' },
];
const RULES: { key: string; label: string; help: string }[] = [
  { key: 'bakis_yonu', label: 'Bakış yönü kuralı', help: 'Karakterler kameraya mı bakar, işine mi? Üretilen kare bu kurala göre denetlenir.' },
  { key: 'anatomi', label: 'Anatomi kuralı', help: 'Uzuv sayısı ve duruş. Bozuk anatomiyi yakalamak için.' },
  { key: 'fizik', label: 'Fizik ve eşya kuralı', help: 'Havada duran tekerlek, sahte kıvılcım gibi mantık hataları için.' },
];

/** continuity.json as a cast gallery (cards with previews) plus advanced rules; unknown keys are kept as they are. */
export function ContinuityForm({ slug, text, onChange, notify, hasBrief, onGoBrief, onSave, onReload }: Props) {
  const [autoToken, setAutoToken] = useState(0);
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
  const rules = (d.gorsel_kurallar as Json) || {};
  const neverEn = async (tr: string) => {
    if (!tr.trim()) { emit({ ...d, kacinilacaklar: '', kacinilacaklar_en: '' }); return; }
    try {
      const r = await apiFetch<{ text: string }>(`/api/projects/${slug}/cast/translate`, {
        method: 'POST', body: JSON.stringify({ text: tr, mode: 'neg2en', kind: 'karakter' }),
      });
      emit({ ...d, kacinilacaklar: tr, kacinilacaklar_en: r.text });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Çeviri yapılamadı');
    }
  };

  return (
    <div className="brief-form">
      <ContinuitySuggest slug={slug} data={d} onApply={emit} notify={notify} hasBrief={hasBrief} onGoBrief={onGoBrief}
        onAcceptAll={() => setAutoToken((n) => n + 1)} />
      <CastGallery slug={slug} data={d} emit={emit} notify={notify} onSave={onSave} onReload={onReload} autoToken={autoToken} />

      <details className="panel">
        <summary>Gelişmiş: kamera, renk, ses ve kare denetimi kuralları (varsayılanlar hazır)</summary>
        <div className="brief-grid" style={{ marginTop: 12 }}>
          <div className="brief-field wide">
            <label htmlFor="c-never">Bu filmde hiç görünmemesi gerekenler</label>
            <span className="hint">
              Önizleme üretiminde "olmasın" listesine eklenir (örn. kale, elektrik kablosu, modern bina). Yazı, filigran, çift yüz,
              fazladan baş gibi genel hatalar zaten otomatik engellenir.
            </span>
            <AutoText id="c-never" value={String(d.kacinilacaklar ?? '')} placeholder="örnek: kale, mazgal, elektrik kablosu, modern sokak lambası"
              onChange={(e) => emit({ ...d, kacinilacaklar: e.target.value })} onBlur={(e) => neverEn(e.target.value)} />
          </div>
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
