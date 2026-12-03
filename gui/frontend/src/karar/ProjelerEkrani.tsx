import { useCallback, useEffect, useMemo, useState, type FormEvent, type JSX } from 'react';
import {
  finderdaAc,
  projeleriOku,
  projeOlustur,
  type KararKipi,
  type ProjeOzeti,
} from './api';
import { boyutBicimle, projeFiltrele, ProjeTemizleDialog } from './ProjeTemizleDialog';

const SLUG_RE = /^[a-z0-9][a-z0-9_-]{1,60}$/;

const TR_HARITA: Record<string, string> = {
  ç: 'c', Ç: 'c', ğ: 'g', Ğ: 'g', ı: 'i', İ: 'i',
  ö: 'o', Ö: 'o', ş: 's', Ş: 's', ü: 'u', Ü: 'u', â: 'a', î: 'i',
};

function slugUret(ham: string): string {
  return ham
    .replace(/[çÇğĞıİöÖşŞüÜâî]/g, (c) => TR_HARITA[c] || c)
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60);
}

interface Props {
  onFilmAc: (slug: string) => void;
}

export function ProjelerEkrani({ onFilmAc }: Props): JSX.Element {
  const [projeler, setProjeler] = useState<ProjeOzeti[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [arama, setArama] = useState('');
  const [gorunum, setGorunum] = useState<'kartlar' | 'tablo'>('kartlar');
  const [temizleProje, setTemizleProje] = useState<ProjeOzeti | null>(null);

  // Yeni film formu
  const [baslik, setBaslik] = useState('');
  const [slug, setSlug] = useState('');
  const [slugElle, setSlugElle] = useState(false);
  const [kip, setKip] = useState<KararKipi>('otomatik');
  const [olusturuluyor, setOlusturuluyor] = useState(false);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      setProjeler(await projeleriOku());
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Projeler yüklenemedi');
    } finally {
      setYukleniyor(false);
    }
  }, []);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const temizSlug = slug.trim().toLowerCase();
  const slugGecerli = SLUG_RE.test(temizSlug);

  const olustur = async (e: FormEvent) => {
    e.preventDefault();
    if (!slugGecerli || olusturuluyor) return;
    setOlusturuluyor(true);
    setHata(null);
    setBildirim(null);
    try {
      const res = await projeOlustur(temizSlug, baslik.trim() || temizSlug.toUpperCase(), kip);
      setBaslik('');
      setSlug('');
      setSlugElle(false);
      await yukle();
      onFilmAc(res.slug);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Proje oluşturulamadı');
    } finally {
      setOlusturuluyor(false);
    }
  };

  const finderAc = async (projeSlug: string) => {
    try {
      await finderdaAc(projeSlug);
      setBildirim(`${projeSlug} Finder'da açıldı.`);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Finder açılamadı');
    }
  };

  const gosterilen = useMemo(() => projeFiltrele(projeler, arama), [projeler, arama]);

  return (
    <section className="studyo-bolum">
      <div className="panel-baslik">
        <div>
          <h2>Projeler</h2>
          <p className="sub">
            {arama.trim()
              ? `${gosterilen.length} / ${projeler.length} film`
              : `${projeler.length} film klasörü · Yeni film açın veya mevcut bir projeye Karar Odası'nda devam edin.`}
          </p>
        </div>
        <div className="row">
          <button className="btn small" type="button" disabled={yukleniyor} onClick={() => void yukle()}>
            {yukleniyor ? 'Yükleniyor...' : 'Yenile'}
          </button>
        </div>
      </div>

      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu">{bildirim}</div>}

      <form className="card yeni-film-form" onSubmit={(e) => void olustur(e)}>
        <div className="panel-baslik">
          <strong>Yeni film oluştur</strong>
          <div className="kip-secici" role="group" aria-label="Başlangıç kipi">
            <button
              type="button"
              className={`btn small${kip === 'otomatik' ? ' main' : ''}`}
              aria-pressed={kip === 'otomatik'}
              onClick={() => setKip('otomatik')}
            >
              Otomatik kip
            </button>
            <button
              type="button"
              className={`btn small${kip === 'yonetmen' ? ' main' : ''}`}
              aria-pressed={kip === 'yonetmen'}
              onClick={() => setKip('yonetmen')}
            >
              Yönetmen kipi
            </button>
          </div>
        </div>
        <div className="form-izgara">
          <div>
            <label className="alan-etiket" htmlFor="yeni-film-baslik">Film başlığı</label>
            <input
              id="yeni-film-baslik"
              className="giris"
              placeholder="örneğin: Yağmur Altında"
              value={baslik}
              onChange={(e) => {
                setBaslik(e.target.value);
                if (!slugElle) setSlug(slugUret(e.target.value));
              }}
            />
          </div>
          <div>
            <label className="alan-etiket" htmlFor="yeni-film-slug">Film kodu (klasör adı)</label>
            <input
              id="yeni-film-slug"
              className="giris mono"
              placeholder="örneğin: yagmur-altinda"
              value={slug}
              aria-invalid={Boolean(slug) && !slugGecerli}
              onChange={(e) => {
                setSlugElle(true);
                setSlug(e.target.value);
              }}
            />
          </div>
          <div className="form-eylem">
            <button
              className="btn main"
              type="submit"
              disabled={!slugGecerli || olusturuluyor}
            >
              {olusturuluyor ? 'Oluşturuluyor...' : 'Oluştur ve aç'}
            </button>
          </div>
        </div>
        {slug && !slugGecerli && (
          <p className="kucuk bad">En az 2 karakter; yalnız küçük harf, rakam, tire ve alt çizgi.</p>
        )}
      </form>

      <div className="arac-cubugu">
        <div className="arama-kutu">
          <input
            className="giris"
            placeholder="Film ara (ad, kod, aşama)..."
            aria-label="Film ara"
            value={arama}
            onChange={(e) => setArama(e.target.value)}
          />
          {arama && (
            <button
              type="button"
              className="btn small ghost"
              aria-label="Aramayı temizle"
              onClick={() => setArama('')}
            >
              Temizle
            </button>
          )}
        </div>
        <div className="row" role="group" aria-label="Görünüm biçimi">
          <button
            type="button"
            className={`btn small${gorunum === 'kartlar' ? ' main' : ''}`}
            aria-pressed={gorunum === 'kartlar'}
            onClick={() => setGorunum('kartlar')}
          >
            Kartlar
          </button>
          <button
            type="button"
            className={`btn small${gorunum === 'tablo' ? ' main' : ''}`}
            aria-pressed={gorunum === 'tablo'}
            onClick={() => setGorunum('tablo')}
          >
            Tablo
          </button>
        </div>
      </div>

      {yukleniyor && projeler.length === 0 ? (
        <div className="card">
          <p className="muted">Projeler yükleniyor...</p>
        </div>
      ) : gosterilen.length === 0 ? (
        <div className="card">
          <p className="muted">
            {projeler.length === 0 ? 'Henüz film yok. Yukarıdan ilk filmi oluşturabilirsiniz.' : 'Eşleşen film yok.'}
          </p>
        </div>
      ) : gorunum === 'tablo' ? (
        <div className="card tablo-kap">
          <table className="veri-tablo">
            <thead>
              <tr>
                <th>Film</th>
                <th>Kod</th>
                <th>Biçim</th>
                <th>Plan / Take / Seçili</th>
                <th>Aşama</th>
                <th>Boyut</th>
                <th>İşlemler</th>
              </tr>
            </thead>
            <tbody>
              {gosterilen.map((p) => {
                const engel = p.brief_gate_error || p.h3_gate_error;
                return (
                  <tr key={p.slug}>
                    <td>
                      <strong>{p.display_title || p.title || p.slug}</strong>
                      {engel && <div className="kucuk bad">{engel}</div>}
                    </td>
                    <td className="mono muted">{p.slug}</td>
                    <td className="mono">{p.aspect || '16:9'} · {p.fps ?? 24} fps</td>
                    <td className="mono">
                      {p.shot_count ?? 0} / {p.take_count ?? 0} / {p.selected_takes_count ?? 0}
                    </td>
                    <td>{p.current_stage || '-'}</td>
                    <td className="mono">{typeof p.disk_bytes === 'number' ? boyutBicimle(p.disk_bytes) : '—'}</td>
                    <td>
                      <div className="row">
                        <button className="btn main small" type="button" onClick={() => onFilmAc(p.slug)}>
                          Karar Odası&apos;nda aç
                        </button>
                        <button className="btn small" type="button" onClick={() => void finderAc(p.slug)}>
                          Finder
                        </button>
                        <button className="btn small ghost" type="button" onClick={() => setTemizleProje(p)}>
                          Temizle
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="proje-listesi">
          {gosterilen.map((p) => {
            const engel = p.brief_gate_error || p.h3_gate_error;
            return (
              <article className="proje-kart" key={p.slug}>
                <div className="proje-kart-ana">
                  <div className="panel-baslik">
                    <div>
                      <strong className="proje-ad">{p.display_title || p.title || p.slug}</strong>
                      <div className="kucuk mono muted">
                        {p.slug} · {p.aspect || '16:9'} · {p.fps ?? 24} fps
                        {typeof p.disk_bytes === 'number' ? ` · ${boyutBicimle(p.disk_bytes)}` : ''}
                      </div>
                    </div>
                    <span className="rozet">{p.current_stage || 'Hazır'}</span>
                  </div>
                  <div className="kucuk muted">
                    {p.shot_count ?? 0} plan · {p.take_count ?? 0} take · {p.selected_takes_count ?? 0} seçili
                  </div>
                  {engel && <div className="kucuk bad">{engel}</div>}
                </div>
                <div className="row">
                  <button
                    className="btn main small"
                    type="button"
                    onClick={() => onFilmAc(p.slug)}
                  >
                    Karar Odası&apos;nda aç
                  </button>
                  <button
                    className="btn small"
                    type="button"
                    onClick={() => void finderAc(p.slug)}
                  >
                    Finder
                  </button>
                  <button
                    className="btn small ghost"
                    type="button"
                    onClick={() => setTemizleProje(p)}
                  >
                    Temizle / Sil
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {temizleProje && (
        <ProjeTemizleDialog
          proje={temizleProje}
          onKapat={() => setTemizleProje(null)}
          onTamam={(mesaj) => {
            setTemizleProje(null);
            setBildirim(mesaj);
            void yukle();
          }}
        />
      )}
    </section>
  );
}
