import { Fragment, useContext, useEffect, useId, useState, type ReactNode } from 'react';
import { createPortal } from 'react-dom';
import type { AyrintiGorunen } from './BriefForm';
import { apiFetch } from '../api';
import { AutoText } from './AutoText';
import { CastGallery } from './cast/CastGallery';
import { RuleCards } from './cast/RuleCards';
import { ContinuitySuggest } from './ContinuitySuggest';
import { LookDnaPanel } from './LookDnaPanel';
import { LookSekmeleri, useLookSekmesi, type LookSekme } from './LookSekmeleri';
import { onTablistKeyDown, rovingTabIndex } from '../lib/tabKeys';
import { YanPanelHedefi } from './yanPanelHedefi';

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
  /** Brief'in yaratıcı satırları (Anayasa / Kurallar, Ses & Teslimat); tek örnek, görünen sütunu Look sekmesi seçer. */
  tonPaneli?: (gorunen: AyrintiGorunen) => ReactNode;
  /** Mekân master 3B seti, kat planı, Poly Haven: Look'ta kendi sekmesinde, kimlik sekmelerinde altta açılır kutu. */
  gelismisPaneli?: ReactNode;
  /** Dışarıdan yönetilen Look sekmesi (Senaryo & Look üst şeridi): verilince iç LookSekmeleri gizlenir. */
  lookSekme?: LookSekme | null;
  /** Gömülü kullanım (akış sayfası): tam şerit gizlenir. `sekmeIstegi` kuralsa yalnız kurallar; bir kimlik grubuysa
   * şerit yalnız kimlik gruplarıyla çıkar (adımın hedefi varsayılan, seçim yerel durumda). */
  sekmeKilitli?: boolean;
}

type Json = Record<string, unknown>;

type Tab = 'characters' | 'locations' | 'objects' | 'time_of_day' | 'set3d' | 'rules';
// Sıra: önce dünya ve çekim dili (dönem, kamera, renk, yasaklar: diğer her tarifin girdisi), sonra kimlikler (mekâna bağlı olanlar mekândan sonra) ve 3B Set.
const TABS: { id: Tab; label: string }[] = [
  { id: 'rules', label: 'Ton ve stil' },
  { id: 'characters', label: 'Karakterler' },
  { id: 'locations', label: 'Mekânlar' },
  { id: 'time_of_day', label: 'Günün saatleri' },
  { id: 'objects', label: 'Nesneler' },
  { id: 'set3d', label: '3B Set & Kat Planı' },
];
const ENTITY_GROUPS: Tab[] = ['characters', 'locations', 'objects', 'time_of_day'];

