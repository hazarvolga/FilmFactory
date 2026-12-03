import { useEffect, useState, type JSX } from 'react';
import { type KararKipi, type OlayAdi, type PilotDurum } from './api';
import { durumSatiri, ekranOzeti } from './ekranlar';
import { EkranSeridi } from './EkranSeridi';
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
import { TelemetriBandi } from './TelemetriBandi';
import { UyariCekmecesi } from './UyariCekmecesi';

export type StudyoSayfa = 'pano' | 'projeler' | 'kurulum';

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

function UstGezinme({
  aktifSayfa,
  filmAcik,
  onSayfaSec,
}: {
  aktifSayfa: StudyoSayfa;
  filmAcik: boolean;
  onSayfaSec: (sayfa: StudyoSayfa) => void;
}): JSX.Element {
  const sekmeler: { id: StudyoSayfa; etiket: string }[] = [
    { id: 'pano', etiket: 'Pano' },
    { id: 'projeler', etiket: 'Projeler' },
    { id: 'kurulum', etiket: 'Kurulum' },
  ];
  return (
    <nav className="ust-gezinme" aria-label="Ana gezinme">
      {sekmeler.map((s) => {
        const aktif = !filmAcik && aktifSayfa === s.id;
        return (
          <button
            key={s.id}
            type="button"
            className={`nav-sekme${aktif ? ' aktif' : ''}`}
            aria-current={aktif ? 'page' : undefined}
            onClick={() => onSayfaSec(s.id)}
          >
            {s.etiket}
          </button>
        );
      })}
    </nav>
  );
}

function KipAnahtari({
  kip,
  gonderiliyor,
  onDegistir,
}: {
  kip: KararKipi;
  gonderiliyor: boolean;
  onDegistir: (yeniKip: KararKipi) => void;
}): JSX.Element {
  return (
    <div className="kip-secici" role="group" aria-label="Karar kipi">
      <button
        type="button"
        className={`btn small${kip === 'otomatik' ? ' main' : ''}`}
        aria-pressed={kip === 'otomatik'}
        disabled={gonderiliyor || kip === 'otomatik'}
        onClick={() => onDegistir('otomatik')}
      >
        Otomatik
      </button>
      <button
        type="button"
        className={`btn small${kip === 'yonetmen' ? ' main' : ''}`}
        aria-pressed={kip === 'yonetmen'}
        disabled={gonderiliyor || kip === 'yonetmen'}
        onClick={() => onDegistir('yonetmen')}
      >
        Yönetmen
      </button>
    </div>
  );
}

function PilotKontrolu({
  kip,
  durum,
  gonderiliyor,
  onKipDegistir,
  onOlay,
}: {
  kip: KararKipi;
  durum: PilotDurum;
  gonderiliyor: boolean;
  onKipDegistir: (yeniKip: KararKipi) => void;
  onOlay: (ad: OlayAdi) => void;
}): JSX.Element {
  return (
    <div className="pilot-kontrol" role="group" aria-label="Pilot kontrolü">
      <KipAnahtari
        kip={kip}
        gonderiliyor={gonderiliyor}
        onDegistir={onKipDegistir}
      />
      {durum === 'bosta' && (
        <button
          className="btn main small"
          type="button"
          disabled={gonderiliyor}
          onClick={() => onOlay('basla')}
        >
          Pilotu başlat
        </button>
      )}
      {durum === 'calisiyor' && (
        <>
          <button
            className="btn small"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('duraklat')}
          >
            Duraklat
          </button>
          <button
            className="btn small ghost"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('durdur')}
          >
            Durdur
          </button>
        </>
      )}
      {durum === 'duraklatildi' && (
        <>
          <button
            className="btn main small"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('devam')}
          >
            Devam et
          </button>
          <button
            className="btn small ghost"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('durdur')}
          >
            Durdur
          </button>
        </>
      )}
      {durum === 'karar_bekliyor' && (
        <button
          className="btn small ghost"
          type="button"
          disabled={gonderiliyor}
          onClick={() => onOlay('durdur')}
        >
          Pilotu durdur
        </button>
      )}
    </div>
  );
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

  const ayrilabilir = () => !calismaKirli || window.confirm('Kaydedilmemiş çalışma olabilir. Bu aşamadan ayrılmak istiyor musunuz?');

  useEffect(() => {
    setGozdeki(null);
    setCalismaEkrani(null);
    setGecmisDuzenleniyor(false);
    setCalismaKirli(false);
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

  const pilotOlay = (ad: OlayAdi) => {
    if (ad === 'basla' || ad === 'devam' || ad === 'durdur') {
      if (!ayrilabilir()) return;
      void gonder(ad).then((gecti) => {
        if (gecti) gecisli(() => {
          setGozdeki(null);
          setCalismaEkrani(null);
          setGecmisDuzenleniyor(false);
          setCalismaKirli(false);
        });
      });
      return;
    }
    void gonder(ad);
  };

  const pilotaDon = () => pilotOlay('devam');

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
      <header>
        <div className="wrap">
          <div className="top">
            <div className="l">
              <UstGezinme
                aktifSayfa={aktifSayfa}
                filmAcik
                onSayfaSec={(hedef) => { if (ayrilabilir()) onSayfaSec(hedef); }}
              />
              <span className="ayrac" aria-hidden="true">/</span>
              <strong>{slug}</strong>
            </div>
            <TelemetriBandi />
            {pilot && omurga && (
              <div className="row">
                <PilotKontrolu
                  kip={omurga.kip}
                  durum={pilot.durum}
                  gonderiliyor={gonderiliyor}
                  onKipDegistir={(yeniKip) =>
                    void gonder('kip_sec', { kip: yeniKip })
                  }
                  onOlay={pilotOlay}
                />
                <UyariCekmecesi
                  uyarilar={pilot.uyarilar}
                  gecmis={pilot.gecmis}
                />
              </div>
            )}
          </div>
          {veri && (
            <>
              <EkranSeridi
                ekranlar={ekranlar}
                gozdeki={gozdeki ?? calismaEkrani}
                serbestGezinme={
                  (pilot?.durum === 'bosta' || pilot?.durum === 'duraklatildi') &&
                  gozdeki === null
                }
                onSec={ekranSec}
              />
              <div className="bar-note">
                {durumSatiri(
                  omurga!.adimlar,
                  veri.ekranlar,
                  aktifAdimId,
                  gozdeki,
                )}
                {gozdeki === null && pilot?.durum === 'duraklatildi' && ' · Pilot duraklatıldı'}
              </div>
            </>
          )}
        </div>
      </header>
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
