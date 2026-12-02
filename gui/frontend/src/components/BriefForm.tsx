import { AnlatimKaydetSatiri } from './brief/AnlatimKaydetSatiri';
import { useEffect, useRef, useState, type ReactNode } from 'react';
import { apiFetch } from '../api';
import { FIELDS, TEMEL_EK_ANAHTAR, ensureKurguLine, parseBrief, serializeBrief } from '../lib/brief';
import { briefDegeri, setBriefLine, turSecimi } from '../lib/briefTemel';
import { AutoText } from './AutoText';
import { InfoTip } from './InfoTip';
import { OneriPenceresi, type OneriCakisma } from './OneriPenceresi';
import type { AnlatimTur, OneriKaynak, SosyalProfil } from '../lib/story';
import { AnlatimTurRozet } from './AnlatimTurRozet';
import { TurSecici } from './brief/TurSecici';
import { TempoIpucu } from './brief/TempoIpucu';
import { Select } from './ui/Select';

export type BriefFormSection = 'anlatim' | 'temel' | 'ayrinti' | 'all';
/** 'ayrinti' bölümünde hangi sütun(lar) çizilir: Look sekmeleri bunu kullanır; 'yok' bileşeni bağlı tutar ama hiçbir şey çizmez. */
export type AyrintiGorunen = 'hepsi' | 'sol' | 'sag' | 'yok';

interface Props {
  slug: string;
  briefMd: string;
  anlatim: string;
  /** Diskten yüklenen son kayıtlı anlatım: ilk yüklemede gereksiz PUT atılmasını önler. */
  savedAnlatim?: string;
  /** Yalnız belirli bir sekmeyi göstermek için; varsayılan 'all' (geriye uyumlu). */
  section?: BriefFormSection;
  /** Yalnız section='ayrinti' iken: çizilecek sütun (varsayılan ikisi). */
  ayrintiGorunen?: AyrintiGorunen;
  onChange: (md: string) => void;
  onAnlatim: (text: string) => void;
  notify: (msg: string) => void;
  /** Called after the story text was saved and the brief draft came back (the story chain starts from there). */
  onDrafted?: () => void;
  /** Rendered between the required and the optional fields (territory and licence) in 'all' mode. */
  afterRequired?: ReactNode;
  /** Şimdiki senaryo özeti (GET /story); öneri izinden farklıysa "Senaryo değişti" uyarısı çıkar. */
  senaryoHash?: string;
  /** Son "Senaryodan öner" izi (00_brief/oneri_kaynak.json). */
  oneriKaynak?: OneriKaynak | null;
  onOneriKaynak?: (kaynak: OneriKaynak) => void;
  /** GET /story içindeki anlatım türü (eski sunucuda yok). */
  anlatimTur?: AnlatimTur | null;
  /** Elle tür seçimi sonrası yeni değer. */
  onAnlatimTur?: (t: AnlatimTur) => void;
  /** Anlatım diske yazıldı: üst bileşen türü yeniden okusun. */
  /** Anlatım diske yazıldı; `metin` kaydedilen değerdir (üst bileşen kirli sayımını buna göre tutar). */
  onAnlatimKaydedildi?: (metin: string) => void;
  /** Brief'in alanlarında kaydedilmemiş değişiklik var (anlatımdan doldurulanları kaydetme satırı için). */
  briefKirli?: boolean;
  /** Anlatım bölümünden Brief'i kaydeder (doldurulan alanlar Temel bilgilerde görünür, burada yalnız özetlenir). */
  onBriefKaydet?: () => void;
  /** false: hikâye kartının Anlatım sekmesi içinde (kart başlığı ve çerçeve yok). */
  chrome?: boolean;
  /** Gösterim bölgesi (ülke kodları, virgülle): Temel bilgiler adımında düzenlenir. Verilmezse alan gösterilmez. */
  territoryText?: string;
  onTerritory?: (text: string) => void;
  /** F20: GET /story `sosyal_profil` ve son kayıttan gelen otomatik uygulama durumu (Tür = Sosyal medya). */
  sosyalProfil?: SosyalProfil | null;
  sosyalDurum?: string;
  sosyalDurumUyari?: boolean;
}