/** continuity.json as a cast gallery (cards with previews) plus advanced rules; unknown keys are kept as they are. */
export function ContinuityForm({ slug, text, onChange, notify, hasBrief, onGoBrief, onSave, onReload, aspectHint, sekmeIstegi, tonPaneli, gelismisPaneli, lookSekme: disLookSekme = null, sekmeKilitli = false }: Props) {
  const [autoToken, setAutoToken] = useState(0);
  const [kimlikYukleme, setKimlikYukleme] = useState<'calisiyor' | 'tamam' | 'hata' | null>(null);
  const [oneriDugmeHedef, setOneriDugmeHedef] = useState<HTMLDivElement | null>(null);
  const [yerelLookSekme, setLookSekme] = useLookSekmesi(slug);
  const lookSekme = disLookSekme ?? yerelLookSekme;
  const lookOnek = useId();
  const yanHedef = useContext(YanPanelHedefi);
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
  const kimlikGrubu = gelismisPaneli ? [...ENTITY_GROUPS, 'set3d' as Tab] : ENTITY_GROUPS;
  const kimlikKilidi = kilitliTab !== null && kimlikGrubu.includes(kilitliTab);
  const tab: Tab = kimlikKilidi
    ? (userTab && kimlikGrubu.includes(userTab) ? userTab : kilitliTab)
    : kilitliTab ?? userTab ?? (hasEntities ? 'characters' : 'rules');
  const gorunurTABS = gelismisPaneli ? TABS : TABS.filter((t) => t.id !== 'set3d');
  const seritSekmeleri = !sekmeKilitli ? gorunurTABS : kimlikKilidi ? gorunurTABS.filter((t) => kimlikGrubu.includes(t.id)) : [];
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

  const kimlikModu = sekmeKilitli && tab !== 'rules';
  return (
    <div className="brief-form">
      {seritSekmeleri.length > 0 && <nav className="sub-tabs" role="tablist" aria-label={sekmeKilitli ? 'Kimlik grupları' : 'Görsel dünya bölümleri'} onKeyDown={onTablistKeyDown}>
        {seritSekmeleri.map((t) => {
          const yukSinif = ENTITY_GROUPS.includes(t.id) && kimlikYukleme ? ` durum-${kimlikYukleme}` : '';
          return (
            <Fragment key={t.id}>
              {t.id === 'set3d' && <span className="sub-tab-ayirici" aria-hidden="true" />}
              <button role="tab" aria-selected={tab === t.id} tabIndex={rovingTabIndex(tab === t.id, true, false)}
                aria-busy={(ENTITY_GROUPS.includes(t.id) && kimlikYukleme === 'calisiyor') || undefined}
                className={`sub-tab ${tab === t.id ? 'on' : ''}${yukSinif}`} onClick={() => setTab(t.id)}>
                {t.label}
                {ENTITY_GROUPS.includes(t.id) && <span className="count">{Object.keys((d[t.id] as Json) || {}).length}</span>}
              </button>
            </Fragment>
          );
        })}
        {kimlikModu && <div className="sub-tabs-sag" ref={setOneriDugmeHedef} />}
      </nav>}
      {/* Look üst şeridinde "Tüm Look'u Öner" olduğu için ContinuitySuggest yalnız Süreklilik (veya bağımsız) görünümünde çıkar. */}
      {!disLookSekme && (yanHedef && tab === 'rules' ? createPortal(<ContinuitySuggest slug={slug} data={d} onApply={emit} notify={notify} hasBrief={hasBrief} onGoBrief={onGoBrief}
        onAcceptAll={() => setAutoToken((n) => n + 1)} />, yanHedef) : <ContinuitySuggest slug={slug} data={d} onApply={emit} notify={notify} hasBrief={hasBrief} onGoBrief={onGoBrief}
        yalnizKimlikler={kimlikModu} onYukleme={setKimlikYukleme} dugmeHedef={kimlikModu ? oneriDugmeHedef : null}
        onAcceptAll={() => setAutoToken((n) => n + 1)} />)}

      <div hidden={tab === 'rules' || tab === 'set3d'} className="tab-pane">
        <CastGallery slug={slug} data={d} emit={emit} notify={notify} onSave={onSave} onReload={onReload} autoToken={autoToken}
          tab={tab === 'rules' || tab === 'set3d' ? 'characters' : tab} />
      </div>

      {gelismisPaneli && tab === 'set3d' && (
        <div className="tab-pane">
          <section className="panel">{gelismisPaneli}</section>
        </div>
      )}

      <div hidden={tab !== 'rules'} className="tab-pane look-pane">
      {!disLookSekme && <LookSekmeleri secili={lookSekme} onSec={setLookSekme} panelOnek={lookOnek} />}
      {/* Brief'in yaratıcı satırları tek örnektir (iç durum korunur); hangi sütunun görüneceğini sekme seçer. */}
      <div role="tabpanel" id={`${lookOnek}-${lookSekme === 'kurallar' ? 'kurallar' : 'anayasa'}`} hidden={lookSekme !== 'anayasa' && lookSekme !== 'kurallar'}
        aria-labelledby={`${lookOnek}-sekme-${lookSekme === 'kurallar' ? 'kurallar' : 'anayasa'}`}>
        {tonPaneli?.(lookSekme === 'anayasa' ? 'sol' : lookSekme === 'kurallar' ? 'sag' : 'yok')}
      </div>
      <section className="panel never-card" role="tabpanel" id={`${lookOnek}-yasak`} aria-labelledby={`${lookOnek}-sekme-yasak`} hidden={lookSekme !== 'yasak'}>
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

      <div role="tabpanel" id={`${lookOnek}-cekim`} aria-labelledby={`${lookOnek}-sekme-cekim`} hidden={lookSekme !== 'cekim'}>
        <RuleCards slug={slug} data={d} emit={emit} notify={notify} />
      </div>
      <div role="tabpanel" id={`${lookOnek}-dna`} aria-labelledby={`${lookOnek}-sekme-dna`} hidden={lookSekme !== 'dna'}>
        <LookDnaPanel slug={slug} notify={notify} aspectHint={aspectHint} />
      </div>
      </div>
      {raw}
    </div>
  );
}
