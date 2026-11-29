import { useRef } from 'react';
import { apiFetch } from '../../api';
import type { Json } from '../../lib/cast';
import { AutoText } from '../AutoText';
import { InfoTip } from '../InfoTip';

interface Props { slug: string; data: Json; emit: (next: Json) => void; notify: (msg: string) => void }

interface Rule { key: string; group: 'cekim' | 'denetim'; title: string; help: string; locks: boolean }

const RULES: Rule[] = [
  { key: 'capture_lock', group: 'cekim', title: 'Kamera dili', help: 'Her planın çekim dili: kamera, lens, ışık.', locks: true },
  { key: 'grade_lock', group: 'cekim', title: 'Renk dili', help: 'Renk ve kontrast. Rengi sonra DaVinci Resolve\'da verirsiniz.', locks: true },
  { key: 'donem', group: 'cekim', title: 'Dönem ve dünya', help: 'Filmin çağı ve dünyası (örn. 1670 İstanbul). Karakter, mekân, nesne ve karelerin hepsine eklenir; modern öğeler girmesin diye.', locks: true },
  { key: 'audio_default', group: 'cekim', title: 'Ses', help: 'Her planda video modeline verilen ses kuralı.', locks: true },
  { key: 'bakis_yonu', group: 'denetim', title: 'Bakış yönü', help: 'Karakterler nereye bakar? Kareler buna göre denetlenir.', locks: false },
  { key: 'anatomi', group: 'denetim', title: 'Anatomi', help: 'Uzuv sayısı ve duruş. Bozuk anatomiyi yakalar.', locks: false },
  { key: 'fizik', group: 'denetim', title: 'Fizik ve eşya', help: 'Dönem eşyaları, mantık hataları, sahte kıvılcım.', locks: false },
];

/** Camera, colour, sound and the three frame checks as cards: Turkish text first, the English prompt text folded away. */
export function RuleCards({ slug, data, emit, notify }: Props) {
  const dRef = useRef(data);
  dRef.current = data;
  const done = useRef<Record<string, string>>({});
  const tr = (k: string) => String((dRef.current.kurallar_tr as Json | undefined)?.[k] ?? '');
  const en = (r: Rule) => {
    if (r.locks) return String(dRef.current[r.key] ?? '');
    const gk = dRef.current.gorsel_kurallar as Json | undefined;
    if (r.key === 'fizik') return String(gk?.fizik ?? gk?.prop_fizik ?? '');
    return String(gk?.[r.key] ?? '');
  };

  const patch = (r: Rule, p: { tr?: string; en?: string }) => {
    const d = dRef.current;
    let next: Json = d;
    if (p.tr !== undefined) next = { ...next, kurallar_tr: { ...((d.kurallar_tr as Json) || {}), [r.key]: p.tr } };
    if (p.en !== undefined) {
      next = r.locks ? { ...next, [r.key]: p.en } : { ...next, gorsel_kurallar: { ...((d.gorsel_kurallar as Json) || {}), [r.key]: p.en } };
    }
    emit(next);
  };

  const call = async (text: string, mode: 'rule2en' | 'en2tr') =>
    (await apiFetch<{ text: string }>(`/api/projects/${slug}/cast/translate`, {
      method: 'POST', body: JSON.stringify({ text, mode, kind: 'kural' }),
    })).text;

  const sync = async (r: Rule, text: string) => {
    if (!text.trim() || done.current[r.key] === text || (!tr(r.key) && text === en(r))) return;
    try {
      const e = await call(text, 'rule2en');
      done.current[r.key] = text;
      patch(r, { en: e });
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Çeviri yapılamadı');
    }
  };

  const missing = RULES.filter((r) => !tr(r.key) && en(r));
  const fill = async () => {
    for (const r of missing) {
      try {
        const t = await call(en(r), 'en2tr');
        done.current[r.key] = t;
        patch(r, { tr: t });
      } catch (err: unknown) {
        notify(err instanceof Error ? err.message : 'Türkçe karşılık üretilemedi');
        return;
      }
    }
  };

  const card = (r: Rule) => (
    <article key={r.key} className={`rule-card ${r.group}`}>
      <h3>{r.title}<InfoTip text={en(r)} /></h3>
      <p className="hint">{r.help}</p>
      <AutoText value={tr(r.key) || en(r)} placeholder={en(r) ? 'Türkçe karşılığı için "Türkçe göster" deyin' : 'Türkçe yazın'} aria-label={`${r.title} Türkçe`}
        onChange={(e) => patch(r, { tr: e.target.value })} onBlur={(e) => sync(r, e.target.value)} />
    </article>
  );

  return (
    <section className="panel">
      <div className="panel-title">
        <span>Çekim dili ve kare denetimi</span>
        {missing.length > 0 && <button className="btn btn-sm" onClick={fill}>Türkçe göster ({missing.length})</button>}
      </div>
      <p className="hint">Filmin her karesine uygulanan görsel dil ve üretilen karelerin denetlendiği üç kural. Varsayılanlar hazır; Türkçe yazıp değiştirebilirsiniz.</p>
      <h4 className="rule-group">Çekim dili</h4>
      <div className="rule-grid">{RULES.filter((r) => r.group === 'cekim').map(card)}</div>
      <h4 className="rule-group">Kare denetimi: üretilen kare bu kurallara uymazsa uyarılır</h4>
      <div className="rule-grid">{RULES.filter((r) => r.group === 'denetim').map(card)}</div>
    </section>
  );
}
