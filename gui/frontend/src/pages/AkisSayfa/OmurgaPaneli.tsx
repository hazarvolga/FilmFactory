import { useCallback, useEffect, useId, useRef, useState } from 'react';
import {
  bekleyenKarar, donusSecenekleri, kalanAdimlar, kararVer, kayitsizOneriler, kipDegistir, kosuOzeti, omurgaOku,
  oneriYokSay, seritHedefi, ucYok, type KararKipi, type KayitsizOneri, type Omurga, type OmurgaAdim,
} from '../../lib/omurga';

interface Props {
  slug: string;
  /** Şerit kimliğine git ("Önerilen düzeltme", "Şuraya dön"). */
  onGit: (seritId: string) => void;
  /** Değişince omurga yeniden okunur (sayfanın son durum nesnesi ya da yenileme sayacı). */
  tetik?: unknown;
  /** Karar ya da "yok say" yazıldıktan sonra sayfa durumu tazelensin. */
  onDegisti?: () => void;
}

const hataMetni = (e: unknown) => (e instanceof Error ? e.message : 'Beklenmeyen hata');
const GOSTERILEN_KALAN = 4;

function KalanSatiri({ adim, hedef, onGit }: { adim: OmurgaAdim; hedef: string | null; onGit: (id: string) => void }) {
  return (
    <li className="akis-omurga-kalan">
      <span className="akis-omurga-isaret" aria-hidden="true">✕</span>
      <span><strong>{adim.ad}</strong> kaldı{adim.neden ? `: ${adim.neden}` : '.'}</span>
      {hedef && (
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => onGit(hedef)}>
          Önerilen düzeltme{adim.oneri?.eylem ? `: ${adim.oneri.eylem}` : ''}
        </button>
      )}
    </li>
  );
}

interface KararProps { slug: string; omurga: Omurga; karar: OmurgaAdim; onGit: (id: string) => void; onVerildi: (o: Omurga) => void }

/** Karar A ekranı: yönetmenin sözü zorunlu; "Şuraya dön" karara bağlı adımların ekranına götürür. Pilot buradan yazmaz. */
function KararAEkrani({ slug, omurga, karar, onGit, onVerildi }: KararProps) {
  const [soz, setSoz] = useState('');
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const alanId = useId();
  const secenekler = donusSecenekleri(omurga, karar.id);
  const onayla = async () => {
    setGonderiliyor(true);
    setHata(null);
    try {
      onVerildi(await kararVer(slug, karar.id, soz.trim()));
      setSoz('');
    } catch (e) {
      setHata(hataMetni(e));
    } finally {
      setGonderiliyor(false);
    }
  };
  return (
    <div className="akis-omurga-karar" role="group" aria-label={karar.ad}>
      <p className="akis-omurga-karar-baslik"><strong>{karar.ad}</strong>{karar.durum === 'bayat' ? ' (bayatladı)' : ''}</p>
      <p className="akis-not">{karar.neden}</p>
      <label htmlFor={alanId}>Sözünüz (hikâye, look ve kimlikler için)</label>
      <textarea id={alanId} rows={2} value={soz} onChange={(e) => setSoz(e.target.value)} disabled={gonderiliyor} />
      <div className="akis-omurga-karar-eylem">
        <button type="button" className="akis-dugme akis-dugme-ana" disabled={!soz.trim() || gonderiliyor}
          onClick={() => { void onayla(); }}>
          {gonderiliyor ? 'Kaydediliyor…' : 'Beğendim, onayla'}
        </button>
        {secenekler.length > 0 && (
          <label className="akis-omurga-don">
            Şuraya dön{' '}
            <select value="" onChange={(e) => { if (e.target.value) onGit(e.target.value); }}>
              <option value="">Adım seçin…</option>
              {secenekler.map((s) => <option key={s.id} value={s.serit}>{s.ad}</option>)}
            </select>
          </label>
        )}
      </div>
      {hata && <p className="akis-not" role="alert">Karar kaydedilemedi: {hata}</p>}
    </div>
  );
}

function KayitsizListe({ slug, oneriler, onDegisti }: { slug: string; oneriler: KayitsizOneri[]; onDegisti: (o: KayitsizOneri[]) => void }) {
  const [hata, setHata] = useState<string | null>(null);
  const [suruyor, setSuruyor] = useState(false);
  const yokSay = async (o: KayitsizOneri) => {
    setHata(null);
    setSuruyor(true);
    try {
      onDegisti((await oneriYokSay(slug, o)).oneriler);
    } catch (e) {
      setHata(hataMetni(e));
    } finally {
      setSuruyor(false);
    }
  };
  return (
    <div className="akis-omurga-oneriler">
      <p className="akis-not">Senaryoda kayıtsız {oneriler.length} öğe var. Süreklilik'ten ekleyin ya da kayda gerek yoksa yok sayın.</p>
      <ul>
        {oneriler.map((o) => (
          <li key={`${o.tur ?? ''}:${o.ad}`}>
            {o.ad}{o.tur ? ` (${o.tur})` : ''}{' '}
            <button type="button" className="akis-dugme akis-dugme-kucuk" disabled={suruyor}
              onClick={() => { void yokSay(o); }}>Yok say</button>
          </li>
        ))}
      </ul>
      {hata && <p className="akis-not" role="alert">Yok sayılamadı: {hata}</p>}
    </div>
  );
}

const KIP_SECENEKLERI: { kip: KararKipi; ad: string; ipucu: string }[] = [
  { kip: 'otomatik', ad: 'Otomatik', ipucu: 'Kararlar pilotu durdurmaz; uyarı olarak kalır, sonradan onaylarsınız.' },
  { kip: 'yonetmen', ad: 'Yönetmen', ipucu: 'Pilot her kararda durur ve sizin sözünüzü bekler.' },
];