/** Senaryodan öner'in önerdiği brief alanları (FIELDS anahtarları). */
/** Üretim hattında doğrudan tüketicisi olmayan Brief satırları (Codex incelemesi, 2026-11-30): kullanıcıya "etkiler" demeyelim. */
const BAGLI_DEGIL: Record<string, string> = {
  ton: "Yalnız Kurgu 'otomatik' iken kurgu stilini seçmek için kullanılır.",
  referans: 'Henüz üretime bağlı değil: öneri ve onay özetinde yer alır.',
  zorunlu: 'Henüz üretime bağlı değil: anlatım yoksa taslağa kopyalanır.',
  izleyici: 'Henüz üretime bağlı değil: anlatım yoksa taslağa kopyalanır.',
  ses: 'Henüz üretime bağlı değil: anlatım yoksa taslağa kopyalanır.',
  muzik: 'Henüz üretime bağlı değil: anlatım yoksa taslağa kopyalanır.',
  yasak: "Henüz üretime bağlı değil: görsel yasaklar için Ton ve stil adımındaki 'Bu filmde hiç görünmemesi gerekenler' alanını kullanın.",
};

const ONERI_ANAHTARLARI = ['ton', 'yasak', 'referans', 'kurgu', 'zorunlu', 'izleyici', 'ses', 'muzik'] as const;

/** "Amaç (bu film ne işe yarayacak)" -> "Amaç" */
const shortLabel = (label: string) => label.replace(/\s*\(.*\)\s*$/, '');
const DRAFT_KEY: Record<string, string> = { yasak: 'yasaklar' };
const MAX_ANLATIM = 30000;
const ANLATIM_KAYIT_GECIKME_MS = 600;
const LEFT_COL_KEYS = new Set(['ton', 'kurgu', 'izleyici', 'referans']);
const CUSTOM_KURGU = '__custom__';

const KURGU_OPTION_LABELS: Record<string, string> = {
  otomatik: 'Otomatik (ton ve süreden öner)',
  murch: 'Walter Murch (duygusal ritim)',
  schoonmaker: 'Thelma Schoonmaker (enerjik kesme)',
  kahn: 'Michael Kahn (klasik anlatı)',
  menke: 'Sally Menke (diyalog & gerilim)',
  'lee-smith': 'Lee Smith (paralel gerilim)',
  sixel: 'Margaret Sixel (yüksek kinetik)',
  walker: 'Joe Walker (atmosferik & derin)',
  machliss: 'Paul Machliss (müzik-senkron)',
  allen: 'Dede Allen (sert geçiş)',
  eisenstein: 'Eisenstein (çarpışan montaj)',
  godard: 'Godard (jump-cut & ritim)',
  tarkovsky: 'Tarkovsky (uzun plan & nefes)',
  kurosawa: 'Kurosawa (hareket & aksiyon)',
  'fragman-evi': 'Fragman Evi (hızlı vurgu)',
};

