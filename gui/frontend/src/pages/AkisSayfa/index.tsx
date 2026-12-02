import { useRef, useState } from 'react';
import { useAkisSayfa } from '../../lib/akisSayfa';
import type { AkisSayfaProps } from './akisSayfaProps';
import { CalismaAlani } from './CalismaAlani';
import { BaslikYuvasiSaglayici } from './baslikYuvasi';
import { SayfaCekmecesi } from './cekmece/SayfaCekmecesi';
import { VeriDurumu } from './VeriDurumu';
import { YonlendirmeSeridi } from './YonlendirmeSeridi';
import { useCanliYenileme } from './useCanliYenileme';
import { useGosterilenVeri } from './canliVeri';
import { VARSAYILAN_ADRES } from './adresHedefi';
import { hedefler13 } from './onUcAdim/hedefler13';
import { useSayfa13 } from './onUcAdim/useSayfa13';
import { KolonOnbellegiBaglami } from './ucKolon/kolonOnbellegi';
import { useKolonBaglami } from './ucKolon/useKolonBaglami';
import { UstBantlar } from './UstBantlar';
import { useSayfaEylemleri } from './useSayfaEylemleri';
import { SEKANS_ALTI } from './onUcAdim/adres13';
import './akisSayfa.css';

export { durumImzasi } from './canliVeri';

const YOK = () => undefined;
const CANLI_ARALIK_MS = 5000;

/** Kaydırma alanının üstündeki durum bantları: bekletilen yeni durum ("Durum değişti") ve okuma hatası. */
function DurumBantlari({ goster, onGoster, hata }: { goster: boolean; onGoster: () => void; hata: string | null }) {
  return (
    <>
      {goster && (
        <div className="akis-serit s-eskimis akis-durum-degisti" role="status" data-testid="akis-durum-degisti">
          <p>Durum değişti.</p>
          <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={onGoster}>Yenile</button>
        </div>
      )}
      {hata && <p className="akis-serit s-eskimis" role="alert">Güncel durum alınamadı: {hata}. Son bilinen durum gösteriliyor.</p>}
    </>
  );
}

/** Akış tek sayfa (filmin tek ekranı): üst bantlar (üst çubuk, 13 adımlık şerit, başlık), çalışma alanı (üç kolon + tek alt eylem). */
export function AkisSayfaGorunumu(props: AkisSayfaProps) {
  const { slug, adres = VARSAYILAN_ADRES, onAdres, notify = YOK, onPilotChanged = YOK, onSaved = YOK, refreshTick = 0, onKirli = YOK, onEylemBitti = YOK, isCalisiyor = false, projectState, telemetry = null, onJobStarted } = props;
  const { veri: gelen, yukleniyor, hata, yenile, uygula } = useAkisSayfa(slug, { aralikMs: isCalisiyor ? CANLI_ARALIK_MS : null });
  // Gömülü formda kaydedilmemiş değişiklik: arka plandan gelen farklı durum bekletilir (şerit çıkar).
  const [kirli, setKirli] = useState(false);
  const { veri, durumDegisti, goster } = useGosterilenVeri(slug, gelen, kirli);
  const s13 = useSayfa13({ slug, veri, projectState, adres, onAdres, refreshTick });
  const { birlesik, a13, durumlar, secim } = s13;
  // Plan çekmecesi kapanınca açan öğe yoksa odak kaydırma alanına döner.
  const kaydirmaRef = useRef<HTMLDivElement | null>(null);
  const { duzen, onbellek, bagla } = useKolonBaglami(secim?.anahtar ?? null, kaydirmaRef);
  useCanliYenileme(isCalisiyor, refreshTick, yenile);
  const { eylem, sec, pilotGit, tekrarDeniyor, tekrarDene, aracaGit } = useSayfaEylemleri({ slug, veri, s13, yenile, uygula, goster, notify, onSaved, onEylemBitti });

  if (!veri || veri.adimlar.length === 0 || !secim) {
    return <VeriDurumu bos={veri !== null} tekrarDeniyor={tekrarDeniyor} hata={hata} yukleniyor={yukleniyor} onTekrarDene={() => { void tekrarDene(); }} />;
  }

  const uretimSecili = Boolean(secim.birlesik?.uretim);
  const hedefler = hedefler13({ a13, birlesik, durumlar, veri, adimId: secim.adim.id, anahtar: secim.anahtar, uretimSecili });
  const { kolon, cekimdeSec } = bagla({ a13, adimId: secim.adim.id, hedefler, sec, asama: secim.birlesik?.uretim?.durum });
  const kirliBildir = (k: boolean) => { setKirli(k); onKirli(k); };
  const eylemId = s13.eylemId ?? secim.anahtar;

  return (
    <KolonOnbellegiBaglami.Provider value={onbellek}>
      <BaslikYuvasiSaglayici>
      <div className="akis-sayfa">
        <UstBantlar {...props} onKilitAc={(n) => eylem.kilitAc(eylemId, n)} onYenile={() => { void yenile(); }} s13={s13} secim={secim} hedefler={hedefler} simdiMi={(secim.alt === SEKANS_ALTI ? 'senaryo' : secim.birlesik?.id) === veri.simdi} sec={sec} pilotGit={pilotGit} />
        <div className="akis-kaydirma" ref={kaydirmaRef} tabIndex={-1}>
          <DurumBantlari goster={!uretimSecili && durumDegisti && gelen !== null} onGoster={() => { if (gelen) goster(gelen); }} hata={hata} />
          {s13.secimBekliyor ? <main className="akis-calisma"><p role="status">Yükleniyor…</p></main> : (
            <CalismaAlani slug={slug} secim={secim} birlesik={birlesik} durum={durumlar[secim.adim.id] ?? null} hedefler={hedefler}
              ud={s13.ud} udHata={s13.udHata} onUdYenile={() => { void s13.udYenile(); }} onSec={sec}
              onKilitKapat={() => eylem.kilitKapat(eylemId)}
              notify={notify} refreshTick={refreshTick} onKirli={kirliBildir} onPilotChanged={() => { onPilotChanged(); void yenile(); }} onSaved={eylem.kaydedildi} onOnaylandi={eylem.onaylandi}
              onYenile={() => { void yenile(); }} onAracaGit={aracaGit} projectState={projectState ?? null} telemetry={telemetry} onJobStarted={onJobStarted} kolon={kolon}
              onDurumOku={props.onDurumOku ? () => { void props.onDurumOku?.(); } : undefined} />)}
        </div>
        {eylem.yonlendirme && <YonlendirmeSeridi {...eylem.yonlendirme} onGeriDon={sec} />}
        <SayfaCekmecesi slug={slug} duzen={duzen} refreshTick={refreshTick} sec={sec} cekimdeSec={cekimdeSec} notify={notify} onJobStarted={onJobStarted} />
      </div>
      </BaslikYuvasiSaglayici>
    </KolonOnbellegiBaglami.Provider>
  );
}