/** Karar kipi anahtari. Lisans ve GPU onayi iki kipte de durur (sunucu kurali); burada yalniz kip yazilir. */
function KipAnahtari({ slug, kip, onDegisti }: { slug: string; kip: KararKipi; onDegisti: (o: Omurga) => void }) {
  const [suruyor, setSuruyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const sec = async (yeni: KararKipi) => {
    if (yeni === kip) return;
    setSuruyor(true);
    setHata(null);
    try {
      onDegisti(await kipDegistir(slug, yeni));
    } catch (e) {
      setHata(hataMetni(e));
    } finally {
      setSuruyor(false);
    }
  };
  return (
    <div className="akis-omurga-kip" role="group" aria-label="Karar kipi">
      <span className="akis-not">Kip:</span>
      {KIP_SECENEKLERI.map((s) => (
        <button key={s.kip} type="button" className={`akis-dugme akis-dugme-kucuk${s.kip === kip ? ' akis-dugme-ana' : ''}`}
          aria-pressed={s.kip === kip} title={s.ipucu} disabled={suruyor} onClick={() => { void sec(s.kip); }}>
          {s.ad}
        </button>
      ))}
      {hata && <span className="akis-not" role="alert">Kip değiştirilemedi: {hata}</span>}
    </div>
  );
}

const OTOMATIK_NOTU = 'Otomatik kip: bu karar pilotu durdurmaz, pilot devam eder. İsterseniz kendi sözünüzle onaylayın ya da geri dönün.';

function kararGecidi(karar: OmurgaAdim, omurga: Omurga, onGit: (id: string) => void) {
  const hedef = seritHedefi(omurga, karar.id);
  return (
    <p className="akis-not">
      {karar.ad} sizin kararınızı bekliyor.{' '}
      {hedef && <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => onGit(hedef)}>Karar ekranına git</button>}
    </p>
  );
}

/**
 * Omurga paneli (A5): sıradaki karara giden koşu sayacı, "kaldı" adımlar ve önerilen düzeltme, bekleyen karar ekranı
 * ve kayıtsız öneriler. Durumu yalnız `/adimlar`'dan okur; yazdığı tek şey yönetmenin kendi tıklamasıdır.
 */
export function OmurgaPaneli({ slug, onGit, tetik, onDegisti }: Props) {
  const [omurga, setOmurga] = useState<Omurga | null>(null);
  const [oneriler, setOneriler] = useState<KayitsizOneri[]>([]);
  const [hata, setHata] = useState<string | null>(null);
  const sonIstek = useRef(0);

  // Yalnız en son istek yazar: film değişince eski filmin geç gelen yanıtı yeni filmin üstüne düşmez.
  const oku = useCallback(async () => {
    const no = ++sonIstek.current;
    try {
      const [o, k] = await Promise.all([omurgaOku(slug), kayitsizOneriler(slug).catch(() => [])]);
      if (no !== sonIstek.current) return;
      setOmurga(o);
      setOneriler(o ? k : []);
      setHata(null);
    } catch (e) {
      if (no !== sonIstek.current) return;
      setHata(ucYok(e) ? null : hataMetni(e));
    }
  }, [slug]);

  useEffect(() => {  // film değişti: önceki filmin durumu ve kararı ekranda kalmaz
    setOmurga(null);
    setOneriler([]);
    setHata(null);
  }, [slug]);

  useEffect(() => { void oku(); }, [oku, tetik]);

  if (!omurga) {
    return hata ? <p className="akis-omurga akis-not" role="status">Adım durumu okunamadı: {hata}</p> : null;
  }
  const kosu = kosuOzeti(omurga);  // omurgaOku biçimi doğruladı
  const kalan = kalanAdimlar(omurga);
  const karar = bekleyenKarar(omurga);
  const degisti = () => { onDegisti?.(); };

  return (
    <section className="akis-omurga" aria-label="Adım denetimi">
      <p className="akis-omurga-kosu" role="status">
        {omurga.bitti ? 'Tüm adımlar geçti ve onaylandı.' : kosu.karar
          ? <>Sonraki karar: <strong>{kosu.karar.ad}</strong> · {kosu.biten}/{kosu.toplam} adım hazır</>
          : omurga.ozet}
      </p>
      {kalan.length > 0 && (
        <ul className="akis-omurga-kalanlar" aria-label="Kalan adımlar">
          {kalan.slice(0, GOSTERILEN_KALAN).map((a) => (
            <KalanSatiri key={a.id} adim={a} hedef={seritHedefi(omurga, a.oneri?.hedef_adim ?? a.id)} onGit={onGit} />
          ))}
          {kalan.length > GOSTERILEN_KALAN && <li className="akis-not">ve {kalan.length - GOSTERILEN_KALAN} adım daha</li>}
        </ul>
      )}
      {omurga.kip && <KipAnahtari slug={slug} kip={omurga.kip} onDegisti={(o) => { setOmurga(o); degisti(); }} />}
      {karar && omurga.kip === 'otomatik' && <p className="akis-not">{OTOMATIK_NOTU}</p>}
      {karar?.id === 'karar_a' && (
        <KararAEkrani key={`${slug}:${karar.id}`} slug={slug} omurga={omurga} karar={karar} onGit={onGit}
          onVerildi={(o) => { setOmurga(o); degisti(); }} />
      )}
      {karar && karar.id !== 'karar_a' && kararGecidi(karar, omurga, onGit)}
      {oneriler.length > 0 && (
        <KayitsizListe slug={slug} oneriler={oneriler} onDegisti={(o) => { setOneriler(o); degisti(); void oku(); }} />
      )}
      {hata && <p className="akis-not" role="status">Güncel adım durumu alınamadı: {hata}</p>}
    </section>
  );
}
