import { useEffect, useRef, useState } from 'react';
import { useAkisSayfa } from '../../lib/akisSayfa';
import { AdimMenusu } from './AdimMenusu';
import { AkisHataSiniri } from './AkisHataSiniri';
import { AksiyonCubugu } from './AksiyonCubugu';
import { altCubukHedefleri } from './altCubukHedefleri';
import type { AkisSayfaProps } from './akisSayfaProps';
import { BaslikSatiri } from './BaslikSatiri';
import { CalismaAlani } from './CalismaAlani';
import { SayfaCekmecesi } from './cekmece/SayfaCekmecesi';
import { filmBicimi, filmBolge, filmGpu, UstCubuk } from './UstCubuk';
import { VeriDurumu } from './VeriDurumu';
import { YonlendirmeSeridi } from './YonlendirmeSeridi';
import { useCanliYenileme } from './useCanliYenileme';
import { useGosterilenVeri } from './canliVeri';
import { useAdimSecimi } from './useAdimSecimi';
import { adimAdresi, aracHedefi, VARSAYILAN_ADRES } from './adresHedefi';
import { useAdresSecimi } from './useAdres';
import { useKilitEylemleri } from './useKilitEylemleri';
import { usePilotGezinme, type PilotGit } from './usePilotGezinme';
import { kolonluSekme } from './ucKolon/UretimKolonlari';
import { KolonOnbellegiBaglami } from './ucKolon/kolonOnbellegi';
import { useKolonBaglami } from './ucKolon/useKolonBaglami';
import './akisSayfa.css';

export { durumImzasi } from './canliVeri';

const YOK = () => undefined;
const CANLI_ARALIK_MS = 5000;

/** Render-prop hata sınırının içinde çağrılır: çubuğun üretimi de sınırın kapsamındadır. */
function PilotAlani({ uret, onNavigate }: { uret: NonNullable<AkisSayfaProps['pilot']>; onNavigate: PilotGit }) {
  return <>{uret(onNavigate)}</>;
}

/** Akış tek sayfa (filmin tek ekranı): üst menü, başlık satırı, çalışma alanı, yapışkan alt çubuk. */
export function AkisSayfaGorunumu({ slug, adres = VARSAYILAN_ADRES, onAdres, notify = YOK, onPilotChanged = YOK, onSaved = YOK, refreshTick = 0, onKirli = YOK, onEylemBitti = YOK, isCalisiyor = false, projectState, telemetry = null, onJobStarted, onDurumYenile, durumYenileniyor = false, onFinderAc, pilotGoster = false, onPilotGosterDegis, pilot }: AkisSayfaProps) {
  const { veri: gelen, yukleniyor, hata, yenile, uygula } = useAkisSayfa(slug, { aralikMs: isCalisiyor ? CANLI_ARALIK_MS : null });
  // Gömülü formda kaydedilmemiş değişiklik: arka plandan gelen farklı durum bekletilir (şerit çıkar).
  const [kirli, setKirli] = useState(false);
  const { veri, durumDegisti, goster } = useGosterilenVeri(slug, gelen, kirli);
  // projectState === null: FilmWorkspace durumu henüz yüklüyor (undefined: hiç verilmedi).
  const { adimlar, seciliId, setSecili, secimBekliyor } = useAdimSecimi(slug, veri, projectState?.gui_stages, projectState === null);
  useAdresSecimi({ slug, veri, adimlar, adres, setSecili, onAdres });
  const [tekrarDeniyor, setTekrarDeniyor] = useState(false);
  useEffect(() => { setTekrarDeniyor(false); }, [slug]);
  // Plan çekmecesi kapanınca açan öğe yoksa odak kaydırma alanına döner.
  const kaydirmaRef = useRef<HTMLDivElement | null>(null);
  const { duzen, onbellek, bagla } = useKolonBaglami(seciliId, kaydirmaRef);
  useCanliYenileme(isCalisiyor, refreshTick, yenile);

  /** Seçim adresi de yazar: `yerine` false ise geri/ileri ile bu adıma dönülebilir. */
  const secVeYaz = (id: string, yerine: boolean) => { setSecili(id); onAdres?.(adimAdresi(id), yerine); };
  const eylem = useKilitEylemleri({ slug, veri, seciliId, yenile, uygula, goster, setSecili, secVeYaz, onSaved, onEylemBitti });
  const sec = (id: string) => { eylem.setYonlendirme(null); secVeYaz(id, false); };
  const pilotGit = usePilotGezinme({ adimlar, veri, notify, secVeYaz, yonlendirmeyiKapat: () => eylem.setYonlendirme(null) });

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
  const hedefler = altCubukHedefleri(adimlar, veri, sira);
  const { simdi } = hedefler;
  const { kolon, cekimdeSec } = bagla({ adimlar, adim, hedefler, sec });
  /** Gömülü araç düğmeleri ("Brief'i doldurun", "Kadro ve mekânlar adımına geç"): kullanıcı gezinmesi gibi seçer. */
  const aracaGit = (sekme: 'brief' | 'mimari') => {
    const id = aracHedefi(sekme, adimlar, veri);
    if (id === null) notify('Bu isteğin adımı akışta bulunamadı.');
    else sec(id);
  };
  const kirliBildir = (k: boolean) => { setKirli(k); onKirli(k); };
  const kolonlu = adim.uretim ? kolonluSekme(adim.uretim.sekme) : false;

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
            <AkisHataSiniri baslik="Otomatik pilot çubuğu"><PilotAlani uret={pilot} onNavigate={pilotGit} /></AkisHataSiniri>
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
          {hata && <p className="akis-serit s-eskimis" role="alert">Güncel durum alınamadı: {hata}. Son bilinen durum gösteriliyor.</p>}
          {secimBekliyor ? <main className="akis-calisma"><p role="status">Yükleniyor…</p></main> : (
            <CalismaAlani slug={slug} adim={adim} simdi={simdi} onKilitAc={(n) => eylem.kilitAc(adim.id, n)} onKilitKapat={() => eylem.kilitKapat(adim.id)}
              notify={notify} refreshTick={refreshTick} onKirli={kirliBildir} onPilotChanged={onPilotChanged} onSaved={eylem.kaydedildi} onOnaylandi={eylem.onaylandi}
              onYenile={() => { void yenile(); }} onAracaGit={aracaGit} projectState={projectState ?? null} telemetry={telemetry} onJobStarted={onJobStarted} kolon={kolon} />)}
        </div>
        {eylem.yonlendirme && <YonlendirmeSeridi {...eylem.yonlendirme} onGeriDon={sec} />}
        {/* Üç kolonlu adımda tek alt eylem kabuğun içindedir (AdimEylemi); bu çubuk çizilmez. */}
        {!kolonlu && <AksiyonCubugu onceki={hedefler.onceki} sonraki={hedefler.sonraki} donus={hedefler.donus} onSec={sec} ana={hedefler.ana} hazirlikSecili={hazirlik} />}
        <SayfaCekmecesi slug={slug} duzen={duzen} refreshTick={refreshTick} sec={sec} cekimdeSec={cekimdeSec} notify={notify} onJobStarted={onJobStarted} />
      </div>
    </KolonOnbellegiBaglami.Provider>
  );
}
