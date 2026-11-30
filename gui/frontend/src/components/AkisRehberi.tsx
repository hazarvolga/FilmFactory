import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { sonrakiHedef, type Akis, type AkisAdim, type AkisHedef } from '../lib/akis';

interface Props {
  slug: string;
  /** Bir adımın ekranına git (sekme + alt sekme). */
  onGit: (hedef: AkisHedef) => void;
  /** Değişince akış yeniden okunur (iş bitti, kayıt yapıldı). */
  refreshTick?: number;
}

/** Yönlendirici akış: her an tek "Şimdi" adımı, biten adımlar tek satır, gelmemiş adımlar kilitli ve nedenli. Salt okunur; eylemler mevcut ekranlara gider. */
export function AkisRehberi({ slug, onGit, refreshTick = 0 }: Props) {
  const [akis, setAkis] = useState<Akis | null>(null);
  const [hata, setHata] = useState<string | null>(null);

  const yukle = useCallback(async () => {
    setHata(null);
    try { setAkis(await apiFetch<Akis>(`/api/projects/${slug}/akis`)); } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Akış okunamadı');
    }
  }, [slug]);
  useEffect(() => { void yukle(); }, [yukle, refreshTick]);

  if (hata) {
    return (
      <div className="banner-warn" role="alert">
        <span>{hata}</span>
        <button type="button" className="btn btn-sm" onClick={() => { void yukle(); }}>Yeniden dene</button>
      </div>
    );
  }
  if (!akis) return <p className="hint">Akış okunuyor…</p>;

  const simdi = akis.adimlar.find((a) => a.id === akis.simdi) ?? null;
  const sonra = akis.adimlar.find((a) => a.id === akis.sonra) ?? null;
  const sira = simdi ? akis.adimlar.indexOf(simdi) + 1 : akis.adimlar.length;
  const yuzde = Math.round((akis.ilerleme.yapildi / akis.ilerleme.toplam) * 100);
  let sonGrup = '';

  const satir = (a: AkisAdim) => {
    if (a.durum === 'yapildi') {
      return (
        <div className="akis-satir is-yapildi" key={a.id}>
          <span className="akis-isaret" aria-hidden="true">✓</span>
          <span className="akis-ad">{a.ad}</span>
          <span className="akis-ozet">{a.ozet}</span>
          {a.bayat && <span className="akis-bayat">Temel bilgiler değişti, gözden geçirin</span>}
          <button type="button" className="btn btn-ghost btn-sm" aria-label={`${a.ad} düzenle`} onClick={() => onGit(a.hedef)}>Düzenle</button>
        </div>
      );
    }
    if (a.durum === 'simdi') {
      return (
        <section className="akis-kart" key={a.id} data-testid="akis-simdi" aria-label={`Şimdi: ${a.ad}`}>
          <div className="akis-kart-baslik"><span className="akis-rozet">Şimdi</span><h2>{a.ad}</h2></div>
          {a.ozet && <p className="akis-durum">Şu an: {a.ozet}</p>}
          <div className="akis-kart-alt">
            <button type="button" className="btn btn-primary" onClick={() => onGit(a.hedef)}>{a.eylem} →</button>
            <span className="hint">{a.neden}</span>
          </div>
        </section>
      );
    }
    return (
      <div className="akis-satir is-kilitli" key={a.id}>
        <span className="akis-isaret" aria-hidden="true">·</span>
        <span className="akis-ad">{a.ad}</span>
        <span className="akis-ozet">{a.kilit_nedeni}</span>
      </div>
    );
  };

  return (
    <div className="akis">
      <section className="akis-ust" data-testid="akis-ust">
        {akis.bitti ? (
          <>
            <span className="hint akis-ok">Hepsi tamam</span>
            <h1 className="akis-baslik">Hikâye ve görsel dünya hazır</h1>
            <div><button type="button" className="btn btn-primary" onClick={() => onGit(sonrakiHedef(akis))}>{akis.sonraki_ekran.ad} →</button></div>
          </>
        ) : (
          <>
            <div className="akis-ust-satir">
              <span>Şimdi · adım {sira} / {akis.ilerleme.toplam}</span>
              <span>{sonra ? `Sonra: ${sonra.ad}` : 'Son adım'}</span>
            </div>
            <h1 className="akis-baslik">{simdi?.ad}</h1>
          </>
        )}
        <div className="akis-cubuk" role="progressbar" aria-valuemin={0} aria-valuemax={akis.ilerleme.toplam} aria-valuenow={akis.ilerleme.yapildi}>
          <div style={{ width: `${yuzde}%` }} />
        </div>
      </section>
      {akis.adimlar.map((a) => {
        const grupEtiketi = a.grup !== sonGrup ? <div className="akis-grup" key={`g-${a.grup}`}>{a.grup}</div> : null;
        sonGrup = a.grup;
        return <div key={a.id}>{grupEtiketi}{satir(a)}</div>;
      })}
    </div>
  );
}
