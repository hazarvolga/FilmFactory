import { useEffect, useState, type ReactNode } from 'react';
import { apiFetch } from '../api';
import { AutoText } from './AutoText';
import { CastGallery } from './cast/CastGallery';
import { RuleCards } from './cast/RuleCards';
import { ContinuitySuggest } from './ContinuitySuggest';
import { LookDnaPanel } from './LookDnaPanel';
import { onTablistKeyDown, rovingTabIndex } from '../lib/tabKeys';

interface Props {
  slug: string;
  text: string;
  onChange: (text: string) => void;
  notify: (msg: string) => void;
  hasBrief: boolean;
  onGoBrief: () => void;
  onSave: () => Promise<boolean>;
  onReload: () => Promise<void>;
  /** Brief'teki en-boy oranı (tek kaynak); Look DNA ipucu olarak gösterilir. */
  aspectHint?: string;
  /** Dışarıdan sekme isteği (yönlendirici akış); `n` her istekte artar. */
  sekmeIstegi?: { tab: string; n: number } | null;
  /** Ton ve stil sekmesinin en üstünde gösterilen ek panel (Brief'in yaratıcı satırları). */
  tonPaneli?: ReactNode;
  /** Gömülü kullanım (akış sayfası): tam şerit gizlenir. `sekmeIstegi` kuralsa yalnız kurallar; bir kimlik grubuysa
   * şerit yalnız kimlik gruplarıyla çıkar (adımın hedefi varsayılan, seçim yerel durumda). */
  sekmeKilitli?: boolean;
}

type Json = Record<string, unknown>;

type Tab = 'characters' | 'locations' | 'objects' | 'time_of_day' | 'rules';
// Sıra: önce dünya ve çekim dili (dönem, kamera, renk, yasaklar: diğer her tarifin girdisi), sonra kimlikler (mekâna bağlı olanlar mekândan sonra).
const TABS: { id: Tab; label: string }[] = [
  { id: 'rules', label: 'Ton ve stil' },
  { id: 'characters', label: 'Karakterler' },
  { id: 'locations', label: 'Mekânlar' },
  { id: 'time_of_day', label: 'Günün saatleri' },
  { id: 'objects', label: 'Nesneler' },
];
const ENTITY_GROUPS: Tab[] = ['characters', 'locations', 'objects', 'time_of_day'];

/** continuity.json as a cast gallery (cards with previews) plus advanced rules; unknown keys are kept as they are. */
export function ContinuityForm({ slug, text, onChange, notify, hasBrief, onGoBrief, onSave, onReload, aspectHint, sekmeIstegi, tonPaneli, sekmeKilitli = false }: Props) {
  const [autoToken, setAutoToken] = useState(0);
  const [userTab, setTab] = useState<Tab | null>(null);
  useEffect(() => {
    if (sekmeIstegi && TABS.some((t) => t.id === sekmeIstegi.tab)) setTab(sekmeIstegi.tab as Tab);
  }, [sekmeIstegi?.n]); // eslint-disable-line react-hooks/exhaustive-deps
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
  const hasEntities = ENTITY_GROUPS.some((g) => Object.keys((d[g] as Json) || {}).length > 0);
  const kilitliTab = sekmeKilitli && sekmeIstegi && TABS.some((t) => t.id === sekmeIstegi.tab) ? (sekmeIstegi.tab as Tab) : null;
  const kimlikKilidi = kilitliTab !== null && ENTITY_GROUPS.includes(kilitliTab);
  const tab: Tab = kimlikKilidi
    ? (userTab && ENTITY_GROUPS.includes(userTab) ? userTab : kilitliTab)
    : kilitliTab ?? userTab ?? (hasEntities ? 'characters' : 'rules');
  const seritSekmeleri = !sekmeKilitli ? TABS : kimlikKilidi ? TABS.filter((t) => ENTITY_GROUPS.includes(t.id)) : [];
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
      {seritSekmeleri.length > 0 && <nav className="sub-tabs" role="tablist" aria-label={sekmeKilitli ? 'Kimlik grupları' : 'Görsel dünya bölümleri'} onKeyDown={onTablistKeyDown}>
        {seritSekmeleri.map((t) => (
          <button key={t.id} role="tab" aria-selected={tab === t.id} tabIndex={rovingTabIndex(tab === t.id, true, false)} className={`sub-tab ${tab === t.id ? 'on' : ''}`} onClick={() => setTab(t.id)}>
            {t.label}
            {t.id !== 'rules' && <span className="count">{Object.keys((d[t.id] as Json) || {}).length}</span>}
          </button>
        ))}
      </nav>}

      <div hidden={tab === 'rules'} className="tab-pane">
        <CastGallery slug={slug} data={d} emit={emit} notify={notify} onSave={onSave} onReload={onReload} autoToken={autoToken}
          tab={tab === 'rules' ? 'characters' : tab} />
      </div>

      <div hidden={tab !== 'rules'} className="tab-pane">
      {tonPaneli}
      <section className="panel never-card">
        <div className="panel-title"><span>Bu filmde hiç görünmemesi gerekenler</span></div>
        <p className="hint">
          Önizleme üretiminde "olmasın" listesine eklenir (örn. kale, elektrik kablosu, modern bina). Yazı, filigran, çift yüz ve fazladan
          baş gibi genel hatalar zaten otomatik engellenir.
        </p>
        <AutoText id="c-never" value={String(d.kacinilacaklar ?? '')} placeholder="örnek: kale, mazgal, elektrik kablosu, modern sokak lambası"
          onChange={(e) => emit({ ...d, kacinilacaklar: e.target.value })} onBlur={(e) => neverEn(e.target.value)} />
        {String(d.kacinilacaklar_en ?? '') && (
          <div className="tag-row" aria-label="Uygulanan liste">
            {String(d.kacinilacaklar_en).split(',').map((t) => t.trim()).filter(Boolean).map((t) => <span key={t} className="tag">{t}</span>)}
          </div>
        )}
      </section>

      <RuleCards slug={slug} data={d} emit={emit} notify={notify} />
      <LookDnaPanel slug={slug} notify={notify} aspectHint={aspectHint} />
      </div>
      {raw}
    </div>
  );
}
