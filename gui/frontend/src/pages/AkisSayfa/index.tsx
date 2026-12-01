import { useEffect, useRef, useState } from 'react';
import { akisKilitKapat, akisKilitYaz, useAkisSayfa, type AkisSayfa } from '../../lib/akisSayfa';
import { AdimMenusu } from './AdimMenusu';
import { AksiyonCubugu } from './AksiyonCubugu';
import { BaslikSatiri } from './BaslikSatiri';
import { CalismaAlani } from './CalismaAlani';
import { sonrakiSecim } from './otomatikIlerle';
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
  /** Onay başarıyla kaydedilince de çağrılır (yönlendirmeden bağımsız bildirim). */
  onEylemBitti?: () => void;
}

const BOS: Record<string, string> = {};
const YOK = () => undefined;
const SONLANMA_MS = 1000;

interface Yonlendirme { metin: string; oncekiId: string | null; oncekiAd: string | null }
interface Bekleyen { onceki: AkisSayfa; seciliId: string }

const sonAdimId = (v: AkisSayfa) => v.adimlar[v.adimlar.length - 1]?.id ?? null;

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
  const [yonlendirme, setYonlendirme] = useState<Yonlendirme | null>(null);
  const bekleyen = useRef<Bekleyen | null>(null);
  const veriRef = useRef<AkisSayfa | null>(null);
  const seciliRef = useRef<string | null>(null);
  veriRef.current = veri;
  seciliRef.current = secili ?? veri?.simdi ?? (veri ? sonAdimId(veri) : null);

  // Seçimi ilk veride sabitle: arka plan yenilemesi "şimdi"yi değiştirse de seçim yerinde kalır.
  useEffect(() => {
    if (gelen && secili === null) setSecili(gelen.simdi ?? sonAdimId(gelen));
  }, [gelen, secili]);

  // Eylemden sonra gelen ilk taze veri: seçim kararı tam bir kez uygulanır.
  useEffect(() => {
    const b = bekleyen.current;
    if (!b || !veri || veri === b.onceki) return;
    bekleyen.current = null;
    const karar = sonrakiSecim(b.onceki, veri, b.seciliId, true);
    if (!karar.ileti) return;
    const onceki = b.onceki.adimlar.find((a) => a.id === b.seciliId);
    setSecili(karar.secilecek ?? b.seciliId);
    setYonlendirme({ metin: karar.ileti, oncekiId: karar.secilecek ? b.seciliId : null, oncekiAd: karar.secilecek ? (onceki?.ad ?? null) : null });
  }, [veri]);

  const sec = (id: string) => { setYonlendirme(null); setSecili(id); };

  const eylemBitti = async () => {
    const mevcut = veriRef.current;
    if (mevcut && seciliRef.current) bekleyen.current = { onceki: mevcut, seciliId: seciliRef.current };
    await yenile();
    // Yenileme veri getirmediyse sonraki arka plan yenilemesi seçimi oynatmasın. Kısma (5 sn) sayesinde
    // bu pencerede başka bir istek başlamaz; React'in yeni veriyi işlemesi için kısa bir süre tanınır.
    const b = bekleyen.current;
    setTimeout(() => { if (bekleyen.current === b) bekleyen.current = null; }, SONLANMA_MS);
  };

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

  const sira = Math.max(0, veri.adimlar.findIndex((a) => a.id === seciliRef.current));
  const adim = veri.adimlar[sira];
  const simdi = veri.adimlar.find((a) => a.id === veri.simdi) ?? null;

  const kilitAc = async (neden: string) => {
    const yeni = await akisKilitYaz(slug, adim.id, true, neden);
    const bitti = eylemBitti();
    setTaze(yeni);
    await bitti;
  };

  const kilitKapat = async () => {
    const yeni = await akisKilitKapat(slug, adim.id);
    const bitti = eylemBitti();
    setTaze(yeni);
    await bitti;
  };

  const kaydedildi = () => {
    onSaved();
    void eylemBitti();
  };

  const onaylandi = () => {
    void eylemBitti();
    onEylemBitti();
  };

  return (
    <div className="akis-sayfa">
      <UstCubuk slug={slug} simdiAd={simdi?.ad ?? null} />
      <AdimMenusu adimlar={veri.adimlar} seciliId={adim.id} onSec={sec} />
      <BaslikSatiri adim={adim} sira={sira + 1} toplam={veri.toplam} simdiMi={adim.id === veri.simdi} />
      <div className="akis-kaydirma">
        {hata && (
          <p className="akis-serit s-eskimis" role="alert">Güncel durum alınamadı: {hata}. Son bilinen durum gösteriliyor.</p>
        )}
        <CalismaAlani slug={slug} adim={adim} simdi={simdi} sekmeAdlari={sekmeAdlari} onKilitAc={kilitAc} onKilitKapat={kilitKapat}
          notify={notify} refreshTick={refreshTick} onKirli={onKirli} onPilotChanged={onPilotChanged} onSaved={kaydedildi} onOnaylandi={onaylandi} />
      </div>
      {yonlendirme && (
        <div className="akis-serit s-yapildi akis-yonlendirme" role="status" data-testid="akis-yonlendirme">
          <p>{yonlendirme.metin}</p>
          {yonlendirme.oncekiId && (
            <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => sec(yonlendirme.oncekiId ?? '')}>
              Geri dön: {yonlendirme.oncekiAd}
            </button>
          )}
        </div>
      )}
      <AksiyonCubugu onceki={veri.adimlar[sira - 1] ?? null} sonraki={veri.adimlar[sira + 1] ?? null}
        simdi={simdi} simdiSecili={adim.id === veri.simdi} onSec={sec} />
    </div>
  );
}