/** Guided brief: tell the film in your own words (sentence to screenplay), check the filled fields, save. */
export function BriefForm({
  slug,
  briefMd: briefMdRaw,
  anlatim,
  savedAnlatim,
  section = 'all',
  ayrintiGorunen = 'hepsi',
  onChange,
  onAnlatim,
  notify,
  onDrafted,
  afterRequired,
  senaryoHash = '',
  oneriKaynak = null,
  onOneriKaynak,
  anlatimTur = null,
  onAnlatimTur,
  onAnlatimKaydedildi,
  territoryText,
  onTerritory,
  sosyalProfil = null,
  sosyalDurum = '',
  sosyalDurumUyari = false,
  chrome = true,
  briefKirli = false,
  onBriefKaydet,
}: Props) {
  const briefMd = ensureKurguLine(briefMdRaw);
  const [drafting, setDrafting] = useState(false);
  const [suggesting, setSuggesting] = useState(false);
  const [drafted, setDrafted] = useState<Set<number>>(new Set());
  const [customKurguMode, setCustomKurguMode] = useState(false);
  const [dayanaklar, setDayanaklar] = useState<Record<string, string>>({});
  const [oneriUyari, setOneriUyari] = useState<string[]>([]);
  const [bekleyenOneri, setBekleyenOneri] = useState<{
    guncel: string;
    fills: Record<number, string>;
    yeniSatirlar: { key: 'ton' | 'izleyici' | 'referans'; value: string }[];
    clashes: { index: number; label: string; mevcut: string; value: string }[];
    res: { dayanaklar?: Record<string, string>; uyarilar?: string[]; kaynak: OneriKaynak };
  } | null>(null);
  const satirlarOf = (md: string) => parseBrief(md).filter((r) => r.key && r.key !== 'bolge' && !TEMEL_EK_ANAHTAR.has(r.key));
  const rows = satirlarOf(briefMd);
  // Uzun model çağrısı (taslak, senaryodan öneri) sürerken yapılan düzenlemeler ezilmesin: sonuç en güncel metne uygulanır.
  const sonBrief = useRef(briefMd);
  sonBrief.current = briefMd;
  const sonDrafted = useRef(drafted);
  sonDrafted.current = drafted;
  const meta = (key: string) => FIELDS.find((f) => f.key === key)!;
  const required = rows.filter((r) => meta(r.key).required);
  const optional = rows.filter((r) => !meta(r.key).required);
  const missing = required.filter((r) => !r.value.trim());
  // Lines this film's own brief has that the guided form does not know (e.g. AMAT: Görsel Dil, Dil & Ses): kept editable.
  const extra = parseBrief(briefMd).filter((r) => !r.key && r.label);
  const chars = anlatim.length;
  const [genis, setGenis] = useState(false);
  const uzunAnlatim = anlatim.split('\n').length > 6 || chars > 600;

  // Yazılan anlatım diske de yazılır (pilot ve süreklilik onu okur): "AI ile Üret"e doğrudan basılınca anlatım kaybolmasın.
  const kayitli = useRef(savedAnlatim ?? anlatim);
  useEffect(() => {
    if (savedAnlatim !== undefined) {
      kayitli.current = savedAnlatim;
    }
  }, [savedAnlatim, slug]);

  // Durum satırı metne bağlıdır: "Kaydedildi" yalnız kaydedilen metin kutudakiyle aynıysa görünür.
  const [kaydedilen, setKaydedilen] = useState<{ metin: string; zaman: string } | null>(null);
  const [gecici, setGecici] = useState<{ metin: string; mesaj: string } | null>(null);
  const [anlatimKaydediliyor, setAnlatimKaydediliyor] = useState(false);
  // Tek uçuş: odaktan çıkış, gecikmeli kayıt ve "Kaydet" aynı anda iki PUT atmasın; uçuştayken gelen son metin sonra yazılır.
  const ucusta = useRef(false);
  const bekleyen = useRef<{ metin: string; hedefSlug: string; acik: boolean } | null>(null);
  const anlatimKaydet = async (metin: string, hedefSlug: string = slug, acik = false): Promise<void> => {
    if (hedefSlug !== sonSlug.current || !metin.trim()) return;
    if (ucusta.current) {
      bekleyen.current = { metin, hedefSlug, acik: acik || Boolean(bekleyen.current?.acik) };
      return;
    }
    if (metin.length > MAX_ANLATIM) {
      if (acik) setGecici({ metin, mesaj: 'Metin çok uzun, kaydedilmedi' });
      return;
    }
    if (metin === kayitli.current) {
      if (acik) setGecici({ metin, mesaj: 'Değişiklik yok' });
      return;
    }
    ucusta.current = true;
    setAnlatimKaydediliyor(true);
    try {
      await apiFetch(`/api/projects/${hedefSlug}/brief/anlatim`, { method: 'PUT', body: JSON.stringify({ metin }) });
      kayitli.current = metin;
      setGecici(null);
      setKaydedilen({ metin, zaman: new Date().toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' }) });
      onAnlatimKaydedildi?.(metin);
    } catch (err: unknown) {
      // Sunucunun nedeni (409/422/500 ayrıntısı) kaybolmasın.
      setGecici({ metin, mesaj: err instanceof Error && err.message ? `Kaydedilemedi: ${err.message}` : 'Kaydedilemedi' });
    } finally {
      ucusta.current = false;
      setAnlatimKaydediliyor(false);
    }
    const sonraki = bekleyen.current;
    bekleyen.current = null;
    if (sonraki && sonraki.metin !== kayitli.current) await anlatimKaydet(sonraki.metin, sonraki.hedefSlug, sonraki.acik);
  };
  const anlatimDurum = gecici && gecici.metin === anlatim ? gecici.mesaj
    : kaydedilen && kaydedilen.metin === anlatim ? `Kaydedildi · ${kaydedilen.zaman}`
    : kaydedilen || gecici ? 'Kaydedilmedi' : '';
  // Slug değişince `anlatim` prop'u bir süre eski filmin metnini taşır: o metin yeni slug'a yazılmasın.
  // Yalnız slug'ın kendi anlatımı değişirse (yazı yazılırsa) kayıt zamanlanır.
  const sonSlug = useRef(slug);
  useEffect(() => {
    if (sonSlug.current !== slug) {
      sonSlug.current = slug;
      return undefined;
    }
    const t = setTimeout(() => { void anlatimKaydet(anlatim, slug); }, ANLATIM_KAYIT_GECIKME_MS);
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
      onAnlatimKaydedildi?.(anlatim);
      const guncel = sonBrief.current;
      const fills: Record<number, string> = {};
      for (const r of satirlarOf(guncel)) {
        const v = res.fields[DRAFT_KEY[r.key] || r.key];
        if (v && !r.value.trim()) fills[r.index] = v;
      }
      onChange(serializeBrief(guncel, fills));
      setDrafted(new Set(Object.keys(fills).map(Number)));
      notify(`${Object.keys(fills).length} alan dolduruldu; dolu alanlara dokunulmadı.`);
      onDrafted?.();
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Taslak hazırlanamadı');
    } finally {
      setDrafting(false);
    }
  };

  const uygulaOneri = (
    guncel: string,
    fills: Record<number, string>,
    yeniSatirlar: { key: 'ton' | 'izleyici' | 'referans'; value: string }[],
    res: { dayanaklar?: Record<string, string>; uyarilar?: string[]; kaynak: OneriKaynak },
  ) => {
    let yeniMd = Object.keys(fills).length ? serializeBrief(guncel, fills) : guncel;
    for (const s of yeniSatirlar) yeniMd = setBriefLine(yeniMd, s.key, s.value);
    const toplam = Object.keys(fills).length + yeniSatirlar.length;
    if (toplam > 0) {
      onChange(yeniMd);
      const yeniSatirIndeksleri = yeniSatirlar
        .map((s) => parseBrief(yeniMd).find((r) => r.key === s.key)?.index)
        .filter((i): i is number => i !== undefined);
      setDrafted((d) => new Set([...d, ...Object.keys(fills).map(Number), ...yeniSatirIndeksleri]));
    }
    setDayanaklar(res.dayanaklar || {});
    setOneriUyari(res.uyarilar || []);
    onOneriKaynak?.(res.kaynak);
    notify(toplam
      ? `${toplam} alan senaryodan önerildi. Kontrol edip "Brief'i kaydet" deyin.`
      : 'Senaryodan yeni bir öneri çıkmadı; dolu alanlara dokunulmadı.');
  };

  /** Senaryodan öneri: yalnız BOŞ alanları (ve hâlâ "Taslaktan" işaretli, elle değişmemiş alanları) doldurur.
   *  Yönetmenin yazdığı dolu alan, açık onay olmadan ezilmez. Hiçbir şey kaydedilmez: "Brief'i kaydet" yönetmende. */
  const suggestFromScript = async () => {
    setSuggesting(true);
    try {
      const res = await apiFetch<{ fields: Record<string, string>; dayanaklar?: Record<string, string>; uyarilar?: string[]; kaynak: OneriKaynak }>(
        `/api/projects/${slug}/brief/draft-from-script`, { method: 'POST' },
      );
      const guncel = sonBrief.current;
      const isaretli = sonDrafted.current;
      const fills: Record<number, string> = {};
      const clashes: { index: number; label: string; mevcut: string; value: string }[] = [];
      const mevcutAnahtarlar = new Set<string>();
      for (const r of satirlarOf(guncel)) {
        mevcutAnahtarlar.add(r.key);
        if (!(ONERI_ANAHTARLARI as readonly string[]).includes(r.key)) continue;
        const v = (res.fields[r.key] || '').trim();
        if (!v || v === r.value.trim()) continue;
        if (!r.value.trim() || isaretli.has(r.index)) fills[r.index] = v;
        else clashes.push({ index: r.index, label: shortLabel(r.label), mevcut: r.value.trim(), value: v });
      }
      const yeniSatirlar: { key: 'ton' | 'izleyici' | 'referans'; value: string }[] = [];
      for (const k of ['ton', 'izleyici', 'referans'] as const) {
        if (mevcutAnahtarlar.has(k)) continue;
        const v = (res.fields[k] || '').trim();
        if (v) yeniSatirlar.push({ key: k, value: v });
      }
      if (clashes.length) {
        setBekleyenOneri({ guncel, fills, yeniSatirlar, clashes, res });
        return;
      }
      uygulaOneri(guncel, fills, yeniSatirlar, res);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Senaryodan öneri hazırlanamadı');
    } finally {
      setSuggesting(false);
    }
  };

  const oneriBayat = Boolean(oneriKaynak && senaryoHash && oneriKaynak.hash !== senaryoHash);

  // compact: the required-fields row, where a long field starts one line tall and grows as you type.
  const field = (r: (typeof rows)[number], compact = false) => {
    const m = meta(r.key);
    const id = `brief-${r.key || r.index}`;
    const common = {
      id, className: 'input-field', value: r.value, placeholder: r.hint || m.placeholder,
      'aria-invalid': m.required && !r.value.trim(),
    };

    if (r.key === 'kurgu' && m.options) {
      const trimmed = r.value.trim();
      const normalized = trimmed === 'otomatik' ? '' : trimmed;
      const isKnownOption = normalized === '' || normalized === 'duz' || m.options.includes(normalized);
      const showCustomInput = !isKnownOption || customKurguMode;
      const selectVal = showCustomInput ? CUSTOM_KURGU : normalized;
      const kurguSecenekleri = m.options.filter((o) => o !== 'otomatik');
      return (
        <div key={r.index} className="brief-field">
          <div className="brief-label-row">
            <label htmlFor={id}>Kurgu tarzı</label>
            {m.help && <InfoTip text={m.help} label="Kurgu tarzı açıklaması" prose />}
            {drafted.has(r.index) && <span className="draft-tag">Taslaktan</span>}
          </div>
          <Select
            id={id}
            className="input-field"
            value={selectVal}
            onChange={(v) => {
              const next = v;
              if (next === CUSTOM_KURGU) {
                setCustomKurguMode(true);
              } else {
                setCustomKurguMode(false);
                set(r.index, next);
              }
            }}
          >
            <option value="">Otomatik (ton ve süreden öner)</option>
            <option value="duz">Düz kurgu</option>
            {kurguSecenekleri.map((o) => (
              <option key={o} value={o}>
                {KURGU_OPTION_LABELS[o] || o}
              </option>
            ))}
            <option value={CUSTOM_KURGU}>Özel tarz yaz…</option>
          </Select>
          {showCustomInput && (
            <input
              type="text"
              className="input-field"
              value={r.value}
              placeholder="Özel kurgu ritmi yazın"
              aria-label="Kurgu tarzı (özel)"
              onChange={(e) => set(r.index, e.target.value)}
            />
          )}
        </div>
      );
    }

    const guncelle = (v: string) => {
      if (r.index >= 0) set(r.index, v);
      else if (r.key === 'amac' || r.key === 'sure' || r.key === 'platform' || r.key === 'ton' || r.key === 'izleyici' || r.key === 'referans') {
        onChange(setBriefLine(briefMd, r.key, v));
      }
    };

    return (
      <div key={r.key || r.index} className={`brief-field ${m.long ? 'wide' : ''}`}>
        <div className="brief-label-row">
          <label htmlFor={id}>
            {compact ? r.label.replace(/\s*\(.*\)\s*$/, '') : r.label}
            {m.required && <span className="req" aria-label="zorunlu"> *</span>}
          </label>
          {m.help && <InfoTip text={m.help} label={`${r.label} açıklaması`} prose />}
          {drafted.has(r.index) && <span className="draft-tag">Taslaktan</span>}
        </div>
        {m.long
          ? <AutoText {...common} rows={compact ? 1 : 2} onChange={(e) => guncelle(e.target.value)} />
          : <input {...common} onChange={(e) => guncelle(e.target.value)} />}
        {BAGLI_DEGIL[r.key] && <p className="hint bagli-degil" data-testid={`bagli-degil-${r.key}`}>{BAGLI_DEGIL[r.key]}</p>}
        {drafted.has(r.index) && dayanaklar[r.key] && (
          <p className="hint dayanak" data-testid={`dayanak-${r.key}`}>Dayanak: &ldquo;{dayanaklar[r.key]}&rdquo;</p>
        )}
        {m.options && (
          <div className="chip-row" role="group" aria-label={`${r.label} seçenekleri`}>
            {m.options.map((o) => (
              <button key={o} type="button" className={`chip ${r.value === o ? 'on' : ''}`} aria-pressed={r.value === o}
                onClick={() => guncelle(o)}>{o}</button>
            ))}
          </div>
        )}
      </div>
    );
  };

  const byKey = Object.fromEntries(required.map((r) => [r.key, r])) as Record<string, (typeof rows)[number] | undefined>;
  const temelSatir = (key: 'amac' | 'sure' | 'platform', label: string, idx: number): (typeof rows)[number] =>
    byKey[key] ?? { index: idx, prefix: `- ${label}:`, label, key, value: '' };
  const amacRow = temelSatir('amac', 'Amaç', -1);
  const sureRow = temelSatir('sure', 'Süre hedefi', -2);
  const platformRow = temelSatir('platform', 'Platform ve en-boy oranı', -3);
  const planDeger = briefDegeri(briefMd, 'plan');
  const bolgeDolu = !onTerritory || (territoryText ?? '').split(/[,;\s]+/).some(Boolean);

  const showAnlatim = section === 'all' || section === 'anlatim';
  const showTemel = section === 'all' || section === 'temel';
  const showAyrinti = section === 'all' || section === 'ayrinti';

  const leftOrder = ['ton', 'kurgu', 'izleyici', 'referans'];
  const rightOrder = ['zorunlu', 'yasak', 'ses', 'muzik', 'teslim'];
  const anayasaEksik: { key: 'ton' | 'izleyici' | 'referans'; label: string; idx: number }[] = [
    { key: 'ton', label: 'Ton', idx: -10 },
    { key: 'izleyici', label: 'İzleyici', idx: -11 },
    { key: 'referans', label: 'Referans', idx: -12 },
  ];
  const mevcutSol = optional.filter((r) => LEFT_COL_KEYS.has(r.key));
  const solAnahtar = new Set(mevcutSol.map((r) => r.key));
  const leftColRows = [
    ...mevcutSol,
    ...anayasaEksik
      .filter((e) => !solAnahtar.has(e.key))
      .map((e) => ({ index: e.idx, prefix: `- ${e.label}:`, label: e.label, key: e.key, value: '' })),
  ].sort((a, b) => leftOrder.indexOf(a.key) - leftOrder.indexOf(b.key));
  const rightColRows = optional
    .filter((r) => !LEFT_COL_KEYS.has(r.key))
    .sort((a, b) => {
      const ia = rightOrder.indexOf(a.key);
      const ib = rightOrder.indexOf(b.key);
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib);
    });

  // Brief metninden Başlangıç'ın (Temel bilgiler) boş alanlarını doldurma.
  const dolanlar = rows.filter((x) => drafted.has(x.index)).map((x) => x.label.split('(')[0].trim());
  const briefBekleyen = !briefKirli ? null : dolanlar.length > 0
    ? `${dolanlar.length} alan dolduruldu: ${dolanlar.join(', ')}. Kontrol edip Başlangıç'a kaydedin.`
    : "Başlangıç bilgilerinde kaydedilmemiş değişiklik var.";
  const doldurSatiri = anlatim.trim() ? (
    <div className="actions-row story-actions brief-doldur">
      <span className="hint" style={{ flex: 1 }} role={briefBekleyen ? 'status' : undefined}>
        {briefBekleyen ?? "Brief metninizden Başlangıç'ın yalnızca boş alanları doldurulur; dolu alanlara dokunulmaz."}
      </span>
      {briefBekleyen && onBriefKaydet && <button type="button" className="btn btn-primary" onClick={onBriefKaydet}>Başlangıç'a kaydet</button>}
      <button type="button" className="btn" disabled={drafting || chars > MAX_ANLATIM} onClick={draft}>
        {drafting ? 'Hazırlanıyor...' : "Brief'ten Başlangıç alanlarını doldur"}
      </button>
    </div>
  ) : null;

  return (
    <div className="brief-form">
      {showAnlatim && (chrome ? (
        <section className="panel story-panel">
          <div className="panel-title"><span>1. Filminizi anlatın</span></div>
          <p className="hint">
            Fikir, sinopsis, plan listesi ya da tam senaryo yazabilir veya yapıştırabilirsiniz. Metniniz olduğu gibi kaydedilir.
            <InfoTip prose label="Anlatım kutusu hakkında"
              text="Fikir ve sinopsis yerel modelle sinopsise genişletilir ya da düzenlenir; plan listesi ve tam senaryo özetlenmeden plan ve sahnelere çevrilir. Yeni olay uydurulmaz. Metniniz filmin klasörüne (00_brief/anlatim.md) kaydedilir ve görsel süreklilik önerisi de ondan beslenir." />
          </p>
          <textarea className="input-field story-input" rows={genis ? 22 : (chrome ? 6 : 10)} value={anlatim} onChange={(e) => onAnlatim(e.target.value)}
            onBlur={(e) => { void anlatimKaydet(e.target.value); }}
            placeholder="örnek: Yağmurlu bir sabahı anlatan, 10 saniyelik sakin bir YouTube filmi. Kahve, pencere, şehir."
            aria-label="Filmin anlatımı" />
          <AnlatimTurRozet slug={slug} tur={anlatimTur} onTur={(t) => onAnlatimTur?.(t)} notify={notify} />
          <div className="actions-row story-actions">
            <span className={`hint mono ${chars > MAX_ANLATIM ? 'warn-text' : ''}`}>{chars.toLocaleString('tr-TR')} / {MAX_ANLATIM.toLocaleString('tr-TR')} karakter</span>
            <AnlatimKaydetSatiri durum={anlatimDurum} kaydediliyor={anlatimKaydediliyor} bos={!anlatim.trim()} onKaydet={() => { void anlatimKaydet(anlatim, slug, true); }} />
            {uzunAnlatim && (
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setGenis((g) => !g)}>{genis ? 'Küçült' : 'Tamamını göster'}</button>
            )}
          </div>
          {doldurSatiri}
        </section>
      ) : (
        <div className="anlatim-govde">
          <p className="hint">
            Fikir, sinopsis, plan listesi ya da tam senaryo yazabilir veya yapıştırabilirsiniz. Metniniz olduğu gibi kaydedilir.
            <InfoTip prose label="Anlatım kutusu hakkında"
              text="Fikir ve sinopsis yerel modelle sinopsise genişletilir ya da düzenlenir; plan listesi ve tam senaryo özetlenmeden plan ve sahnelere çevrilir. Yeni olay uydurulmaz. Metniniz filmin klasörüne (00_brief/anlatim.md) kaydedilir ve görsel süreklilik önerisi de ondan beslenir." />
          </p>
          <textarea className="input-field story-input" rows={genis ? 22 : (chrome ? 6 : 10)} value={anlatim} onChange={(e) => onAnlatim(e.target.value)}
            onBlur={(e) => { void anlatimKaydet(e.target.value); }}
            placeholder="örnek: Yağmurlu bir sabahı anlatan, 10 saniyelik sakin bir YouTube filmi. Kahve, pencere, şehir."
            aria-label="Filmin anlatımı" />
          <AnlatimTurRozet slug={slug} tur={anlatimTur} onTur={(t) => onAnlatimTur?.(t)} notify={notify} />
          <div className="actions-row story-actions">
            <span className={`hint mono ${chars > MAX_ANLATIM ? 'warn-text' : ''}`}>{chars.toLocaleString('tr-TR')} / {MAX_ANLATIM.toLocaleString('tr-TR')} karakter</span>
            <AnlatimKaydetSatiri durum={anlatimDurum} kaydediliyor={anlatimKaydediliyor} bos={!anlatim.trim()} onKaydet={() => { void anlatimKaydet(anlatim, slug, true); }} />
            {uzunAnlatim && (
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setGenis((g) => !g)}>{genis ? 'Küçült' : 'Tamamını göster'}</button>
            )}
          </div>
          {doldurSatiri}
        </div>
      ))}

      {showTemel && (
        <section className="panel">
          <div className="panel-title">
            <span>Temel bilgiler</span>
          </div>
          <TurSecici briefMd={briefMd} onChange={onChange} sosyalProfil={sosyalProfil} sosyalDurum={sosyalDurum} sosyalDurumUyari={sosyalDurumUyari} />
          <div className="brief-temel-grid">
            {field(amacRow, true)}
            {field(sureRow, true)}
            <div className="brief-field">
              <div className="brief-label-row">
                <label htmlFor="brief-plan">Tahmini plan sayısı</label>
                <InfoTip text="Filmin yaklaşık kaç plandan (çekimden) oluşacağı. Süreyle birlikte ortalama plan süresini ve tempoyu gösterir." label="Tahmini plan sayısı açıklaması" prose />
              </div>
              <input id="brief-plan" className="input-field" inputMode="numeric" value={planDeger} placeholder="örnek: 17"
                onChange={(e) => onChange(setBriefLine(briefMd, 'plan', e.target.value))} />
            </div>
            {field(platformRow, true)}
            {onTerritory && (
              <div className="brief-field">
                <div className="brief-label-row">
                  <label htmlFor="brief-bolge">Gösterim bölgesi<span className="req" aria-label="zorunlu"> *</span></label>
                  <InfoTip text="Film hangi ülkelerde gösterilecek? Ülke kodlarını virgülle yazın. AB, UK, KR ve ABD, MiniMax H3 lisansı gereği seçilemez. H3 lisans onayı Kapılar adımındadır." label="Gösterim bölgesi açıklaması" prose />
                </div>
                <input id="brief-bolge" className="input-field mono" value={territoryText ?? ''} aria-invalid={!bolgeDolu}
                  onChange={(e) => onTerritory(e.target.value)} placeholder="TR" />
              </div>
            )}
            {byKey.gpu && field(byKey.gpu, true)}
          </div>
          <TempoIpucu sure={byKey.sure?.value ?? ''} plan={planDeger} tur={turSecimi(briefMd)} />
        </section>
      )}

      {section === 'all' && afterRequired}

      {showAyrinti && section === 'ayrinti' && ayrintiGorunen !== 'yok' && (
        <section className="panel brief-oneri">
          <div className="actions-row">
            <p className="hint" style={{ flex: 1, margin: 0 }}>
              Senaryonuzdan ton, yasaklar, referans, kurgu tarzı, zorunlu içerik, izleyici, ses ve müzik önerilir; ton, yasak, referans ve zorunlu içerik metinden alıntıyla dayanır. Yalnızca boş alanlar dolar ve
              &quot;Taslaktan&quot; etiketi alır; hiçbir şey siz kaydedene kadar yazılmaz.
            </p>
            <button type="button" className="btn" disabled={suggesting} onClick={() => { void suggestFromScript(); }}>
              {suggesting ? 'Öneriler hazırlanıyor...' : 'Senaryodan ton & kurgu öner'}
            </button>
          </div>
          {oneriUyari.length > 0 && (
            <ul className="hint" role="status">{oneriUyari.map((u) => <li key={u}>{u}</li>)}</ul>
          )}
          {oneriBayat && (
            <div className="brief-summary-bar is-warn" role="status">
              <span>Senaryo değişti, önerileri güncelle?</span>
              <button type="button" className="btn btn-sm" disabled={suggesting} onClick={() => { void suggestFromScript(); }}>
                Güncelle
              </button>
            </div>
          )}
        </section>
      )}

      {showAyrinti && section === 'ayrinti' && ayrintiGorunen !== 'yok' && (
        <div className={`brief-ayrinti-grid${ayrintiGorunen === 'hepsi' ? '' : ' tek'}`}>
          {ayrintiGorunen !== 'sag' && <section className="panel brief-ayrinti-col">
            <div className="panel-title">
              <span>Görsel &amp; Anlatı Anayasası</span>
              <span className="brief-tab-badge tone-info">
                {leftColRows.filter((r) => r.value.trim()).length}/{leftColRows.length}
              </span>
            </div>
            <div className="brief-ayrinti-stack">
              {leftColRows.map((r) => field(r, r.key === 'referans' ? false : true))}
            </div>
          </section>}

          {ayrintiGorunen !== 'sol' && <section className="panel brief-ayrinti-col">
            <div className="panel-title">
              <span>Kurallar, Ses &amp; Teslimat</span>
              <span className="brief-tab-badge tone-info">
                {rightColRows.filter((r) => r.value.trim()).length + extra.filter((r) => r.value.trim()).length}/
                {rightColRows.length + extra.length}
              </span>
            </div>
            <div className="brief-ayrinti-stack">
              {rightColRows.map((r) => field(r, true))}
              {extra.length > 0 && (
                <div className="brief-extra-group">
                  <div className="brief-extra-head">
                    <span>Özel Notlar</span>
                    <span className="hint">Brief dosyasındaki ek satırlar</span>
                  </div>
                  {extra.map((r) => (
                    <div key={r.index} className="brief-field">
                      <label htmlFor={`brief-${r.index}`}>{r.label}</label>
                      <AutoText
                        id={`brief-${r.index}`}
                        className="input-field"
                        rows={1}
                        value={r.value}
                        onChange={(e) => set(r.index, e.target.value)}
                      />
                    </div>
                  ))}
                </div>
              )}
            </div>
          </section>}
        </div>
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
      <OneriPenceresi
        acik={bekleyenOneri !== null}
        baslik="Senaryodan gelen öneriler"
        aciklama="Şu alanlarda sizin yazdığınız metin var. Mevcut metinlerinizi koruyabilir veya önerilenlerle değiştirebilirsiniz."
        cakismalar={bekleyenOneri?.clashes.map<OneriCakisma>((c) => ({ etiket: c.label, mevcut: c.mevcut, onerilen: c.value })) ?? []}
        onKoru={() => {
          if (!bekleyenOneri) return;
          const b = bekleyenOneri;
          setBekleyenOneri(null);
          uygulaOneri(b.guncel, b.fills, b.yeniSatirlar, b.res);
        }}
        onDegistir={() => {
          if (!bekleyenOneri) return;
          const b = bekleyenOneri;
          const hepsi = { ...b.fills };
          for (const c of b.clashes) hepsi[c.index] = c.value;
          setBekleyenOneri(null);
          uygulaOneri(b.guncel, hepsi, b.yeniSatirlar, b.res);
        }}
      />
    </div>
  );
}
