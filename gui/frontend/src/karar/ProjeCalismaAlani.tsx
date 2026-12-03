import { useCallback, useEffect, useState, type FormEvent, type JSX } from 'react';
import {
  anlatimKaydet,
  briefKaydet,
  briefOku,
  type BriefVerisi,
  type KayitSatiri,
  type OmurgaAdim,
  type PilotDurum,
} from './api';

interface Props {
  slug: string;
  ekranNo: number;
  ekranAdi: string;
  adimlar: OmurgaAdim[];
  gecmis: KayitSatiri[];
  uyarilar: KayitSatiri[];
  pilotDurum: PilotDurum;
  onYenile: () => void;
}

const ADIM_DURUM_ETIKET: Record<string, { etiket: string; sinif: string }> = {
  gecti: { etiket: 'Tamam', sinif: 'ok' },
  onayli: { etiket: 'Onaylı', sinif: 'ok' },
  uygulanmaz: { etiket: 'Uygulanmaz', sinif: '' },
  calisiyor: { etiket: 'Çalışıyor', sinif: 'vurgu' },
  kaldi: { etiket: 'Kaldı', sinif: 'bad' },
  hata: { etiket: 'Hata', sinif: 'bad' },
  bekliyor: { etiket: 'Bekliyor', sinif: '' },
};

function bolgeleriCoz(ham: string): string[] {
  const parcalar = ham
    .split(/[,;\s]+/)
    .map((s) => s.trim().toUpperCase())
    .filter(Boolean);
  const tekil = Array.from(new Set(parcalar));
  return tekil.length > 0 ? tekil : ['TR'];
}

function BriefCalismaFormu({
  slug,
  onYenile,
}: {
  slug: string;
  onYenile: () => void;
}): JSX.Element {
  const [briefVerisi, setBriefVerisi] = useState<BriefVerisi | null>(null);
  const [briefMd, setBriefMd] = useState('');
  const [anlatim, setAnlatim] = useState('');
  const [baslangicAnlatim, setBaslangicAnlatim] = useState('');
  const [bolgeMetin, setBolgeMetin] = useState('TR');
  const [h3Kabul, setH3Kabul] = useState(false);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const veri = await briefOku(slug);
      setBriefVerisi(veri);
      setBriefMd(veri.brief_md ?? '');
      const gelenAnlatim = veri.anlatim ?? '';
      setAnlatim(gelenAnlatim);
      setBaslangicAnlatim(gelenAnlatim);
      setBolgeMetin(
        Array.isArray(veri.territory) && veri.territory.length > 0
          ? veri.territory.join(', ')
          : 'TR',
      );
      setH3Kabul(Boolean(veri.h3_lisans_kabul));
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Brief okunamadı');
    } finally {
      setYukleniyor(false);
    }
  }, [slug]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const kaydet = async (e: FormEvent) => {
    e.preventDefault();
    if (kaydediliyor) return;
    setKaydediliyor(true);
    setHata(null);
    setBildirim(null);
    try {
      const territory = bolgeleriCoz(bolgeMetin);
      const yanit = await briefKaydet(slug, {
        brief_md: briefMd,
        territory,
        h3_lisans_kabul: h3Kabul,
      });
      if (anlatim.trim() && anlatim !== baslangicAnlatim) {
        await anlatimKaydet(slug, anlatim);
        setBaslangicAnlatim(anlatim);
      }
      if (yanit.brief) {
        setBriefVerisi(yanit.brief);
        setBolgeMetin(yanit.brief.territory.join(', '));
      } else {
        setBolgeMetin(territory.join(', '));
      }
      setBildirim('Brief kaydedildi.');
      onYenile();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Brief kaydedilemedi');
    } finally {
      setKaydediliyor(false);
    }
  };

  if (yukleniyor && !briefVerisi) {
    return (
      <div className="card">
        <p className="muted">Brief yükleniyor...</p>
      </div>
    );
  }

  return (
    <form className="card calisma-form" onSubmit={(e) => void kaydet(e)}>
      <div className="panel-baslik">
        <div>
          <strong>Brief ve Anlatım</strong>
          {briefVerisi && (
            <div className="kucuk mono muted">
              {briefVerisi.aspect || '16:9'} · {briefVerisi.fps || 24} fps ·{' '}
              {briefVerisi.content_line_count ?? 0} satır
            </div>
          )}
        </div>
        <button
          className="btn small"
          type="button"
          disabled={yukleniyor || kaydediliyor}
          onClick={() => void yukle()}
        >
          Yenile
        </button>
      </div>

      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu">{bildirim}</div>}
      {briefVerisi?.brief_gate_error && (
        <div className="uyari-kutu bad-kutu">{briefVerisi.brief_gate_error}</div>
      )}
      {briefVerisi?.h3_gate_error && (
        <div className="uyari-kutu bad-kutu">{briefVerisi.h3_gate_error}</div>
      )}

      <div>
        <label className="alan-etiket" htmlFor="calisma-anlatim">
          Anlatım (hikâye metni)
        </label>
        <textarea
          id="calisma-anlatim"
          className="calisma-metin"
          rows={4}
          placeholder="Filmin hikâyesini, tonunu veya sahne fikrini buraya yazın..."
          value={anlatim}
          onChange={(e) => setAnlatim(e.target.value)}
        />
      </div>

      <div>
        <label className="alan-etiket" htmlFor="calisma-brief">
          Brief metni
        </label>
        <textarea
          id="calisma-brief"
          className="calisma-metin mono"
          rows={10}
          placeholder="# Brief başlıkları ve prodüksiyon kuralları..."
          value={briefMd}
          onChange={(e) => setBriefMd(e.target.value)}
        />
      </div>

      <div className="calisma-ust-satir">
        <div>
          <label className="alan-etiket" htmlFor="calisma-bolge">
            Gösterim bölgesi
          </label>
          <input
            id="calisma-bolge"
            className="giris mono"
            placeholder="TR, EU, US"
            value={bolgeMetin}
            onChange={(e) => setBolgeMetin(e.target.value)}
          />
        </div>
        <div className="calisma-lisans">
          <label className="onay-satir">
            <input
              type="checkbox"
              checked={h3Kabul}
              onChange={(e) => setH3Kabul(e.target.checked)}
            />
            <span>MiniMax H3 lisans koşullarını kabul ediyorum</span>
          </label>
          {briefVerisi?.h3_gerekli && (
            <span className="kucuk muted">Bu filmde H3 çekimi kullanılıyor.</span>
          )}
        </div>
      </div>

      <div className="row">
        <button className="btn main" type="submit" disabled={kaydediliyor}>
          {kaydediliyor ? 'Kaydediliyor...' : "Brief'i kaydet"}
        </button>
      </div>
    </form>
  );
}

