import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { apiFetch } from '../api';
import { onTablistKeyDown, rovingTabIndex } from '../lib/tabKeys';
import { DURUM_ETIKET, durumClass, yapisalMi, type Story, type Suggestion } from '../lib/story';
import { AutoText } from './AutoText';
import { LinksTab } from './story/LinksTab';
import { PlanIceAktar } from './story/PlanIceAktar';
import { ScenarioTab } from './story/ScenarioTab';

interface Props {
  slug: string;
  /** The story text as typed now; saved before the synopsis is written. */
  anlatim: string;
  refreshTick?: number;
  notify: (msg: string) => void;
  /** Increases when the brief draft finished: writes the synopsis straight away when there is none. */
  trigger: number;
  /** Adds an entity the screenplay mentions to the continuity form (saved in the Görsel süreklilik tab). */
  onAddEntity: (s: Suggestion) => void | Promise<void>;
  /** Opens the Görsel süreklilik tab. */
  onGoContinuity: () => void;
  /** Called when story state changes (e.g., synopsis/screenplay approved) so PilotBar refreshes. */
  onChanged?: () => void;
  /** Hikâye durumu her güncellendiğinde (üst sekme rozeti bayat kalmasın). */
  onStory?: (s: Story) => void;
  /** Dışarıdan sekme isteği (adım şeridi, başlıktaki ana eylem); `n` her istekte artar. */
  tabIstegi?: { tab: HikayeSekme; n: number } | null;
  /** Anlatım sekmesinin içeriği (metin kutusu); yoksa kısa bir yönlendirme gösterilir. */
  anlatimPaneli?: ReactNode;
  /** Gömülü kullanım (akış sayfası): tam şerit gizlenir, yalnız `tabIstegi` sekmesi gösterilir. Senaryo adımında
   * şerit yalnız Senaryo ↔ Kontroller ile çıkar (varsayılan Senaryo, seçim yerel durumda). */
  sekmeKilitli?: boolean;
}

export type HikayeSekme = 'anlatim' | 'sinopsis' | 'senaryo' | 'baglanti';
const SENARYO_GRUBU: readonly HikayeSekme[] = ['senaryo', 'baglanti'];

