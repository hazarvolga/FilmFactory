import { useRef, useState, type Ref } from 'react';
import { busyAyrintisi } from '../../api';
import { BusyBandi } from './BusyBandi';
import { akisOnayGeriAl, akisOnayVer, type SayfaAdim } from '../../lib/akisSayfa';

interface Props {
  slug: string;
  adim: SayfaAdim;
  /** Tek onay kapısı (Senaryo & Look): birden fazla sunucu onay adımını tek tıkla sırayla onaylar. */
  birlesikAdimlar?: ReadonlyArray<SayfaAdim>;
  /** Şimdiki adım; seçili adım sıradaysa "Önce: ..." nedeninde gösterilir. */
  simdi?: SayfaAdim | null;
  onOnaylandi: () => void;
  /** GPU meşgul bandındaki "Yenile" için; yalnız tıklamayla çağrılır. */
  onYenile?: () => void;
  /** Gömülü formda kaydedilmemiş değişiklik: onay diskteki eski değeri onaylayacağı için kilitlenir. */
  kirli?: boolean;
  /** Not alanı: alt eylemin "Onaya git → …" düğmesi odağı buraya taşır (onayı kendisi yazmaz, R12). */
  notRef?: Ref<HTMLTextAreaElement>;
}

const BASLIK: Record<string, string> = {
  gorsel_kurallar: 'Ton ve stil onayı',
  senaryo: 'Senaryo onayı',
};
const ACIKLAMA: Record<string, string> = {
  gorsel_kurallar: 'Film için kilitli ton ve stil kuralları onaylanır; sonradan değişirse onay eskir.',
  senaryo: 'Sahne senaryosu yönetmen kararı olarak onaylanır; Brief ya da sinopsis değişirse onay eskir.',
};
const SABLON_SORUSU = 'Kurallar hâlâ şablon. Yine de onaylansın mı?';
const GENEL_HATA = 'Onay kaydedilemedi. Lütfen tekrar deneyin.';
const GERI_AL_HATA = 'Onay geri alınamadı. Lütfen tekrar deneyin.';

function hataMetni(e: unknown, genel = GENEL_HATA): string {
  const m = e instanceof Error ? e.message.trim() : '';
  return !m || m.includes('[object Object]') ? genel : m;
}