export function ProjeCalismaAlani({
  slug,
  ekranNo,
  ekranAdi,
  adimlar,
  gecmis,
  uyarilar,
  pilotDurum,
  onYenile,
}: Props): JSX.Element {
  const ekranAdimlari = adimlar.filter((a) => a.ekran === ekranNo);

  const aciklama =
    pilotDurum === 'duraklatildi'
      ? 'Pilot duraklatıldı. Adımları elle düzenleyebilir veya üst çubuktan pilotu sürdürebilirsiniz.'
      : ekranNo === 1
        ? 'Brief, gösterim bölgesi, lisans kabulü ve anlatım alanlarını doğrudan düzenleyip kaydedin. İsterseniz üst çubuktan pilotu başlatabilirsiniz.'
        : 'Bu ekranın adımları ve güncel durumları. Projeyi elle yönetebilir veya üst çubuktan pilotu başlatabilirsiniz.';

  return (
    <section className="studyo-bolum calisma-alani">
      <div>
        <h2>{ekranAdi}</h2>
        <p className="sub">{aciklama}</p>
      </div>

      {ekranNo === 1 && <BriefCalismaFormu slug={slug} onYenile={onYenile} />}

      <div className="adim-kart-listesi">
        {ekranAdimlari.length === 0 ? (
          <div className="card">
            <p className="muted">Bu ekran için tanımlı adım bulunmuyor.</p>
          </div>
        ) : (
          ekranAdimlari.map((a) => {
            const durumBilgi = ADIM_DURUM_ETIKET[a.durum] ?? {
              etiket: a.durum,
              sinif: '',
            };
            const karar = gecmis.find((g) => g.adim === a.id);
            const uyari = uyarilar.find((u) => u.adim === a.id);
            const kaldiMi = a.durum === 'kaldi' || a.durum === 'hata';

            return (
              <article className="adim-kart" key={a.id}>
                <div className="panel-baslik">
                  <strong>{a.ad}</strong>
                  <span
                    className={`rozet${durumBilgi.sinif ? ` ${durumBilgi.sinif}` : ''}`}
                  >
                    {durumBilgi.etiket}
                  </span>
                </div>
                {a.neden && (
                  <p className={`kucuk adim-neden${kaldiMi ? ' bad' : ' muted'}`}>
                    {a.neden}
                  </p>
                )}
                {karar && (
                  <p className="kucuk muted adim-neden">
                    {karar.kaynak === 'otomatik'
                      ? `Pilot: ${karar.soz ?? karar.ad ?? 'otomatik geçti'}`
                      : `Kararınız: ${karar.soz ?? karar.ad ?? 'onaylandı'}`}
                  </p>
                )}
                {uyari && (
                  <p className="kucuk bad adim-neden">
                    {uyari.metin ?? uyari.soz ?? uyari.ad ?? 'Uyarı'}
                  </p>
                )}
              </article>
            );
          })
        )}
      </div>
    </section>
  );
}
