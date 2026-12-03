import { useEffect, useState, type JSX } from 'react';
import { type KararKipi, type OlayAdi, type PilotDurum } from './api';
import { durumSatiri, ekranOzeti } from './ekranlar';
import { GecmisEkran } from './GecmisEkran';
import { HataEkrani } from './HataEkrani';
import { kararBileseni } from './kararlar';
import { MasterKarari } from './kararlar/MasterKarari';
import { OnayKarari } from './kararlar/OnayKarari';
import { SecimKarari, type SecimKararTuru } from './kararlar/SecimKarari';
import { SinopsisKarari } from './kararlar/SinopsisKarari';
import { KurulumEkrani } from './KurulumEkrani';
import { PanoEkrani } from './PanoEkrani';
import { ProjeCalismaAlani } from './ProjeCalismaAlani';
import { ProjelerEkrani } from './ProjelerEkrani';
import { SakinDurum } from './SakinDurum';
import { usePilot } from './usePilot';
import { HubUstSerit } from './hub/HubUstSerit';
import { useIsSayaci } from './hub/useIsSayaci';
import { UstGezinme, type StudyoSayfa } from './hub/UstGezinme';
import { ProjeOzetiEkrani, type OzetSekme } from './ozet/ProjeOzetiEkrani';

export type { StudyoSayfa };

function baslangicSayfasiOku(): StudyoSayfa {
  if (typeof window === 'undefined') return 'projeler';
  const ham = new URLSearchParams(window.location.search).get('sayfa');
  if (ham === 'pano' || ham === 'projeler' || ham === 'kurulum') {
    return ham;
  }
  return 'projeler';
}

function gecisli(fn: () => void): void {
  const doc = document as Document & {
    startViewTransition?: (cb: () => void) => unknown;
  };
  const azaltilmis =
    typeof window !== 'undefined' &&
    typeof window.matchMedia === 'function' &&
    window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (typeof doc.startViewTransition === 'function' && !azaltilmis) {
    doc.startViewTransition(fn);
  } else {
    fn();
  }
}