/** Story chain on the right of the brief: synopsis now, screenplay and links next. Each link is approved by the director. */
export function StoryPanel({ slug, anlatim, refreshTick = 0, notify, trigger, onAddEntity, onGoContinuity, onChanged, onStory, tabIstegi, anlatimPaneli, sekmeKilitli = false }: Props) {
  const [secilenTab, setTab] = useState<HikayeSekme>('anlatim');
  const senaryoKilidi = sekmeKilitli && tabIstegi?.tab === 'senaryo';
  const tab: HikayeSekme = senaryoKilidi ? (SENARYO_GRUBU.includes(secilenTab) ? secilenTab : 'senaryo')
    : sekmeKilitli && tabIstegi ? tabIstegi.tab : secilenTab;
  const sekmeDokunuldu = useRef(false);
  const secTab = (t: HikayeSekme) => { sekmeDokunuldu.current = true; setTab(t); };
  const [story, setStory] = useState<Story | null>(null);
  // Kontroller (bağlantı denetimi) açılır bölümde: yalnız açılınca bağlanır ve sunucuya sorar.
  const [kontrolAcik, setKontrolAcik] = useState(false);
  const [text, setText] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [note, setNote] = useState('');
  const base = `/api/projects/${slug}`;
  const last = useRef(trigger);

  const apply = (s: Story) => { setStory(s); setText(s.sinopsis_metin); onStory?.(s); };
  // Arka plan yenilemesi (refreshTick, odak) kaydedilmemiş sinopsis düzenlemesini ezmez; yalnız durum güncellenir.
  const metinRef = useRef(text);
  metinRef.current = text;
  const hikayeRef = useRef<Story | null>(null);
  hikayeRef.current = story;
  const arkaUygula = (s: Story) => {
    const onceki = hikayeRef.current;
    const kirli = onceki !== null && metinRef.current.trim() !== onceki.sinopsis_metin.trim();
    setStory(s);
    if (!kirli) setText(s.sinopsis_metin);
    onStory?.(s);
  };
  const load = useCallback(async () => {
    try { arkaUygula(await apiFetch<Story>(`${base}/story`)); } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Hikâye durumu okunamadı');
    }
  }, [base, notify]);
  useEffect(() => { void load(); }, [load, refreshTick]);
  useEffect(() => { if (tabIstegi) secTab(tabIstegi.tab); }, [tabIstegi?.n]); // eslint-disable-line react-hooks/exhaustive-deps
  // Sahneler zaten varsa (plan listesi, yazılmış senaryo) ilk bakılacak yer sahne listesidir; kullanıcı sekme seçtiyse dokunma.
  useEffect(() => {
    if (!story || sekmeDokunuldu.current) return;
    if (story.senaryo.sahne > 0) { sekmeDokunuldu.current = true; setTab('senaryo'); }
  }, [story]);

  const saveAnlatim = async () => {
    if (anlatim.trim()) await apiFetch(`${base}/brief/anlatim`, { method: 'PUT', body: JSON.stringify({ metin: anlatim }) });
  };

  const write = useCallback(async (yeniden: boolean) => {
    setBusy('write');
    try {
      await saveAnlatim();
      apply(await apiFetch<Story>(`${base}/story/sinopsis`, { method: 'POST', body: JSON.stringify({ yeniden }) }));
      notify('Sinopsis taslağı yazıldı. Okuyup düzenleyin, sonra onaylayın.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Sinopsis yazılamadı');
    } finally {
      setBusy(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [base, anlatim, notify]);

  // After "Brief'i doldur": write the synopsis at once when none exists yet or the old one is stale.
  useEffect(() => {
    if (trigger === last.current) return;
    last.current = trigger;
    if (story && (story.sinopsis.durum === 'yok' || story.sinopsis.durum === 'bayat')) void write(story.sinopsis.durum === 'bayat');
    else if (story) notify('Mevcut sinopsis korundu. Yeniden yazmak için "Yeniden yaz" deyin.');
  }, [trigger, story, write, notify]);

  const dirty = story !== null && text.trim() !== story.sinopsis_metin.trim();
  const save = async () => {
    setBusy('save');
    try {
      apply(await apiFetch<Story>(`${base}/story/sinopsis`, { method: 'PUT', body: JSON.stringify({ metin: text }) }));
      notify('Sinopsis taslak olarak kaydedildi.');
    } catch (err: unknown) { notify(err instanceof Error ? err.message : 'Kaydedilemedi'); } finally { setBusy(null); }
  };
  const approve = async () => {
    setBusy('approve');
    try {
      apply(await apiFetch<Story>(`${base}/story/sinopsis/approve`, { method: 'POST', body: JSON.stringify({ not_: note }) }));
      setNote('');
      onChanged?.();
      notify('Sinopsis onaylandı.');
    } catch (err: unknown) { notify(err instanceof Error ? err.message : 'Onaylanamadı'); } finally { setBusy(null); }
  };

  const d = story?.sinopsis.durum ?? 'yok';
  const badgeDurum = tab === 'sinopsis' ? d : (story?.senaryo.durum ?? 'yok');
  const activeOnay = tab === 'sinopsis' ? story?.sinopsis.onay : story?.senaryo.onay;
  const isAutoApproved = badgeDurum === 'onayli' && activeOnay?.kaynak === 'otomatik';
  const canWrite = !!anlatim.trim() && !busy;
  const yapisal = yapisalMi(story?.anlatim_tur?.tur);
  const sinopsisAlani = (
    <>
      <AutoText className="story-text" value={text} aria-label="Sinopsis" onChange={(e) => setText(e.target.value)} />
      <div className="actions-row">
        <button className="btn btn-sm" disabled={!canWrite} onClick={() => write(true)}>{yapisal ? 'Özeti yeniden üret' : 'Yeniden yaz'}</button>
        <button className="btn btn-sm" disabled={!dirty || !!busy} onClick={save}>Kaydet</button>
      </div>
      {!yapisal && d !== 'onayli' && d !== 'bayat' && !dirty && (
        <div className="approve-row">
          <AutoText data-onay-notu value={note} placeholder="Onay notu (kendi sözlerinizle): örn. 'akış doğru, ton tutuyor'" aria-label="Onay notu" onChange={(e) => setNote(e.target.value)} />
          <button className="btn btn-primary btn-sm" disabled={!note.trim() || !!busy} onClick={approve}>Sinopsisi onayla</button>
          {/* Hikâye halkalarının onayı yönetmen notuyla kaydedilir (sinema.py hikaye onayla --not); akış onayından farklı. */}
          {!note.trim() && <span className="hint">Onay notu zorunlu: hikâye onayı sizin sözünüzle kaydedilir.</span>}
        </div>
      )}
      {d === 'onayli' && story?.sinopsis.onay && <p className="hint">Onay notu: {story.sinopsis.onay.not}</p>}
    </>
  );
  const sekmeler: readonly (readonly [HikayeSekme, string])[] = yapisal
    ? [['anlatim', 'Anlatım'], ['sinopsis', 'Plan listesi'], ['senaryo', 'Sahneler ve senaryo'], ['baglanti', 'Kontroller']]
    : [['anlatim', 'Anlatım'], ['sinopsis', 'Sinopsis'], ['senaryo', 'Senaryo'], ['baglanti', 'Kontroller']];
  const kontroller = (
    <LinksTab slug={slug} refreshKey={`${story?.senaryo.zaman}|${story?.senaryo.sahne}|${story?.senaryo.durum}`} onAddEntity={onAddEntity}
      senaryoDurum={story?.senaryo.durum ?? 'yok'} onGoContinuity={onGoContinuity} notify={notify} />
  );
  return (
    <section className="panel story-panel-r">
      <div className="panel-title">
        <span>Hikâye</span>
        <span className="actions-row" style={{ gap: 6 }}>
          {isAutoApproved && <span className="cast-chip oto-badge">Otomatik Onay</span>}
          {tab !== 'anlatim' && (
            <span className={`cast-chip ${durumClass(badgeDurum)}`}>
              {DURUM_ETIKET[badgeDurum]}
            </span>
          )}
        </span>
      </div>
      {/* Akışın Senaryo adımında üstte zaten alt sekmeler var: ikinci sekme şeridi yok, Kontroller altta açılır bölüm. */}
      {!sekmeKilitli && <nav className="sub-tabs" role="tablist" aria-label="Hikâye halkaları" onKeyDown={onTablistKeyDown}>
        {sekmeler.filter(([id]) => !senaryoKilidi || SENARYO_GRUBU.includes(id)).map(([id, label]) => (
          <button key={id} role="tab" aria-selected={tab === id} tabIndex={rovingTabIndex(tab === id, true, false)} className={`sub-tab ${tab === id ? 'on' : ''}`} onClick={() => secTab(id)}>
            {label}{id === 'senaryo' && story && story.senaryo.sahne > 0 && <span className="count">{story.senaryo.sahne}</span>}
          </button>
        ))}
      </nav>}

      {tab === 'anlatim' && (anlatimPaneli ?? <p className="hint">Filminizi anlattığınız metin burada düzenlenir.</p>)}
      {tab === 'senaryo' && story && <ScenarioTab slug={slug} story={story} apply={(s) => { apply(s); onChanged?.(); }} notify={notify} onAddEntity={onAddEntity} gomulu={sekmeKilitli} />}
      {tab === 'baglanti' && !senaryoKilidi && kontroller}
      {senaryoKilidi && tab === 'senaryo' && (
        <details className="hikaye-kontroller" onToggle={(e) => setKontrolAcik(e.currentTarget.open)}>
          <summary>Kontroller (bağlantı denetimi)</summary>
          {kontrolAcik && kontroller}
        </details>
      )}
      {tab !== 'sinopsis' ? null : <>
      {!anlatim.trim() && !story?.anlatim.var && <p className="hint">Önce Anlatım sekmesinde filminizi anlatın; sinopsis buradan çıkar.</p>}
      {d === 'bayat' && (
        <div className="banner-warn"><span>Anlatımınız değişti, sinopsis bayat. "Yeniden yaz" deyin ya da metni gözden geçirip "Kaydet" deyin.</span></div>
      )}
      {busy === 'write' && <p className="hint working-line">Sinopsis yazılıyor… yerel model çalışıyor, birkaç on saniye sürebilir.</p>}

      {yapisal && (
        <PlanIceAktar slug={slug} beforeRun={saveAnlatim} notify={notify} disabled={!canWrite} aktarildi={(story?.senaryo.sahne ?? 0) > 0}
          onWritten={() => { void load(); onChanged?.(); }} />
      )}
      {d === 'yok' && busy !== 'write' && yapisal ? (
        <div className="empty-state">
          <span className="hint">İsterseniz metninizden kısa bir özet de üretilebilir. Bu yalnız türetilmiş bir özettir; plan ve sahneler metninizden gelir.</span>
          <button className="btn btn-sm" disabled={!canWrite} onClick={() => write(false)}>İsterseniz kısa özet üret</button>
        </div>
      ) : d === 'yok' && busy !== 'write' ? (
        <div className="empty-state">
          <span className="hint">Anlatımınızdan 150-300 kelimelik bir sinopsis yazılır. Yalnız anlatımda olanlardan; yeni olay uydurmaz. Siz düzenleyip onaylarsınız.</span>
          <button className="btn btn-primary btn-sm" disabled={!canWrite} onClick={() => write(false)}>Sinopsisi yaz</button>
        </div>
      ) : (
        <>
          {yapisal ? (
            <details className="turetilmis-ozet">
              <summary>Türetilmiş kısa özet (zorunlu değil)</summary>
              {sinopsisAlani}
            </details>
          ) : sinopsisAlani}
        </>
      )}
      <p className="hint">Her halka bir öncekine bağlı: sinopsis → senaryo → bağlantılar. Üst değişirse alttakiler "bayat" olur.</p>
      </>}
    </section>
  );
}
