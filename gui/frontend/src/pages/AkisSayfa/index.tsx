import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { akisKilitKapat, akisKilitTemizle, akisKilitYaz, useAkisSayfa, type AkisSayfa } from '../../lib/akisSayfa';
import { AdimMenusu } from './AdimMenusu';
import { AkisHataSiniri } from './AkisHataSiniri';
import { AksiyonCubugu } from './AksiyonCubugu';
import { BaslikSatiri } from './BaslikSatiri';
import { CalismaAlani } from './CalismaAlani';
import { filmBicimi, filmBolge, filmGpu, UstCubuk } from './UstCubuk';
import { VeriDurumu } from './VeriDurumu';
import { YonlendirmeSeridi } from './YonlendirmeSeridi';
import { useCanliYenileme } from './useCanliYenileme';
import { useGosterilenVeri } from './canliVeri';
import { sonrakiSecim } from './otomatikIlerle';
import { useAdimSecimi } from './useAdimSecimi';
import { pilotHedefi } from './pilotYonlendir';
import { adimAdresi, aracHedefi, VARSAYILAN_ADRES } from './adresHedefi';
import { useAdresSecimi, type AdresYaz } from './useAdres';
import { kolonluSekme } from './ucKolon/UretimKolonlari';
import { PlanCekmecesi } from './cekmece/PlanCekmecesi';
import { PlanSecici } from './cekmece/PlanSecici';
import { CEKIM_ADIMI, useUretimDuzeni } from './ucKolon/useUretimDuzeni';
import { KolonOnbellegiBaglami, onbellekOlustur } from './ucKolon/kolonOnbellegi';
import type { ProjectState, TelemetryData } from '../../types';
import './akisSayfa.css';

export { durumImzasi } from './canliVeri';
interface Props {
  slug: string;
  /** Rotanın aşama parçası; açılışta ve geri/ileri ile seçilecek adımı belirler (şema: `adresHedefi.ts`). */
  adres?: string;
  /** Seçim değişince adresi yazar (FilmWorkspace rotayı günceller); verilmezse adres hiç değişmez. */
  onAdres?: AdresYaz;
  notify?: (msg: string) => void;
  onPilotChanged?: () => void;
  onSaved?: () => void;
  /** Çalışma alanı sürümü; canlı yenileme bunu artırmaz. */
  refreshTick?: number;
  onKirli?: (kirli: boolean) => void;
  /** Onay başarıyla kaydedilince de çağrılır (yönlendirmeden bağımsız bildirim). */
  onEylemBitti?: () => void;
  /** Arka planda iş (pilot, model) çalışıyorsa sayfa 5 sn'de bir yeniden okunur. */
  isCalisiyor?: boolean;
  /** Üretim adımları: durumlar (`gui_stages`) ve gömülü ekranların prop'ları (FilmWorkspace'ten). */
  projectState?: ProjectState | null;
  telemetry?: TelemetryData | null;
  onJobStarted?: (jobId: string) => void;
  /** Üst çubuk: durum dosyasını yeniden tara (FilmWorkspace `refreshDurum`); yoksa "Yenile" çıkmaz. */
  onDurumYenile?: () => void | Promise<void>;
  durumYenileniyor?: boolean;
  /** Üst çubuk: film klasörünü Finder'da aç (FilmWorkspace `revealRoot`); yoksa düğme çıkmaz. */
  onFinderAc?: () => void;
  /** Otomatik pilot çubuğu: göster/gizle tercihi (FilmWorkspace sahibi) ve çubuğu üreten render-prop (gezinme işleyicisini sayfa verir). */
  pilotGoster?: boolean;
  onPilotGosterDegis?: () => void;
  pilot?: (onNavigate: PilotGit) => ReactNode;
}

/** Pilotun gezinme isteği; `otomatik`: iş bitince kendiliğinden (adres geçmişe eklenmez). */
type PilotGit = (sekme: string, otomatik?: boolean) => void;

const YOK = () => undefined;
const CANLI_ARALIK_MS = 5000;

interface Yonlendirme { metin: string; oncekiId: string | null; oncekiAd: string | null }

/** Render-prop hata sınırının içinde çağrılır: çubuğun üretimi de sınırın kapsamındadır. */
function PilotAlani({ uret, onNavigate }: { uret: NonNullable<Props['pilot']>; onNavigate: PilotGit }) {
  return <>{uret(onNavigate)}</>;
}