function KararOdasiIcerik({
  slug,
  aktifSayfa,
  onSayfaSec,
}: {
  slug: string;
  aktifSayfa: StudyoSayfa;
  onSayfaSec: (sayfa: StudyoSayfa) => void;
}): JSX.Element {
  const { veri, hata, gonder, gonderiliyor, yenile } = usePilot(slug);
  const [gozdeki, setGozdeki] = useState<number | null>(null);
  const [calismaEkrani, setCalismaEkrani] = useState<number | null>(null);
  const [gecmisDuzenleniyor, setGecmisDuzenleniyor] = useState(false);
  const [calismaKirli, setCalismaKirli] = useState(false);
  const [ozetSekme, setOzetSekme] = useState<OzetSekme | null>('ozet');
  const isSayisi = useIsSayaci();

  const ayrilabilir = () => !calismaKirli || window.confirm('Kaydedilmemiş çalışma olabilir. Bu aşamadan ayrılmak istiyor musunuz?');

  useEffect(() => {
    setGozdeki(null);
    setCalismaEkrani(null);
    setGecmisDuzenleniyor(false);
    setCalismaKirli(false);
    setOzetSekme('ozet');
  }, [slug]);

  const pilot = veri?.pilot;
  const omurga = veri?.omurga;
  const aktifAdimId = pilot?.durum === 'bosta'
    ? omurga?.siradaki ?? null
    : pilot?.adim ?? omurga?.siradaki ?? null;
  const ekranlar = veri
    ? ekranOzeti(omurga!.adimlar, veri.ekranlar, aktifAdimId)
    : [];
  const simdikiEkran = ekranlar.find((e) => e.durum === 'simdi')?.no ?? null;
  const aktifAdim =
    omurga?.adimlar.find((a) => a.id === aktifAdimId) ?? undefined;

  const ekranSec = (no: number) => {
    if (ozetSekme !== null) {
      const ayniEkran = no === (gozdeki ?? calismaEkrani ?? simdikiEkran) && gozdeki === null;
      setOzetSekme(null);
      if (ayniEkran) return;
    }
    const elleCalisma =
      pilot?.durum === 'bosta' ||
      (pilot?.durum === 'duraklatildi' && gozdeki === null);
    if (no === (gozdeki ?? calismaEkrani ?? simdikiEkran) && gozdeki === null) return;
    if (!ayrilabilir()) return;
    if (elleCalisma) {
      gecisli(() => {
        setCalismaKirli(false);
        setCalismaEkrani(no);
      });
      return;
    }
    if (no === simdikiEkran) {
      if (gozdeki !== null) pilotaDon();
      return;
    }
    void gonder('duraklat').then((gecti) => {
      if (gecti) gecisli(() => {
        setGecmisDuzenleniyor(false);
        setCalismaKirli(false);
        setGozdeki(no);
      });
    });
  };

  const pilotOlay = (ad: OlayAdi): Promise<boolean> => {
    if (ad === 'basla' || ad === 'devam' || ad === 'durdur') {
      if (!ayrilabilir()) return Promise.resolve(false);
      return gonder(ad).then((gecti) => {
        if (gecti) gecisli(() => {
          setGozdeki(null);
          setCalismaEkrani(null);
          setGecmisDuzenleniyor(false);
          setCalismaKirli(false);
        });
        return gecti;
      });
    }
    return gonder(ad);
  };

  const ozetGonder = (ad: OlayAdi, veriYuku?: Record<string, unknown>): Promise<boolean> =>
    veriYuku ? gonder(ad, veriYuku) : pilotOlay(ad);

  const ozetAc = (sekme: OzetSekme = 'ozet') => {
    if (!ayrilabilir()) return;
    setCalismaKirli(false);
    setOzetSekme(sekme);
  };

  const baslangicNo = ekranlar.find((e) => e.ad === 'Başlangıç')?.no ?? 1;

  const pilotaDon = () => void pilotOlay('devam');

  const degistir = (ilkAdim: string) => {
    void gonder('geri_sar', { adim: ilkAdim }).then((gecti) => {
      if (gecti) gecisli(() => {
        setGozdeki(null);
        setGecmisDuzenleniyor(false);
        setCalismaKirli(false);
      });
    });
  };

  const sahneCiz = (): JSX.Element => {
    if (!veri || !pilot || !omurga) {
      if (hata) {
        return (
          <section>
            <h2>{hata}</h2>
            <p className="sub">
              Sunucu yanıt vermedi. Bağlantıyı kontrol edip yeniden deneyin.
            </p>
            <div className="row">
              <button className="btn main" type="button" onClick={yenile}>
                Yeniden dene
              </button>
            </div>
          </section>
        );
      }
      return <SakinDurum baslik="Proje durumu okunuyor" alt={slug} />;
    }

    if (ozetSekme !== null) {
      return (
        <ProjeOzetiEkrani
          slug={slug}
          veri={veri}
          gonderiliyor={gonderiliyor}
          onGonder={ozetGonder}
          onEkranAc={ekranSec}
          onBaslangicAc={() => ekranSec(baslangicNo)}
          onKarariAc={() => setOzetSekme(null)}
          sekme={ozetSekme}
          onSekme={setOzetSekme}
        />
      );
    }

    if (gozdeki !== null) {
      const ekranAdi = veri.ekranlar[String(gozdeki)] ?? `Ekran ${gozdeki}`;
      return (
        <GecmisEkran
          key={gozdeki}
          no={gozdeki}
          ad={ekranAdi}
          adimlar={omurga.adimlar}
          gecmis={pilot.gecmis}
          uyarilar={pilot.uyarilar}
          gonderiliyor={gonderiliyor}
          onDon={pilotaDon}
          onDegistir={degistir}
          kirli={calismaKirli}
          kilitli={Boolean(pilot.is)}
          gecmisiDuzenle={gozdeki <= 2 && !gecmisDuzenleniyor ? () => setGecmisDuzenleniyor(true) : undefined}
          icerik={gozdeki <= 2 ? (
            <ProjeCalismaAlani slug={slug} ekranNo={gozdeki} ekranAdi={ekranAdi}
              adimlar={omurga.adimlar} gecmis={pilot.gecmis} uyarilar={pilot.uyarilar}
              pilotDurum={pilot.durum} onYenile={yenile} onKirli={setCalismaKirli}
              saltOkunur={!gecmisDuzenleniyor || Boolean(pilot.is)} />
          ) : undefined}
        />
      );
    }

    if (pilot.durum === 'bosta' || pilot.durum === 'duraklatildi') {
      const gosterilenNo = calismaEkrani ?? simdikiEkran ?? 1;
      const gosterilenAd =
        veri.ekranlar[String(gosterilenNo)] ?? `Ekran ${gosterilenNo}`;
      return (
        <ProjeCalismaAlani
          key={`${slug}-${gosterilenNo}`}
          slug={slug}
          ekranNo={gosterilenNo}
          ekranAdi={gosterilenAd}
          adimlar={omurga.adimlar}
          gecmis={pilot.gecmis}
          uyarilar={pilot.uyarilar}
          pilotDurum={pilot.durum}
          onYenile={() => {
            setCalismaEkrani(gosterilenNo);
            yenile();
          }}
          aktifAdimId={gosterilenNo === simdikiEkran ? aktifAdimId : null}
          onEkranSec={ekranSec}
          onKirli={setCalismaKirli}
        />
      );
    }

    if (pilot.durum === 'calisiyor') {
      return (
        <SakinDurum
          baslik={aktifAdim?.ad ?? 'Pilot çalışıyor'}
          alt={aktifAdim?.neden ?? 'Adım yürütülüyor...'}
        />
      );
    }

    if (pilot.durum === 'karar_bekliyor') {
      const karar = pilot.karar ?? pilot.adim ?? '';
      const tur = kararBileseni(karar);
      const anahtar = `${pilot.karar ?? ''}:${pilot.adim ?? ''}`;
      const kv = veri.karar_verisi ?? {};

      if (tur === 'sinopsis') {
        return (
          <SinopsisKarari
            key={anahtar}
            veri={{ metin: typeof kv.metin === 'string' ? kv.metin : '' }}
            gonderiliyor={gonderiliyor}
            onKarar={(v) => void gonder('karar_ver', v)}
            onYenidenYaz={() => void gonder('geri_sar', { adim: 'sinopsis' })}
          />
        );
      }

      if (tur === 'master') {
        return (
          <MasterKarari
            key={anahtar}
            slug={slug}
            veri={{
              master: typeof kv.master === 'string' ? kv.master : undefined,
              olcum:
                kv.olcum && typeof kv.olcum === 'object'
                  ? (kv.olcum as Record<string, unknown>)
                  : undefined,
              codecler: Array.isArray(kv.codecler)
                ? (kv.codecler as string[])
                : [],
              boyutlar: Array.isArray(kv.boyutlar)
                ? (kv.boyutlar as string[])
                : [],
            }}
            gonderiliyor={gonderiliyor}
            onKarar={(v) => void gonder('karar_ver', v)}
            onKurguyaDon={() => void gonder('geri_sar', { adim: 'kurgu' })}
          />
        );
      }

      if (tur === 'secim') {
        return (
          <SecimKarari
            key={anahtar}
            slug={slug}
            karar={karar as SecimKararTuru}
            veri={kv}
            gonderiliyor={gonderiliyor}
            onKarar={(v) => void gonder('karar_ver', v)}
          />
        );
      }

      return (
        <OnayKarari
          key={anahtar}
          karar={karar}
          ad={aktifAdim?.ad ?? karar}
          veri={{ ozet: typeof kv.ozet === 'string' ? kv.ozet : undefined }}
          gonderiliyor={gonderiliyor}
          onKarar={(v) => void gonder('karar_ver', v)}
        />
      );
    }

    if (pilot.durum === 'hata') {
      return (
        <HataEkrani
          adim={
            aktifAdim ?? {
              id: pilot.adim ?? 'hata',
              ad: 'Hata',
              durum: 'kaldi',
              ekran: 1,
            }
          }
          neden={
            pilot.son_hata ??
            aktifAdim?.neden ??
            'Beklenmeyen bir hata oluştu.'
          }
          gonderiliyor={gonderiliyor}
          onYenidenDene={() => void gonder('devam')}
        />
      );
    }

    return (
      <section>
        <h2>Teslim hazır</h2>
        <p className="sub">Tüm adımlar tamamlandı.</p>
        {pilot.teslim && (
          <div className="card">
            <dl className="dna">
              <dt>Codec</dt>
              <dd>{pilot.teslim.codec}</dd>
              <dt>Çözünürlük</dt>
              <dd>{pilot.teslim.boyut}</dd>
            </dl>
          </div>
        )}
      </section>
    );
  };

  return (
    <>
      <HubUstSerit
        slug={slug}
        aktifSayfa={aktifSayfa}
        ozetAcik={ozetSekme !== null}
        ekranlar={ekranlar}
        gozdeki={gozdeki ?? calismaEkrani}
        serbestGezinme={
          (pilot?.durum === 'bosta' || pilot?.durum === 'duraklatildi') && gozdeki === null
        }
        pilotDurum={pilot?.durum ?? null}
        isSayisi={isSayisi}
        durumNotu={
          veri
            ? `${durumSatiri(omurga!.adimlar, veri.ekranlar, aktifAdimId, gozdeki)}${
                gozdeki === null && pilot?.durum === 'duraklatildi' ? ' · Pilot duraklatıldı' : ''
              }`
            : undefined
        }
        onSayfaSec={(hedef) => {
          if (ayrilabilir()) onSayfaSec(hedef);
        }}
        onOzetAc={() => ozetAc()}
        onEkranSec={ekranSec}
        onIsKuyrugu={() => ozetAc('is-kuyrugu')}
      />
      <main>
        <div className="wrap">
          <div id="stage" aria-live="polite">
            {hata && veri && (
              <div className="uyari-kutu bad-kutu">
                <div className="panel-baslik">
                  <span className="bad">{hata}</span>
                  <button className="btn small" type="button" onClick={yenile}>
                    Yeniden dene
                  </button>
                </div>
              </div>
            )}
            {sahneCiz()}
          </div>
        </div>
      </main>
      <footer>
        <div className="wrap">
          <span>AffeXFILM Karar Odası</span>
        </div>
      </footer>
    </>
  );
}

