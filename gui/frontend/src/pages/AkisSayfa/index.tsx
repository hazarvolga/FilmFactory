import { useEffect, useState } from 'react';
import { akisKilitKapat, akisKilitYaz, useAkisSayfa, type AkisSayfa } from '../../lib/akisSayfa';
import { AdimMenusu } from './AdimMenusu';
import { AksiyonCubugu } from './AksiyonCubugu';
import { BaslikSatiri } from './BaslikSatiri';
import { CalismaAlani } from './CalismaAlani';
import './akisSayfa.css';

interface Props {
  slug: string;
  /** Eski sekme kimliği → görünen ad (bağlantı metni için). */
  sekmeAdlari?: Record<string, string>;
  notify?: (msg: string) => void;
  onPilotChanged?: () => void;
  onSaved?: () => void;
  /** Çalışma alanı sürümü; canlı yenileme bunu artırmaz. */
  refreshTick?: number;
  onKirli?: (kirli: boolean) => void;
  /** Onay başarıyla kaydedilince çağrılır (Görev 6 kullanır). */
  onEylemBitti?: () => void;
}

const BOS: Record<string, string> = {};
const YOK = () => undefined;

function UstCubuk({ slug, simdiAd }: { slug: string; simdiAd: string | null }) {
  return (
    <header className="akis-ust">
      <h1>Akış</h1>
      <span className="akis-ust-film">{slug}{simdiAd ? ` · şimdiki adım: ${simdiAd}` : ' · tüm adımlar tamam'}</span>
      <span className="akis-bosluk" />
      <a className="akis-dugme akis-dugme-kucuk" href={`#/film/${encodeURIComponent(slug)}/akis`}>Eski görünüm</a>
    </header>
  );
}

/** Akış tek sayfa (opt-in rota `akis2`): üst menü, başlık satırı, çalışma alanı, yapışkan alt çubuk. */
export function AkisSayfaGorunumu({ slug, sekmeAdlari = BOS, notify = YOK, onPilotChanged = YOK, onSaved = YOK, refreshTick = 0, onKirli = YOK, onEylemBitti = YOK }: Props) {
  const { veri: gelen, yukleniyor, hata, yenile } = useAkisSayfa(slug);
  // Kilit yazımının döndürdüğü güncel sayfa; kısmalı yenile() gelene kadar hemen gösterilir.
  const [taze, setTaze] = useState<AkisSayfa | null>(null);
  const [secili, setSecili] = useState<string | null>(null);
  useEffect(() => { setTaze(null); }, [gelen]);
  useEffect(() => { setSecili(null); }, [slug]);
  const veri = taze ?? gelen;

  if (!veri) {
    if (hata && !yukleniyor) {
      return (
        <div className="akis-sayfa akis-sayfa-ileti">
          <p className="akis-hata" role="alert">Akış yüklenemedi: {hata}</p>
          <button type="button" className="akis-dugme" onClick={() => { void yenile(); }}>Yeniden dene</button>
        </div>
      );
    }
    return <div className="akis-sayfa akis-sayfa-ileti"><p role="status">Akış yükleniyor…</p></div>;
  }
  if (veri.adimlar.length === 0) {
    return <div className="akis-sayfa akis-sayfa-ileti"><p>Bu film için akış adımı bulunamadı.</p></div>;
  }

  const sira = Math.max(0, veri.adimlar.findIndex((a) => a.id === (secili ?? veri.simdi)));
  const adim = veri.adimlar[sira];
  const simdi = veri.adimlar.find((a) => a.id === veri.simdi) ?? null;

  const kilitAc = async (neden: string) => {
    setTaze(await akisKilitYaz(slug, adim.id, true, neden));
    void yenile();
  };

  const kilitKapat = async () => {
    setTaze(await akisKilitKapat(slug, adim.id));
    void yenile();
  };

  const onaylandi = () => {
    setTaze(null);
    void yenile();
    onEylemBitti();
  };

  return (
    <div className="akis-sayfa">
      <UstCubuk slug={slug} simdiAd={simdi?.ad ?? null} />
      <AdimMenusu adimlar={veri.adimlar} seciliId={adim.id} onSec={setSecili} />
      <BaslikSatiri adim={adim} sira={sira + 1} toplam={veri.toplam} simdiMi={adim.id === veri.simdi} />
      <div className="akis-kaydirma">
        {hata && (
          <p className="akis-serit s-eskimis" role="alert">Güncel durum alınamadı: {hata}. Son bilinen durum gösteriliyor.</p>
        )}
        <CalismaAlani slug={slug} adim={adim} simdi={simdi} sekmeAdlari={sekmeAdlari} onKilitAc={kilitAc} onKilitKapat={kilitKapat}
          notify={notify} refreshTick={refreshTick} onKirli={onKirli} onPilotChanged={onPilotChanged} onSaved={onSaved} onOnaylandi={onaylandi} />
      </div>
      <AksiyonCubugu onceki={veri.adimlar[sira - 1] ?? null} sonraki={veri.adimlar[sira + 1] ?? null}
        simdi={simdi} simdiSecili={adim.id === veri.simdi} onSec={setSecili} />
    </div>
  );
}