/** Akış tek sayfa (filmin tek ekranı): üst menü, başlık satırı, çalışma alanı, yapışkan alt çubuk. */
export function AkisSayfaGorunumu({ slug, adres = VARSAYILAN_ADRES, onAdres, notify = YOK, onPilotChanged = YOK, onSaved = YOK, refreshTick = 0, onKirli = YOK, onEylemBitti = YOK, isCalisiyor = false, projectState, telemetry = null, onJobStarted, onDurumYenile, durumYenileniyor = false, onFinderAc, pilotGoster = false, onPilotGosterDegis, pilot }: Props) {
  const { veri: gelen, yukleniyor, hata, yenile, uygula } = useAkisSayfa(slug, { aralikMs: isCalisiyor ? CANLI_ARALIK_MS : null });
  // Gömülü formda kaydedilmemiş değişiklik: arka plandan gelen farklı durum bekletilir (şerit çıkar).
  const [kirli, setKirli] = useState(false);
  const { veri, durumDegisti, goster } = useGosterilenVeri(slug, gelen, kirli);
  // projectState === null: FilmWorkspace durumu henüz yüklüyor (undefined: hiç verilmedi).
  const { adimlar, seciliId, setSecili, secimBekliyor } = useAdimSecimi(slug, veri, projectState?.gui_stages, projectState === null);
  useAdresSecimi({ slug, veri, adimlar, adres, setSecili, onAdres });
  const [tekrarDeniyor, setTekrarDeniyor] = useState(false);
  // Plan çekmecesi ve Çekim plan seçimi; çekmece kapanınca açan öğe yoksa odak kaydırma alanına döner.
  const kaydirmaRef = useRef<HTMLDivElement | null>(null);
  const duzen = useUretimDuzeni(seciliId, kaydirmaRef);
  // Kolon ve çekmece verisi için tek önbellek (sayfa slug başına yeniden bağlanır: FilmWorkspace `key={slug}`).
  const [onbellek] = useState(onbellekOlustur);
  const { cekmece } = duzen;
  useEffect(() => { setTekrarDeniyor(false); }, [slug]);
  const kirliBildir = (k: boolean) => { setKirli(k); onKirli(k); };

  useCanliYenileme(isCalisiyor, refreshTick, yenile);
  const [yonlendirme, setYonlendirme] = useState<Yonlendirme | null>(null);
  const veriRef = useRef<AkisSayfa | null>(null);
  const seciliRef = useRef<string | null>(null);
  // AutopilotBar iş aboneliğinden dakikalar sonra çağırabilir: kararlı sarmalayıcı hep güncel pilotGit'i çağırır.
  const pilotGitRef = useRef<PilotGit>(() => undefined);
  const pilotGitKararli = useCallback<PilotGit>((sekme, otomatik) => pilotGitRef.current(sekme, otomatik), []);
  const slugRef = useRef(slug);
  slugRef.current = slug;
  veriRef.current = veri;
  seciliRef.current = seciliId;

  /** Seçim adresi de yazar: `yerine` false ise geri/ileri ile bu adıma dönülebilir. */
  const secVeYaz = (id: string, yerine: boolean) => { setSecili(id); onAdres?.(adimAdresi(id), yerine); };
  const sec = (id: string) => { setYonlendirme(null); secVeYaz(id, false); };

  /** Eylem sonrası taze veriyle karar: yalnız slug ve seçim eylemden beri değişmediyse uygulanır.
   * Yalnız hazırlıkta etkilidir: `sonrakiSecim` yalnız eski "şimdi" seçiliyken ve hazırlık adımına ilerletir. */
  const karar = (onceki: AkisSayfa, yeni: AkisSayfa, seciliId: string, s: string) => {
    if (slugRef.current !== s || seciliRef.current !== seciliId) return;
    const k = sonrakiSecim(onceki, yeni, seciliId, true);
    if (!k.ileti) { setYonlendirme(null); return; }
    const eski = onceki.adimlar.find((a) => a.id === seciliId);
    if (k.secilecek) secVeYaz(k.secilecek, true);
    else setSecili(seciliId);
    setYonlendirme({ metin: k.ileti, oncekiId: k.secilecek ? seciliId : null, oncekiAd: k.secilecek ? (eski?.ad ?? null) : null });
  };

  // yenile() eylemden sonra başlayan istekten gelen veriyle çözülür; arka plan yenilemeleri karar vermez.
  // Eylem sonucu kullanıcının kendi işidir: form kirli olsa da gösterilir.
  const eylemBitti = async () => {
    // onceki = ekranda gösterilen veri; form kirliyken bekletilmiş (daha eski) veri olabilir, bilerek.
    const onceki = veriRef.current;
    const seciliId = seciliRef.current;
    const s = slug;
    const yeni = await yenile();
    if (!yeni || slugRef.current !== s) return;
    goster(yeni);
    if (onceki && seciliId) karar(onceki, yeni, seciliId, s);
  };

  const tekrarDene = async () => {
    setTekrarDeniyor(true);
    try { await yenile(); } finally { setTekrarDeniyor(false); }
  };

  if (!veri || veri.adimlar.length === 0) {
    return <VeriDurumu bos={veri !== null} tekrarDeniyor={tekrarDeniyor} hata={hata} yukleniyor={yukleniyor} onTekrarDene={() => { void tekrarDene(); }} />;
  }

  const sira = Math.max(0, adimlar.findIndex((a) => a.id === seciliId));
  const adim = adimlar[sira];
  const hazirlik = adim.faz === 'hazirlik';
  const simdi = veri.adimlar.find((a) => a.id === veri.simdi) ?? null;
  const donusHedef = simdi ?? adimlar.find((a) => a.uretim?.durum === 'siradaki') ?? null;
  const donus = donusHedef && donusHedef.id !== adim.id ? { id: donusHedef.id, ad: donusHedef.ad, sirada: simdi === null } : null;
  // Eski sunucu `sonraki_ekran` göndermeyebilir: yoksa ana eylem düğmesi çıkmaz.
  const se = veri.sonraki_ekran;
  const anaId = se && typeof se.sekme === 'string' ? `uretim:${se.sekme}` : null;
  const ana = anaId && veri.simdi === null && adimlar.some((a) => a.id === anaId) ? { id: anaId, ad: se?.ad ?? '', etiket: se?.ad ?? '' } : null;

  /** Pilotun eski sekme adı → bu sayfadaki adım. Tıklama adresi geçmişe ekler; iş sonrası otomatik gezinme yerine yazar. İstek göndermez. */
  const pilotGit: PilotGit = (sekme, otomatik = false) => {
    const id = pilotHedefi(sekme, adimlar, veri);
    if (id === null) { notify(`Pilot hedefi bu sayfada bulunamadı: ${sekme}`); return; }
    setYonlendirme(null);
    secVeYaz(id, otomatik);
  };
  /** Gömülü araç düğmeleri ("Brief'i doldurun", "Kadro ve mekânlar adımına geç"): kullanıcı gezinmesi gibi seçer. */
  const aracaGit = (sekme: 'brief' | 'mimari') => {
    const id = aracHedefi(sekme, adimlar, veri);
    if (id === null) notify('Bu isteğin adımı akışta bulunamadı.');
    else sec(id);
  };
  pilotGitRef.current = pilotGit;

  /** Planları Çekim'in plan seçimine yazar (iş başlatmaz); Çekim'i aynı işleyicide seçer (seçim temizlenmesin). */
  const cekimdeSec = (planlar: string[]) => {
    if (!adimlar.some((a) => a.id === CEKIM_ADIMI)) return;
    duzen.cekimSecimiYaz(planlar);
    if (adim.id !== CEKIM_ADIMI) sec(CEKIM_ADIMI);
  };
  const onceki = adimlar[sira - 1] ?? null;
  const sonraki = adimlar[sira + 1] ?? null;
  const kolonlu = adim.uretim ? kolonluSekme(adim.uretim.sekme) : false;
  const kolon = {
    cekimSecimi: duzen.cekimSecimi, onSec: sec, onCekimSecimi: cekimdeSec,
    geri: onceki ? { id: onceki.id, ad: onceki.ad } : null,
    donus: donus ? { id: donus.id, ad: donus.ad, sirada: donus.sirada } : null,
    ileri: sonraki ? { id: sonraki.id, ad: sonraki.ad } : null,
    onPlan: cekmece.ac, ekTick: duzen.ekTick, asama: adim.uretim?.durum,
    planSecici: (planlar: string[]) => <PlanSecici planlar={planlar} onSec={(id, acan) => cekmece.ac(id, acan, planlar)} />,
  };

  /** PUT sonucu yalnız istek başladığındaki film hâlâ açıksa uygulanır (s = istekten önce yakalanan slug). */
  const kilitSonrasi = async (s: string, yeni: AkisSayfa) => {
    if (slugRef.current !== s) return;
    karar(veri, yeni, adim.id, s);
    uygula(yeni);
    goster(yeni);
    const son = await yenile();
    if (son && slugRef.current === s) goster(son);
  };

  const kilitAc = async (neden: string) => { const s = slug; await kilitSonrasi(s, await akisKilitYaz(s, adim.id, true, neden)); };

  const kilitKapat = async () => { const s = slug; await kilitSonrasi(s, await akisKilitKapat(s, adim.id)); };

  const kaydedildi = () => {
    onSaved();
    // Kayıtla tamamlanan adımda eski kilit kaydı kalmasın (en iyi çaba; ilerleme mantığını etkilemez).
    void akisKilitTemizle(slug).catch(() => undefined);
    void eylemBitti();
  };

  const onaylandi = () => {
    void eylemBitti();
    onEylemBitti();
  };

  return (
    <KolonOnbellegiBaglami.Provider value={onbellek}>
    <div className="akis-sayfa">
      <UstCubuk simdiAd={simdi?.ad ?? null} baslik={projectState?.title || slug}
        bicim={filmBicimi(projectState)} bolge={filmBolge(projectState)} gpu={filmGpu(projectState)}
        onDurumYenile={onDurumYenile} durumYenileniyor={durumYenileniyor} onFinderAc={onFinderAc}
        pilotGoster={pilotGoster} onPilotGosterDegis={onPilotGosterDegis} />
      <AdimMenusu adimlar={adimlar} seciliId={adim.id} onSec={sec} />
      {pilotGoster && pilot && (
        <div className="akis-pilot">
          <AkisHataSiniri baslik="Otomatik pilot çubuğu"><PilotAlani uret={pilot} onNavigate={pilotGitKararli} /></AkisHataSiniri>
        </div>
      )}
      <BaslikSatiri adim={adim} sira={sira + 1} toplam={adimlar.length} simdiMi={adim.id === veri.simdi} />
      <div className="akis-kaydirma" ref={kaydirmaRef} tabIndex={-1}>
        {hazirlik && durumDegisti && gelen && (
          <div className="akis-serit s-eskimis akis-durum-degisti" role="status" data-testid="akis-durum-degisti">
            <p>Durum değişti.</p>
            <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => goster(gelen)}>Yenile</button>
          </div>
        )}
        {hata && (
          <p className="akis-serit s-eskimis" role="alert">Güncel durum alınamadı: {hata}. Son bilinen durum gösteriliyor.</p>
        )}
        {secimBekliyor ? <main className="akis-calisma"><p role="status">Yükleniyor…</p></main> : (
          <CalismaAlani slug={slug} adim={adim} simdi={simdi} onKilitAc={kilitAc} onKilitKapat={kilitKapat}
            notify={notify} refreshTick={refreshTick} onKirli={kirliBildir} onPilotChanged={onPilotChanged} onSaved={kaydedildi} onOnaylandi={onaylandi} onYenile={() => { void yenile(); }} onAracaGit={aracaGit}
            projectState={projectState ?? null} telemetry={telemetry} onJobStarted={onJobStarted} kolon={kolon} />)}
      </div>
      {yonlendirme && <YonlendirmeSeridi {...yonlendirme} onGeriDon={sec} />}
      {/* Üç kolonlu adımda tek alt eylem kabuğun içindedir (AdimEylemi); bu çubuk çizilmez. */}
      {!kolonlu && (
        <AksiyonCubugu onceki={onceki} sonraki={sonraki}
          donus={donus} onSec={sec} ana={ana} hazirlikSecili={hazirlik} />
      )}
      {/* Yerel modal <dialog>: üst katmanda açılır, sayfanın geri kalanını tarayıcı kilitler (elle `inert` yok). */}
      {cekmece.planId !== null && (
        <AkisHataSiniri baslik="Plan çekmecesi" sifirla={cekmece.planId} eylem={{ metin: 'Kapat', onClick: cekmece.kapat }}>
          <PlanCekmecesi slug={slug} planId={cekmece.planId} planlar={cekmece.planlar} refreshTick={refreshTick + duzen.ekTick}
            onTazele={duzen.tazele} onKapat={cekmece.kapat} onGezin={(yon) => cekmece.sonraki(cekmece.planlar, yon)}
            onAdim={(id) => { cekmece.kapat(); sec(id); }}
            onCekimdeSec={(id) => { cekmece.kapat(); cekimdeSec([id]); }}
            notify={notify} onJobStarted={onJobStarted} />
        </AkisHataSiniri>
      )}
    </div>
    </KolonOnbellegiBaglami.Provider>
  );
}