export function KararOdasi({
  slug,
  baslangicSayfa,
}: {
  slug: string | null;
  baslangicSayfa?: StudyoSayfa;
}): JSX.Element {
  const [seciliSlug, setSeciliSlug] = useState<string | null>(slug);
  const [sayfa, setSayfa] = useState<StudyoSayfa>(
    () => baslangicSayfa ?? baslangicSayfasiOku(),
  );

  useEffect(() => {
    setSeciliSlug(slug);
  }, [slug]);

  const projeSec = (yeniSlug: string) => {
    if (typeof window !== 'undefined' && window.history?.pushState) {
      const url = new URL(window.location.href);
      url.searchParams.set('film', yeniSlug);
      url.searchParams.delete('sayfa');
      window.history.pushState(null, '', url.toString());
    }
    setSeciliSlug(yeniSlug);
  };

  const sayfaSec = (yeniSayfa: StudyoSayfa) => {
    if (typeof window !== 'undefined' && window.history?.pushState) {
      const url = new URL(window.location.href);
      url.searchParams.delete('film');
      url.searchParams.set('sayfa', yeniSayfa);
      window.history.pushState(null, '', url.toString());
    }
    setSeciliSlug(null);
    setSayfa(yeniSayfa);
  };

  if (seciliSlug) {
    return (
      <KararOdasiIcerik
        slug={seciliSlug}
        aktifSayfa={sayfa}
        onSayfaSec={sayfaSec}
      />
    );
  }

  return (
    <>
      <header>
        <div className="wrap">
          <div className="top">
            <div className="l">
              <strong>AffeXFILM</strong>
              <UstGezinme
                aktifSayfa={sayfa}
                filmAcik={false}
                onSayfaSec={sayfaSec}
              />
            </div>
          </div>
        </div>
      </header>
      <main>
        <div className="wrap">
          <div id="stage" aria-live="polite">
            {sayfa === 'pano' && (
              <PanoEkrani
                onFilmAc={projeSec}
                onTumProjeler={() => sayfaSec('projeler')}
              />
            )}
            {sayfa === 'projeler' && <ProjelerEkrani onFilmAc={projeSec} />}
            {sayfa === 'kurulum' && <KurulumEkrani />}
          </div>
        </div>
      </main>
      <footer>
        <div className="wrap">
          <span>AffeXFILM Karar Odası</span>
        </div>
      </footer>
    </>
  );
}
