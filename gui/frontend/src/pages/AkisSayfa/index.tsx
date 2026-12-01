import { useEffect, useRef, useState } from 'react';
import { useAkisSayfa } from '../../lib/akisSayfa';
import { AkisHataSiniri } from './AkisHataSiniri';
import type { AkisSayfaProps } from './akisSayfaProps';
import { BaslikSatiri } from './BaslikSatiri';
import { CalismaAlani } from './CalismaAlani';
import { SayfaCekmecesi } from './cekmece/SayfaCekmecesi';
import { filmBicimi, filmBolge, filmGpu, UstCubuk } from './UstCubuk';
import { VeriDurumu } from './VeriDurumu';
import { YonlendirmeSeridi } from './YonlendirmeSeridi';
import { useCanliYenileme } from './useCanliYenileme';
import { useGosterilenVeri } from './canliVeri';
import { aracHedefi, VARSAYILAN_ADRES } from './adresHedefi';
import { useKilitEylemleri } from './useKilitEylemleri';
import { usePilotGezinme, type PilotGit } from './usePilotGezinme';
import { hedefler13 } from './onUcAdim/hedefler13';
import { Serit13 } from './onUcAdim/Serit13';
import { useSayfa13 } from './onUcAdim/useSayfa13';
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

/** Akış tek sayfa (filmin tek ekranı): üst çubuk, 13 adımlık şerit, başlık satırı, çalışma alanı (üç kolon + tek alt eylem). */
export function AkisSayfaGorunumu({ slug, adres = VARSAYILAN_ADRES, onAdres, notify = YOK, onPilotChanged = YOK, onSaved = YOK, refreshTick = 0, onKirli = YOK, onEylemBitti = YOK, isCalisiyor = false, projectState, telemetry = null, onJobStarted, onDurumYenile, durumYenileniyor = false, onFinderAc, pilotGoster = false, onPilotGosterDegis, pilot }: AkisSayfaProps) {
  const { veri: gelen, yukleniyor, hata, yenile, uygula } = useAkisSayfa(slug, { aralikMs: isCalisiyor ? CANLI_ARALIK_MS : null });
  // Gömülü formda kaydedilmemiş değişiklik: arka plandan gelen farklı durum bekletilir (şerit çıkar).
  const [kirli, setKirli] = useState(false);
  const { veri, durumDegisti, goster } = useGosterilenVeri(slug, gelen, kirli);
  const s13 = useSayfa13({ slug, veri, projectState, adres, onAdres, refreshTick });
  const { birlesik, a13, durumlar, secim, setSecili, secimBekliyor, secVeYaz } = s13;
  const [tekrarDeniyor, setTekrarDeniyor] = useState(false);
  useEffect(() => { setTekrarDeniyor(false); }, [slug]);
  // Plan çekmecesi kapanınca açan öğe yoksa odak kaydırma alanına döner.
  const kaydirmaRef = useRef<HTMLDivElement | null>(null);
  const { duzen, onbellek, bagla } = useKolonBaglami(secim?.anahtar ?? null, kaydirmaRef);
  useCanliYenileme(isCalisiyor, refreshTick, yenile);

  const eylem = useKilitEylemleri({ slug, veri, seciliId: s13.eylemId, yenile, uygula, goster, setSecili, secVeYaz, onSaved, onEylemBitti });
  const sec = (anahtar: string) => { eylem.setYonlendirme(null); secVeYaz(anahtar, false); };
  const pilotGit = usePilotGezinme({ birlesik, a13, durumlar, veri, notify, secVeYaz, yonlendirmeyiKapat: () => eylem.setYonlendirme(null) });

  const tekrarDene = async () => {
    setTekrarDeniyor(true);
    try { await yenile(); } finally { setTekrarDeniyor(false); }
  };

  if (!veri || veri.adimlar.length === 0 || !secim) {
    return <VeriDurumu bos={veri !== null} tekrarDeniyor={tekrarDeniyor} hata={hata} yukleniyor={yukleniyor} onTekrarDene={() => { void tekrarDene(); }} />;
  }

  const uretimSecili = Boolean(secim.birlesik?.uretim);
  const hedefler = hedefler13({ a13, birlesik, durumlar, veri, adimId: secim.adim.id, anahtar: secim.anahtar, uretimSecili });
  const { kolon, cekimdeSec } = bagla({ a13, adimId: secim.adim.id, hedefler, sec, asama: secim.birlesik?.uretim?.durum });
  /** Gömülü araç düğmeleri ("Brief'i doldurun", "Kadro ve mekânlar adımına geç"): kullanıcı gezinmesi gibi seçer. */
  const aracaGit = (sekme: 'brief' | 'mimari') => {
    const id = aracHedefi(sekme, birlesik, veri);
    if (id === null) notify('Bu isteğin adımı akışta bulunamadı.');
    else sec(id);
  };
  const kirliBildir = (k: boolean) => { setKirli(k); onKirli(k); };
  const eylemId = s13.eylemId ?? secim.anahtar;

  return (
    <KolonOnbellegiBaglami.Provider value={onbellek}>
      <div className="akis-sayfa">
        <UstCubuk simdiAd={hedefler.simdi?.ad ?? null} baslik={projectState?.title || slug}
          bicim={filmBicimi(projectState)} bolge={filmBolge(projectState)} gpu={filmGpu(projectState)}
          onDurumYenile={onDurumYenile} durumYenileniyor={durumYenileniyor} onFinderAc={onFinderAc}
          pilotGoster={pilotGoster} onPilotGosterDegis={onPilotGosterDegis} />
        <Serit13 adimlar={a13} durumlar={durumlar} seciliId={secim.adim.id} simdiId={s13.simdiId} onSec={(id) => sec(s13.adimAnahtariOf(id))} />
        {pilotGoster && pilot && (
          <div className="akis-pilot">
            <AkisHataSiniri baslik="Otomatik pilot çubuğu"><PilotAlani uret={pilot} onNavigate={pilotGit} /></AkisHataSiniri>
          </div>
        )}
        <BaslikSatiri secim={secim} durum={durumlar[secim.adim.id] ?? null} simdiMi={secim.birlesik?.id === veri.simdi} />
        <div className="akis-kaydirma" ref={kaydirmaRef} tabIndex={-1}>
          {!uretimSecili && durumDegisti && gelen && (
            <div className="akis-serit s-eskimis akis-durum-degisti" role="status" data-testid="akis-durum-degisti">
              <p>Durum değişti.</p>
              <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => goster(gelen)}>Yenile</button>
            </div>
          )}
          {hata && <p className="akis-serit s-eskimis" role="alert">Güncel durum alınamadı: {hata}. Son bilinen durum gösteriliyor.</p>}
          {secimBekliyor ? <main className="akis-calisma"><p role="status">Yükleniyor…</p></main> : (
            <CalismaAlani slug={slug} secim={secim} birlesik={birlesik} durum={durumlar[secim.adim.id] ?? null} hedefler={hedefler}
              ud={s13.ud} udHata={s13.udHata} onUdYenile={() => { void s13.udYenile(); }} onSec={sec}
              onKilitAc={(n) => eylem.kilitAc(eylemId, n)} onKilitKapat={() => eylem.kilitKapat(eylemId)}
              notify={notify} refreshTick={refreshTick} onKirli={kirliBildir} onPilotChanged={onPilotChanged} onSaved={eylem.kaydedildi} onOnaylandi={eylem.onaylandi}
              onYenile={() => { void yenile(); }} onAracaGit={aracaGit} projectState={projectState ?? null} telemetry={telemetry} onJobStarted={onJobStarted} kolon={kolon} />)}
        </div>
        {eylem.yonlendirme && <YonlendirmeSeridi {...eylem.yonlendirme} onGeriDon={sec} />}
        <SayfaCekmecesi slug={slug} duzen={duzen} refreshTick={refreshTick} sec={sec} cekimdeSec={cekimdeSec} notify={notify} onJobStarted={onJobStarted} />
      </div>
    </KolonOnbellegiBaglami.Provider>
  );
}
