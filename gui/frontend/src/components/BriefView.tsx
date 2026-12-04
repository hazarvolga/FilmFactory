import { useEffect, useMemo, useRef, useState } from 'react';
import { apiFetch } from '../api';
import { FIELDS, TEMEL_EK_ANAHTAR, aspectFromBrief, ensureKurguLine, parseBrief, serializeBrief } from '../lib/brief';
import { BriefForm, type AyrintiGorunen } from './BriefForm';
import { Blender3DPanel } from './actions/Blender3DPanel';
import { locationIds } from '../lib/continuityIds';
import { ContinuityForm } from './ContinuityForm';
import { ModelsCard } from './ModelsCard';
import { StoryPanel, type HikayeSekme } from './StoryPanel';
import { HikayeUst } from './brief/HikayeUst';
import { slugify, uniqueId } from '../lib/cast';
import { terfiEt } from '../lib/promote';
import type { OneriKaynak, SosyalUygulama, Story, Suggestion } from '../lib/story';
import { sosyalUygulamaMetni } from '../lib/briefTemel';
import { onTablistKeyDown, rovingTabIndex } from '../lib/tabKeys';

interface Props {
  slug: string;
  mode: 'brief' | 'mimari';
  refreshTick?: number;
  onMode: (mode: 'brief' | 'mimari') => void;
  onSaved: () => void;
  /** Pilot çubuğunun kendiliğinden yenilenmesi için: anlatım, hikâye ya da motor/şablon değişti (sekmeyi yeniden yüklemeden). */
  onPilotChanged?: () => void;
  notify: (msg: string) => void;
  /** Kaydedilmemiş brief/süreklilik değişikliği var mı (rehber onay düğmesini bununla engeller). Sayfa kapanınca false döner. */
  onKirli?: (kirli: boolean) => void;
  /**
   * Gömülü Temel bilgiler / Bölge ve lisans: kaydedilmemiş değişiklik varken kaydedici (başarıda true), yokken null.
   * Akışın "Devam →" düğmesi geçmeden önce bunu çağırır; değişiklik unutulup kaybolmaz.
   */
  onKaydedici?: (kaydet: (() => Promise<boolean>) | null) => void;
  /** Yönlendirici akıştan derin bağlantı: hangi alt sekme açılsın (`n` her istekte artar). */
  acilis?: { alt: string; hikaye_sekmesi?: string; look_sekme?: import('./LookSekmeleri').LookSekme; n: number } | null;
  /** Akış sayfasına gömülü: başlık ve sekme şeritleri gizlenir, yalnız `acilis` ile seçilen bölüm gösterilir; Kaydet kalır. */
  gomulu?: boolean;
}

interface BriefPayload {
  brief_md: string;
  anlatim?: string;
  content_line_count: number;
  territory: string[];
  h3_lisans_kabul: boolean;
  h3_gerekli?: boolean;
  brief_gate_error: string;
  h3_gate_error: string;
  aspect?: string;
}

type BriefTab = 'temel' | 'hikaye' | 'lisans';
const isBriefTab = (x: string | undefined): x is BriefTab => x === 'temel' || x === 'hikaye' || x === 'lisans';
const isHikayeSekme = (x: string | undefined): x is HikayeSekme => x === 'anlatim' || x === 'sinopsis' || x === 'senaryo' || x === 'baglanti';
type BadgeTone = 'ok' | 'warn' | 'info' | 'muted';

/** "Amaç (bu film ne işe yarayacak)" -> "Amaç": the chip names the field, the tooltip carries the sentence. */
const shortLabel = (label: string) => label.replace(/\s*\(.*\)\s*$/, '').replace(/\s+ve\s+en-boy oranı$/, '');

const BRIEF_TABS: { id: BriefTab; label: string }[] = [
  { id: 'temel', label: 'Temel Bilgiler' },
  { id: 'hikaye', label: 'Hikâye Zinciri' },
  { id: 'lisans', label: 'Yayın & Lisans' },
];