/** Yönetmen kararı kutusu: neyi onayladığınız, görünür not, "not yok" uyarısı; onay yalnız tıklamayla. */
export function OnayKutusu({ slug, adim, birlesikAdimlar, simdi = null, onOnaylandi, onYenile, kirli = false, notRef }: Props) {
  const [not, setNot] = useState('');
  const [calisiyor, setCalisiyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [mesgul, setMesgul] = useState<{ etiket: string; sn: number } | null>(null);
  const [yeniden, setYeniden] = useState(false);
  const [soru, setSoru] = useState(false);
  const surer = useRef(false);
  const coklu = (birlesikAdimlar?.length ?? 0) > 1 ? birlesikAdimlar! : null;
  const aciklama = coklu
    ? 'Ton ve stil ile senaryo tek yönetmen kararı olarak onaylanır; sonradan değişirse onay eskir.'
    : ACIKLAMA[adim.id];
  if (!aciklama) return null;
  const hedefler = coklu
    ? (yeniden ? coklu : coklu.filter((a) => a.durum !== 'yapildi' && !(a.durum === 'sirada' && a.kilit !== 'acik')))
    : [adim];
  const sirada = coklu
    ? !coklu.every((a) => a.durum === 'yapildi') && hedefler.length === 0
    : (adim.durum === 'sirada' && adim.kilit !== 'acik');
  const onayli = (coklu ? coklu.every((a) => a.durum === 'yapildi') : adim.durum === 'yapildi') && !yeniden;

  const onayla = async () => {
    if (surer.current || sirada || kirli) return;
    if (hedefler.some((a) => /şablon/i.test(a.ozet)) && !window.confirm(SABLON_SORUSU)) return;
    surer.current = true;
    setCalisiyor(true);
    setHata(null);
    setMesgul(null);
    let basarili = 0;
    try {
      for (const h of hedefler) {
        await akisOnayVer(slug, h.id, not.trim());
        basarili += 1;
      }
      setNot('');
      setYeniden(false);
      onOnaylandi();
    } catch (e) {
      if (basarili > 0) onOnaylandi();
      const b = busyAyrintisi(e);
      if (b) setMesgul(b); else setHata(hataMetni(e));
    } finally {
      surer.current = false;
      setCalisiyor(false);
    }
  };

  const geriAl = async () => {
    if (surer.current) return;
    surer.current = true;
    setCalisiyor(true);
    setHata(null);
    try {
      await akisOnayGeriAl(slug, coklu ? 'gorsel_kurallar' : adim.id);
      setSoru(false);
      onOnaylandi();
    } catch (e) {
      setHata(hataMetni(e, GERI_AL_HATA));
    } finally {
      surer.current = false;
      setCalisiyor(false);
    }
  };

  const baslik = coklu ? 'Senaryo & Look onayı' : (BASLIK[adim.id] ?? 'Yönetmen kararı');
  const ozetMetin = coklu
    ? coklu.map((a) => `${a.ad}: ${a.durum === 'yapildi' ? 'onaylı' : (a.ozet || a.durum)}`).join(' · ')
    : (adim.ozet || adim.ad);
  return (
    <section className="akis-onay" aria-label="Yönetmen kararı">
      <div className="akis-onay-ust">
        <h2>{baslik} <span className="akis-onay-rozet">Yönetmen kararı</span></h2>
        <span className="akis-onay-ozet"><b>Neyi onaylıyorsunuz:</b> {ozetMetin}</span>
      </div>
      <p className="akis-not akis-onay-aciklama">{aciklama}</p>
      {onayli ? (
        <div className="akis-onay-eylem">
          <p role="status">Onaylandı. Bu karar kayıtlı.</p>
          <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => setYeniden(true)}>Yeniden onayla…</button>
          {(adim.id === 'gorsel_kurallar' || coklu?.some((a) => a.id === 'gorsel_kurallar')) && !soru && (
            <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => setSoru(true)}>Onayı geri al</button>
          )}
          {soru && (<>
            <span className="akis-not">Onay geri alınsın mı? Adım yeniden sizden beklenecek.</span>
            <button type="button" className="akis-dugme akis-dugme-kucuk" disabled={calisiyor} onClick={() => { void geriAl(); }}>Evet, geri al</button>
            <button type="button" className="akis-dugme akis-dugme-kucuk" disabled={calisiyor} onClick={() => setSoru(false)}>Vazgeç</button>
          </>)}
          {hata && <p className="akis-hata" role="alert">{hata}</p>}
        </div>
      ) : (<>
      {(coklu ? yeniden : adim.durum === 'yapildi') && <p className="akis-onay-uyari">Yeniden onay önceki notun yerine geçer.</p>}
      <div className="akis-onay-satir">
        <label className="akis-onay-etiket">
          <span className="akis-onay-etiket-ad">Yönetmen notu (isteğe bağlı)</span>
          <textarea ref={notRef} rows={1} value={not} placeholder="Yönetmen notu (isteğe bağlı)" onChange={(e) => setNot(e.target.value)} />
        </label>
        <button type="button" className="akis-dugme akis-dugme-ana" disabled={calisiyor || sirada || kirli} onClick={() => { void onayla(); }}>Onayla</button>
      </div>
      <div className="akis-onay-eylem">
        {not.trim() === '' && <span className="akis-onay-uyari" role="status">Not yok: onay notsuz kaydedilir.</span>}
        {kirli && <span className="akis-onay-uyari" role="status" data-testid="onay-kirli">Önce kaydedin: ekrandaki değişiklikler henüz yazılmadı, onay eski değeri onaylardı.</span>}
        {sirada && <span className="akis-not">{simdi ? `Önce: ${simdi.ad}` : 'Önce sıradaki adımı tamamlayın'}</span>}
      </div>
      {mesgul && <BusyBandi {...mesgul} onYenile={() => onYenile?.()} />}
      {hata && <p className="akis-hata" role="alert">{hata}</p>}
      </>)}
    </section>
  );
}
