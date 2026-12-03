import { useEffect, useState, type JSX } from 'react';
import { projeleriOku, type ProjeOzeti } from './api';
import { durumSatiri, ekranOzeti } from './ekranlar';
import { EkranSeridi } from './EkranSeridi';
import { GecmisEkran } from './GecmisEkran';
import { HataEkrani } from './HataEkrani';
import { kararBileseni } from './kararlar';
import { MasterKarari } from './kararlar/MasterKarari';
import { OnayKarari } from './kararlar/OnayKarari';
import { SecimKarari, type SecimKararTuru } from './kararlar/SecimKarari';
import { SinopsisKarari } from './kararlar/SinopsisKarari';
import { SakinDurum } from './SakinDurum';
import { usePilot } from './usePilot';
import { UyariCekmecesi } from './UyariCekmecesi';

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

function KararOdasiIcerik({ slug }: { slug: string }): JSX.Element {
  const { veri, hata, gonder, gonderiliyor, yenile } = usePilot(slug);
  const [gozdeki, setGozdeki] = useState<number | null>(null);

  const pilot = veri?.pilot;
  const omurga = veri?.omurga;
  const aktifAdimId = pilot?.adim ?? omurga?.siradaki ?? null;
  const ekranlar = veri
    ? ekranOzeti(omurga!.adimlar, veri.ekranlar, aktifAdimId)
    : [];
  const simdikiEkran = ekranlar.find((e) => e.durum === 'simdi')?.no ?? null;
  const aktifAdim =
    omurga?.adimlar.find((a) => a.id === aktifAdimId) ?? undefined;

  const ekranSec = (no: number) => {
    if (no === simdikiEkran) {
      gecisli(() => setGozdeki(null));
      if (gozdeki !== null) {
        void gonder('devam');
      }
      return;
    }
    void gonder('duraklat').then(() => {
      gecisli(() => setGozdeki(no));
    });
  };

  const pilotaDon = () => {
    gecisli(() => setGozdeki(null));
    void gonder('devam');
  };

  const degistir = (ilkAdim: string) => {
    gecisli(() => setGozdeki(null));
    void gonder('geri_sar', { adim: ilkAdim });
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
      return <SakinDurum baslik="Pilot durumu okunuyor" alt={slug} />;
    }

    if (gozdeki !== null) {
      const ekranAdi = veri.ekranlar[String(gozdeki)] ?? `Ekran ${gozdeki}`;
      return (
        <GecmisEkran
          no={gozdeki}
          ad={ekranAdi}
          adimlar={omurga.adimlar}
          gecmis={pilot.gecmis}
          uyarilar={pilot.uyarilar}
          gonderiliyor={gonderiliyor}
          onDon={pilotaDon}
          onDegistir={degistir}
        />
      );
    }

    if (pilot.durum === 'bosta') {
      return (
        <section>
          <h2>{slug}</h2>
          <p className="sub">
            Pilot hazır. Başlattığınızda sinopsis ve master durakları dışında
            kendiliğinden ilerler.
          </p>
          <div className="row">
            <button
              className="btn main"
              type="button"
              disabled={gonderiliyor}
              onClick={() => void gonder('basla')}
            >
              Otomatik pilotu başlat
            </button>
          </div>
        </section>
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

    if (pilot.durum === 'duraklatildi') {
      return (
        <section>
          <h2>Pilot duraklatıldı</h2>
          <p className="sub">
            {aktifAdim
              ? `Sıradaki adım: ${aktifAdim.ad}.`
              : 'Kaldığı yerden devam etmeye hazır.'}
          </p>
          <div className="row">
            <button
              className="btn main"
              type="button"
              disabled={gonderiliyor}
              onClick={() => void gonder('devam')}
            >
              Devam et
            </button>
          </div>
        </section>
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
              <strong>{slug}</strong>
              {omurga && (
                <span className="chip">
                  {omurga.kip === 'otomatik' ? 'Otomatik kip' : 'Yönetmen kipi'}
                </span>
              )}
            </div>
            {pilot && (
              <div className="row">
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
                gozdeki={gozdeki}
                onSec={ekranSec}
              />
              <div className="bar-note">
                {durumSatiri(
                  omurga!.adimlar,
                  veri.ekranlar,
                  aktifAdimId,
                  gozdeki,
                )}
              </div>
            </>
          )}
        </div>
      </header>
      <main>
        <div className="wrap">
          <div id="stage" aria-live="polite">
            {hata && veri && (
              <div className="card" style={{ marginBottom: 18 }}>
                <div className="row" style={{ justifyContent: 'space-between' }}>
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

function ProjeSecici({ onSec }: { onSec: (slug: string) => void }): JSX.Element {
  const [projeler, setProjeler] = useState<ProjeOzeti[]>([]);

  useEffect(() => {
    let aktif = true;
    projeleriOku()
      .then((liste) => {
        if (aktif) {
          setProjeler(liste);
        }
      })
      .catch(() => {
        // Testlerde veya sunucu kapaliyken sessizce bos liste kalir.
      });
    return () => {
      aktif = false;
    };
  }, []);

  return (
    <>
      <header>
        <div className="wrap">
          <div className="top">
            <div className="l">
              <strong>Karar Odası</strong>
            </div>
          </div>
        </div>
      </header>
      <main>
        <div className="wrap">
          <div id="stage" aria-live="polite">
            <h2>Proje seçilmedi</h2>
            <p className="sub">
              Karar odasını açmak için aşağıdan bir film seçin veya adres
              çubuğunda film belirtin.
            </p>
            {projeler.length > 0 && (
              <div className="adimlar" style={{ marginBottom: 20 }}>
                {projeler.map((p) => (
                  <div className="adim" key={p.slug}>
                    <div>
                      <strong>{p.title || p.slug}</strong>
                      <div className="kucuk">{p.slug}</div>
                    </div>
                    <button
                      className="btn main small"
                      type="button"
                      onClick={() => onSec(p.slug)}
                    >
                      Aç
                    </button>
                  </div>
                ))}
              </div>
            )}
            <div className="row">
              <a className="btn" href="/">
                Proje listesine dön
              </a>
            </div>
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

export function KararOdasi({ slug }: { slug: string | null }): JSX.Element {
  const [seciliSlug, setSeciliSlug] = useState<string | null>(slug);

  useEffect(() => {
    setSeciliSlug(slug);
  }, [slug]);

  const projeSec = (yeniSlug: string) => {
    if (typeof window !== 'undefined' && window.history?.pushState) {
      const url = new URL(window.location.href);
      url.searchParams.set('film', yeniSlug);
      window.history.pushState(null, '', url.toString());
    }
    setSeciliSlug(yeniSlug);
  };

  if (!seciliSlug) {
    return <ProjeSecici onSec={projeSec} />;
  }

  return <KararOdasiIcerik slug={seciliSlug} />;
}