export function BriefView({ slug, mode, refreshTick = 0, onMode, onSaved, onPilotChanged, onKirli, onKaydedici, notify, acilis, gomulu = false }: Props) {
  const [secilenTab, setActiveTab] = useState<BriefTab>('temel');
  // Gömülü kipte etkin sekme adımın istediği bölümdür; kullanıcı sekme değiştiremez.
  const activeTab: BriefTab = gomulu && isBriefTab(acilis?.alt) ? acilis.alt : secilenTab;
  const [briefMd, setBriefMd] = useState('');
  const [territoryText, setTerritoryText] = useState('TR');
  const [h3Accepted, setH3Accepted] = useState(false);
  const [h3Gerekli, setH3Gerekli] = useState(true);
  const [briefErr, setBriefErr] = useState('');
  const [h3Err, setH3Err] = useState('');
  const [continuityText, setContinuityText] = useState('{}');
  const [saving, setSaving] = useState(false);
  const [projectAspect, setProjectAspect] = useState('');
  const [anlatim, setAnlatim] = useState('');
  const [storyMeta, setStoryMeta] = useState<Story | null>(null);
  const [tabIstegi, setTabIstegi] = useState<{ tab: HikayeSekme; n: number } | null>(null);
  const [senaryoHash, setSenaryoHash] = useState('');
  const [oneriKaynak, setOneriKaynak] = useState<OneriKaynak | null>(null);
  const [sosyalDurum, setSosyalDurum] = useState<{ metin: string; uyari: boolean }>({ metin: '', uyari: false });
  const sonHikayeImza = useRef<string | null>(null);
  const [saved, setSaved] = useState({ brief: '', territory: 'TR', h3: false, cont: '{}', anlatim: '' });
  const dirtyRef = useRef({ brief: false, briefAlanlari: false, anlatim: false, cont: false });
  const lastSlug = useRef(slug);
  // Boş anlatım diske yazılmaz (BriefForm), bu yüzden silinmiş metin kirli sayılmaz; yoksa onay sonsuza dek kilitli kalırdı.
  const anlatimKirli = anlatim !== saved.anlatim && anlatim.trim() !== '';
  // H3 lisans kutusu anında kendi başına kaydedilir (handleLisans): "kaydedilmemiş" sayılmaz, ilk adımı kilitlemez.
  const briefAlanlariKirli = briefMd !== saved.brief || territoryText !== saved.territory;
  dirtyRef.current = {
    brief: briefAlanlariKirli || anlatimKirli,
    briefAlanlari: briefAlanlariKirli,
    anlatim: anlatimKirli,
    cont: continuityText !== saved.cont,
  };

  useEffect(() => {
    let cancelled = false;
    const slugChanged = lastSlug.current !== slug;
    lastSlug.current = slug;
    if (slugChanged) { setActiveTab('temel'); setSosyalDurum({ metin: '', uyari: false }); sonHikayeImza.current = null; }
    Promise.all([
      apiFetch<BriefPayload>(`/api/projects/${slug}/brief`),
      apiFetch<{ continuity: Record<string, unknown> }>(`/api/projects/${slug}/continuity`),
      apiFetch<Story>(`/api/projects/${slug}/story`).catch(() => null),
    ])
      .then(([b, c, st]) => {
        if (cancelled) return;
        const cont = JSON.stringify(c.continuity || {}, null, 2);
        const ter = (b.territory || ['TR']).join(', ');
        const loadedAnlatim = b.anlatim || '';
        if (slugChanged || !dirtyRef.current.briefAlanlari) {
          setBriefMd(b.brief_md);
          setTerritoryText(ter);
          setH3Accepted(b.h3_lisans_kabul);
        }
        if (slugChanged || !dirtyRef.current.anlatim) setAnlatim(loadedAnlatim);
        setBriefErr(b.brief_gate_error);
        setH3Err(b.h3_gate_error);
        setH3Gerekli(b.h3_gerekli ?? true);
        setProjectAspect(b.aspect || '');
        setStoryMeta(st);
        setSenaryoHash(st?.senaryo_hash || '');
        setOneriKaynak(st?.oneri_kaynak || null);
        if (slugChanged || !dirtyRef.current.cont) {
          setContinuityText(cont);
        }
        setSaved((prev) => ({
          brief: slugChanged || !dirtyRef.current.briefAlanlari ? b.brief_md : prev.brief,
          territory: slugChanged || !dirtyRef.current.briefAlanlari ? ter : prev.territory,
          h3: slugChanged || !dirtyRef.current.briefAlanlari ? b.h3_lisans_kabul : prev.h3,
          cont: slugChanged || !dirtyRef.current.cont ? cont : prev.cont,
          anlatim: slugChanged || !dirtyRef.current.anlatim ? loadedAnlatim : prev.anlatim,
        }));
      })
      .catch((err) => notify(String(err.message || err)));
    return () => {
      cancelled = true;
    };
  }, [slug, refreshTick, notify]);

  const handleSaveBrief = async (): Promise<boolean> => {
    setSaving(true);
    try {
      const territory = territoryText
        .split(/[,;\s]+/)
        .map((x) => x.trim().toUpperCase())
        .filter(Boolean);
      const bolge = parseBrief(briefMd).find((r) => r.key === 'bolge');
      const md = bolge ? serializeBrief(briefMd, { [bolge.index]: territory.join(', ') }) : briefMd;
      setBriefMd(md);
      const res = await apiFetch<{ brief: BriefPayload; state: { aspect: string }; sosyal_uygulama?: SosyalUygulama }>(`/api/projects/${slug}/brief`, {
        method: 'PUT',
        body: JSON.stringify({
          brief_md: md,
          territory,
          h3_lisans_kabul: h3Accepted,
        }),
      });
      setBriefErr(res.brief.brief_gate_error);
      setH3Err(res.brief.h3_gate_error);
      setH3Gerekli(res.brief.h3_gerekli ?? true);
      // Kutudaki metin de normalize biçime gelir ('tr de' → 'TR, DE'); yoksa form kirli kalır ve onay kutusu kilitlenir.
      setTerritoryText(territory.join(', '));
      setSaved((p) => ({ ...p, brief: md, territory: territory.join(', '), h3: h3Accepted }));
      notify('Brief kaydedildi (.bak yedeği alındı).');
      // Temel bilgiler değişmiş olabilir: sunucu temel_hash'i yenilesin, bayat uyarısı güncellensin.
      void apiFetch<Story>(`/api/projects/${slug}/story`).then(setStoryMeta).catch(() => undefined);
      // Sosyal medya: en-boy ve boş satırları sunucu uyguladı; sonucu tek satırda göster, en-boyu ayrıca değiştirmeye çalışma.
      setSosyalDurum(res.sosyal_uygulama
        ? { metin: sosyalUygulamaMetni(res.sosyal_uygulama), uyari: !res.sosyal_uygulama.uygulandi }
        : { metin: '', uyari: false });
      const wanted = aspectFromBrief(md);
      if (!res.sosyal_uygulama && wanted && wanted !== res.state.aspect) {
        try {
          await apiFetch(`/api/projects/${slug}/aspect`, { method: 'PUT', body: JSON.stringify({ aspect: wanted }) });
          setProjectAspect(wanted);
          notify(`En-boy oranı ${wanted} olarak güncellendi.`);
        } catch (err: unknown) {
          notify(err instanceof Error ? err.message : 'En-boy oranı değiştirilemedi.');
        }
      }
      onSaved();
      return true;
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Kayit hatasi');
      return false;
    } finally {
      setSaving(false);
    }
  };

  /**
   * Lisans kutusu: yalnız onay anında yazılır; brief metni ve bölge diskteki son kayıtlı halleriyle gider, böylece
   * Temel bilgilerdeki yarım değişiklik bu kayda karışmaz. Hata olursa kutu eski haline döner.
   */
  const handleLisans = async (kabul: boolean) => {
    setH3Accepted(kabul);
    try {
      const territory = saved.territory.split(/[,;\s]+/).map((x) => x.trim().toUpperCase()).filter(Boolean);
      const res = await apiFetch<{ brief: BriefPayload }>(`/api/projects/${slug}/brief`, {
        method: 'PUT',
        body: JSON.stringify({ brief_md: saved.brief, territory, h3_lisans_kabul: kabul }),
      });
      setBriefErr(res.brief.brief_gate_error);
      setH3Err(res.brief.h3_gate_error);
      setH3Gerekli(res.brief.h3_gerekli ?? true);
      setSaved((p) => ({ ...p, h3: kabul }));
      notify(kabul ? 'Lisans onayı kaydedildi.' : 'Lisans onayı geri alındı.');
      onSaved();
    } catch (err: unknown) {
      setH3Accepted(!kabul);
      notify(err instanceof Error ? err.message : 'Lisans onayı kaydedilemedi.');
    }
  };

  const handleSaveContinuity = async (): Promise<boolean> => {
    setSaving(true);
    try {
      const parsed = JSON.parse(continuityText);
      await apiFetch(`/api/projects/${slug}/continuity`, {
        method: 'PUT',
        body: JSON.stringify({ continuity: parsed }),
      });
      setSaved((p) => ({ ...p, cont: continuityText }));
      notify('Görünüm ve süreklilik kilidi (continuity.json) güncellendi.');
      onSaved();
      return true;
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Gecersiz JSON veya kayit hatasi');
      return false;
    } finally {
      setSaving(false);
    }
  };

  /** Görsel dünya sayfasının tek kaydı: brief'in yaratıcı satırları ve süreklilik birlikte yazılır; biri başarısızsa diğeri yine denenir. */
  const handleSaveHepsi = async () => {
    if (briefDirty) await handleSaveBrief();
    if (contDirty) await handleSaveContinuity();
  };

  /** Re-reads continuity.json from disk (after the server wrote a reference) and treats it as saved. */
  const reloadContinuity = async () => {
    const c = await apiFetch<{ continuity: Record<string, unknown> }>(`/api/projects/${slug}/continuity`);
    const cont = JSON.stringify(c.continuity || {}, null, 2);
    setContinuityText(cont);
    setSaved((p) => ({ ...p, cont }));
  };

  /** Gömülü kip: öneri sunucuda continuity.json'a terfi eder (oneri-terfi; yedekli, kayıtlı olan atlanır).
   * Bu örnek kirlenmez; kayıt bildirimi diğer örnekleri yeniden okutur (kirli örnek kendi metnini korur). */
  const surekliligeTerfi = async (s: Suggestion) => {
    try {
      const r = await terfiEt(slug, { adlar: [s.ad] });
      if (r.yazildi) {
        notify(`${s.ad} süreklilik'e eklendi. Tarifini Kadro ve mekânlar adımında yazın.`);
        onSaved();
      } else if (r.atlanan.length > 0) notify(`${s.ad} zaten süreklilikte kayıtlı.`);
      else notify(`${s.ad} süreklilik'e eklenemedi: senaryo önerilerinde bulunamadı.`);
    } catch (err: unknown) {
      notify(`${s.ad} süreklilik'e eklenemedi: ${err instanceof Error ? err.message : 'bilinmeyen hata'}`);
    }
  };

  /** An entity the screenplay mentions: embedded → persisted on the server; otherwise added to the continuity form (unsaved until saved). */
  const addEntity = (s: Suggestion): Promise<void> | void => {
    if (gomulu) return surekliligeTerfi(s);
    const group = { karakter: 'characters', mekan: 'locations', saat: 'time_of_day', nesne: 'objects' }[s.tur];
    try {
      const c = JSON.parse(continuityText) as Record<string, Record<string, unknown> | undefined>;
      const cur = c[group] || {};
      const id = uniqueId(slugify(s.ad), Object.keys(cur));
      setContinuityText(JSON.stringify({ ...c, [group]: { ...cur, [id]: { tr: `${s.ad}${s.neden ? `: ${s.neden}` : ''}`.slice(0, 200) } } }, null, 2));
      notify(`${s.ad} süreklilik formuna eklendi. Kadro ve mekânlar adımında tarifini yazıp kaydedin.`);
    } catch {
      notify('Süreklilik dosyası okunamadı; önce Kadro ve mekânlar adımını kontrol edin.');
    }
  };

  /** Hikâye zinciri yazıldı (sinopsis, senaryo, sahne, plan-içe-aktar): özet imzası değiştiyse pilot bir kez yenilenir. İlk okuma sayılmaz. */
  const hikayeDegisti = (st: Story) => {
    setStoryMeta(st);
    const imza = [st.sinopsis?.durum, st.sinopsis?.zaman, st.senaryo?.durum, st.senaryo?.sahne, st.senaryo?.zaman, st.sahneler?.length].join('|');
    const onceki = sonHikayeImza.current;
    sonHikayeImza.current = imza;
    if (onceki !== null && onceki !== imza) onPilotChanged?.();
  };

  const wantedAspect = aspectFromBrief(briefMd);
  const aspectPending = Boolean(wantedAspect && projectAspect && wantedAspect !== projectAspect);
  const briefDirty = briefMd !== saved.brief || territoryText !== saved.territory || aspectPending;
  const contDirty = continuityText !== saved.cont;
  const kirliMi = briefDirty || contDirty || anlatimKirli;
  useEffect(() => { onKirli?.(kirliMi); }, [kirliMi]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => onKirli?.(false), []); // eslint-disable-line react-hooks/exhaustive-deps
  // Devam'ın kaydedicisi: gömülü brief formunda Brief alanları kirliyken.
  const kaydetRef = useRef(handleSaveBrief);
  kaydetRef.current = handleSaveBrief;
  // Anlatım sekmesinden doldurulan Brief alanları da Devam'la yazılır (hikâye metinleri kendi kaydını taşır).
  const devamKaydeder = gomulu && mode === 'brief' && briefDirty;
  useEffect(() => { onKaydedici?.(devamKaydeder ? () => kaydetRef.current() : null); }, [devamKaydeder]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => onKaydedici?.(null), []); // eslint-disable-line react-hooks/exhaustive-deps

  const { todo, tabBadges } = useMemo(() => {
    const normalized = ensureKurguLine(briefMd);
    const parsed = parseBrief(normalized);
    const known = parsed.filter((r) => r.key && r.key !== 'bolge' && !TEMEL_EK_ANAHTAR.has(r.key));
    const reqRows = known.filter((r) => FIELDS.find((f) => f.key === r.key)?.required);
    const missingReq = reqRows.filter((r) => !r.value.trim());
    const hasTerritory = territoryText.split(/[,;\s]+/).some(Boolean);

    // short: what the chip shows; text: the full instruction (tooltip, screen readers, the "first missing" pill).
    const items: { short: string; text: string; target: string; tab: BriefTab }[] = [];
    for (const r of missingReq) {
      items.push({ short: shortLabel(r.label), text: `${r.label} alanını doldurun`, target: `brief-${r.index}`, tab: 'temel' });
    }
    if (!hasTerritory) items.push({ short: 'Gösterim bölgesi', text: 'Gösterim bölgesini yazın', target: 'brief-bolge', tab: 'temel' });
    if (h3Gerekli && !h3Accepted) items.push({ short: 'H3 lisansı', text: 'MiniMax H3 lisansını okuyup onaylayın', target: 'brief-h3', tab: 'lisans' });

    let hikayeBadge: { text: string; tone: BadgeTone } = { text: 'Yok', tone: 'muted' };
    if (storyMeta) {
      if (storyMeta.senaryo.durum === 'onayli') {
        hikayeBadge = { text: 'Onaylı', tone: 'ok' };
      } else if (storyMeta.senaryo.sahne > 0) {
        hikayeBadge = { text: `Senaryo ${storyMeta.senaryo.sahne}`, tone: 'info' };
      } else if (storyMeta.sinopsis.durum === 'onayli') {
        hikayeBadge = { text: 'Sinopsis ✓', tone: 'ok' };
      } else if (storyMeta.sinopsis.durum && storyMeta.sinopsis.durum !== 'yok') {
        hikayeBadge = { text: storyMeta.sinopsis.durum === 'taslak' ? 'Taslak' : 'Sinopsis', tone: 'warn' };
      }
    }

    const badges: Record<BriefTab, { text: string; tone: BadgeTone }> = {
      // Zorunlu alanlar: Amaç, Süre, Platform, GPU (brief satırları) + Gösterim bölgesi.
      temel: (() => {
        const toplam = reqRows.length + 1;
        const dolu = reqRows.length - missingReq.length + (hasTerritory ? 1 : 0);
        return { text: `${dolu}/${toplam}`, tone: dolu === toplam ? 'ok' : 'warn' };
      })(),
      lisans:
        hasTerritory && (!h3Gerekli || h3Accepted) && !h3Err
          ? { text: 'Açık', tone: 'ok' }
          : { text: 'Onay gerekli', tone: 'warn' },
      hikaye: hikayeBadge,
    };

    return { todo: items, tabBadges: badges };
  }, [briefMd, territoryText, h3Accepted, h3Gerekli, h3Err, storyMeta]);

  const goTo = (target: string, tab: BriefTab) => {
    setActiveTab(tab);
    requestAnimationFrame(() => {
      setTimeout(() => {
        const el = document.getElementById(target);
        el?.scrollIntoView?.({ behavior: 'smooth', block: 'center' });
        (el as HTMLElement | null)?.focus();
      }, 30);
    });
  };

  useEffect(() => {
    if (!acilis || mode !== 'brief') return;
    if (['temel', 'hikaye', 'lisans'].includes(acilis.alt)) setActiveTab(acilis.alt as BriefTab);
    const hs = acilis.hikaye_sekmesi;
    if (hs === 'anlatim' || hs === 'sinopsis' || hs === 'senaryo' || hs === 'baglanti') setTabIstegi((o) => ({ tab: hs, n: (o?.n ?? 0) + 1 }));
  }, [acilis?.n]); // eslint-disable-line react-hooks/exhaustive-deps

  const briefFormu = (bolum: 'anlatim' | 'temel' | 'ayrinti', chrome = true, ayrintiGorunen: AyrintiGorunen = 'hepsi') => (
    <BriefForm
      slug={slug}
      ayrintiGorunen={ayrintiGorunen}
      briefMd={briefMd}
      anlatim={anlatim}
      savedAnlatim={saved.anlatim}
      section={bolum}
      chrome={chrome}
      briefKirli={briefDirty}
      onBriefKaydet={() => { void handleSaveBrief(); }}
      onChange={setBriefMd}
      onAnlatim={setAnlatim}
      notify={notify}
      senaryoHash={senaryoHash}
      oneriKaynak={oneriKaynak}
      onOneriKaynak={(k) => { setOneriKaynak(k); setSenaryoHash(k.hash); }}
      anlatimTur={storyMeta?.anlatim_tur ?? null}
      onAnlatimTur={(t) => { setStoryMeta((m) => (m ? { ...m, anlatim_tur: t } : m)); onPilotChanged?.(); }}
      onAnlatimKaydedildi={(metin) => {
        setSaved((p) => ({ ...p, anlatim: metin }));
        void apiFetch<Story>(`/api/projects/${slug}/story`).then(setStoryMeta).catch(() => undefined);
        onPilotChanged?.();
      }}
      sosyalProfil={storyMeta?.sosyal_profil ?? null}
      sosyalDurum={sosyalDurum.metin}
      sosyalDurumUyari={sosyalDurum.uyari}
      territoryText={territoryText}
      onTerritory={setTerritoryText}
    />
  );

  if (mode === 'mimari') {
    return (
      <div>
        <div className={gomulu ? undefined : 'view-header sticky-head'}>
          {!gomulu && <div>
            <h1 className="view-title">Görsel dünya</h1>
            <p className="view-subtitle">
              Filmde hep aynı kalması gerekenler: kim, nerede, günün hangi saati ve nasıl bir kamera.
            </p>
          </div>}
          <div className="actions-row">
            {(contDirty || briefDirty) && <span className="hint warn-text">Kaydedilmemiş değişiklik var</span>}
            <button className="btn btn-primary" onClick={() => { void handleSaveHepsi(); }} disabled={saving || !(contDirty || briefDirty)}
              data-testid={gomulu ? 'gomulu-kaydet' : undefined}>
              {saving ? 'Kaydediliyor...' : 'Kaydet'}
            </button>
          </div>
        </div>
        <ContinuityForm slug={slug} text={continuityText} onChange={setContinuityText} notify={notify}
          hasBrief={!!briefMd.trim()} onGoBrief={() => onMode('brief')} onSave={handleSaveContinuity} onReload={reloadContinuity}
          aspectHint={aspectFromBrief(briefMd) || undefined} sekmeIstegi={acilis ? { tab: acilis.alt, n: acilis.n } : null}
          lookSekme={acilis?.look_sekme ?? null} sekmeKilitli={gomulu}
          tonPaneli={(g) => briefFormu('ayrinti', false, g)}
          gelismisPaneli={<Blender3DPanel slug={slug} locations={locationIds(continuityText)} notify={notify} />} />
      </div>
    );
  }

  const hikayeyeGit = (tab: HikayeSekme) => {
    setActiveTab('hikaye');
    setTabIstegi((o) => ({ tab, n: (o?.n ?? 0) + 1 }));
  };
  // Tek rehber: "sıradaki adım" cümlesini rehber şeridi söyler; başlık yalnız bu sayfanın eksiğini ve kayıt durumunu bildirir.
  const durumCumlesi = todo.length > 0 ? `${todo[0].text}.${todo.length > 1 ? ` (+${todo.length - 1} eksik daha)` : ''}`
    : (briefErr || h3Err) ? 'Çekim kapısı kapalı.'
      : briefDirty ? 'Kaydedilmemiş değişiklikler var.' : '';
  const kilitliHikaye = gomulu && acilis && isHikayeSekme(acilis.hikaye_sekmesi) ? { tab: acilis.hikaye_sekmesi, n: acilis.n } : null;
  const kayitDugmesi = (
    <>
      {briefDirty && <span className="hint warn-text">{gomulu ? 'Kaydedilmemiş değişiklik var' : 'Kaydedilmemiş'}</span>}
      <button className={`btn${briefDirty ? ' btn-primary' : ''}`} onClick={handleSaveBrief} disabled={saving || !briefDirty}
        data-testid={gomulu ? 'gomulu-kaydet' : undefined}>
        {saving ? 'Kaydediliyor...' : 'Temel bilgileri kaydet'}
      </button>
    </>
  );
  const activeIdx = BRIEF_TABS.findIndex((t) => t.id === activeTab);
  const nextTab = activeIdx >= 0 && activeIdx < BRIEF_TABS.length - 1 ? BRIEF_TABS[activeIdx + 1] : null;

  return (
    <div className="brief-workspace">
      {/* Hikâye (Anlatım, Sinopsis, Senaryo) kendi kayıt düğmelerini taşır: orada bağlam dışı "Brief'i kaydet" yok. */}
      {/* Gömülü kipte kayıt düğmesi yalnız kaydedilmemiş değişiklik varken; "Devam →" da önce kaydeder. */}
      {gomulu && activeTab !== 'hikaye' && briefDirty && <div className="actions-row">{kayitDugmesi}</div>}
      {!gomulu && <div className="view-header sticky-head">
        <div className="brief-head-left">
          <div className="brief-title-row">
            <h1 className="view-title">Filminizi tanımlayın</h1>
            {todo.length > 0 ? (
              <button
                type="button"
                className="brief-gate-pill is-warn"
                onClick={() => goTo(todo[0].target, todo[0].tab)}
                title={`İlk eksik alana git: ${todo[0].text}`}
              >
                {todo.length} eksik adım
              </button>
            ) : briefDirty ? (
              <span className="brief-gate-pill is-info">Kaydetmeye hazır</span>
            ) : (briefErr || h3Err) ? (
              <span className="brief-gate-pill is-warn" title={briefErr || h3Err}>Kapı kapalı</span>
            ) : null}
            {todo.length > 0 ? (
              <button
                type="button"
                className={`btn btn-sm brief-head-cta${briefDirty ? '' : ' btn-primary'}`}
                onClick={() => goTo(todo[0].target, todo[0].tab)}
              >
                {todo[0].short} →
              </button>
            ) : null}
          </div>
          {durumCumlesi && <p className="view-subtitle" data-testid="brief-durum">{durumCumlesi}</p>}
        </div>
        <div className="actions-row">
          {kayitDugmesi}
          {nextTab ? (
            <button type="button" className="btn" onClick={() => setActiveTab(nextTab.id)}>
              {nextTab.label} →
            </button>
          ) : null}
        </div>
      </div>}

      {/* Yalnız eksik adım veya kapalı kapı varsa kompakt uyarı şeridi göster */}
      {/* Gömülü kipte eksik çipleri (sekme değiştirir) gizlenir; kapı hatasının nedeni yine görünür. */}
      {!gomulu && todo.length > 0 ? (
        <div className="brief-summary-bar is-warn" role="status">
          <strong>Eksikler:</strong>
          <div className="brief-summary-chips">
            {todo.map((t) => (
              <button key={t.target} type="button" className="brief-todo-chip" title={t.text} aria-label={t.text}
                onClick={() => goTo(t.target, t.tab)}>
                {t.short}
              </button>
            ))}
          </div>
        </div>
      ) : (briefErr || h3Err) && (!gomulu || activeTab === 'lisans') ? (
        // Gömülü kipte kapı nedeni yalnız "Bölge ve lisans" bölümünde: kapı K1'de istenir, Sinopsis'te yanlış adımı gösterir.
        <div className="brief-summary-bar is-warn" role="status">
          <span>Çekim kapısı kapalı: {briefErr || h3Err}</span>
        </div>
      ) : null}

      {/* 4 Sekmeli Brief Gezinti Çubuğu */}
      {!gomulu && <nav className="brief-tabs" role="tablist" aria-label="Brief bölümleri" onKeyDown={onTablistKeyDown}>
        {BRIEF_TABS.map((t) => {
          const b = tabBadges[t.id];
          const isActive = activeTab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              tabIndex={rovingTabIndex(isActive, true, false)}
              className={`brief-tab-btn${isActive ? ' active' : ''}`}
              onClick={() => setActiveTab(t.id)}
            >
              <span>{t.label}</span>
              <span className={`brief-tab-badge tone-${b.tone}`}>{b.text}</span>
            </button>
          );
        })}
      </nav>}

      {/* Aktif Sekme İçeriği */}
      <div className="brief-tab-body">
        {activeTab === 'hikaye' && !gomulu && (
          <HikayeUst story={storyMeta} briefMd={briefMd} projeEnBoy={projectAspect} onGozdenGecir={() => hikayeyeGit('senaryo')} />
        )}
        {activeTab === 'temel' && (
          <div className="brief-flow is-wide">
            {briefFormu('temel')}
          </div>
        )}

        {activeTab === 'lisans' && (
          <div className="brief-flow">
            <section className="panel">
              <div className="panel-title"><span>Yayın ve lisans</span></div>
              <div className="license-grid">
                <div className="brief-field" data-testid="lisans-bolge-notu">
                  <label htmlFor="lisans-bolge">Gösterim bölgesi<span className="req" aria-label="zorunlu"> *</span></label>
                  <input id="lisans-bolge" className="input-field mono" value={territoryText} placeholder="TR"
                    aria-invalid={!territoryText.split(/[,;\s]+/).some(Boolean)} aria-describedby="lisans-bolge-ipucu"
                    onChange={(e) => setTerritoryText(e.target.value)} />
                  <p className="hint" id="lisans-bolge-ipucu">
                    Ülke kodlarını virgülle yazın (TR, DE). AB, UK, KR ve ABD, MiniMax H3 lisansı gereği seçilemez.
                  </p>
                </div>
                {h3Gerekli ? (
                  <label className="check-card" htmlFor="brief-h3">
                    <input id="brief-h3" type="checkbox" checked={h3Accepted} onChange={(e) => { void handleLisans(e.target.checked); }} />
                    <span>
                      <b>MiniMax H3 Community License V.4</b> koşullarını okudum ve kabul ediyorum.
                      <span className="hint"> Video çekimi bu onay olmadan başlamaz.</span>
                    </span>
                  </label>
                ) : (
                  <div className="check-card" id="brief-h3" role="note" style={{ cursor: 'default' }}>
                    <span>
                      <b>MiniMax H3 Community License V.4</b>
                      <span className="hint"> Bu filmde H3 planı yok; lisans onayı gerekmez.</span>
                    </span>
                  </div>
                )}
              </div>
            </section>

            <details className="panel brief-models-details">
              <summary>Makine Model Seçimleri (Kurulum sayfasıyla ortak · isteğe bağlı)</summary>
              <div style={{ marginTop: 12 }}>
                <ModelsCard notify={notify} onSaved={onPilotChanged} />
              </div>
            </details>
          </div>
        )}

        {/* StoryPanel her zaman bağlı kalır (hikâye durumu rozetleri için); yalnız Hikâye Zinciri sekmesinde, anlatım adımının altında görünür */}
        <div className="brief-story-full" hidden={activeTab !== 'hikaye'}>
          <StoryPanel
            slug={slug}
            anlatim={anlatim}
            refreshTick={refreshTick}
            notify={notify}
            trigger={0}
            onAddEntity={addEntity}
            onGoContinuity={() => onMode('mimari')}
            onChanged={onSaved}
            onStory={hikayeDegisti}
            tabIstegi={kilitliHikaye ?? tabIstegi}
            sekmeKilitli={gomulu}
            anlatimPaneli={activeTab === 'hikaye' ? briefFormu('anlatim', false) : null}
          />
        </div>
      </div>
    </div>
  );
}
