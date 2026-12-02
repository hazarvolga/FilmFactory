import { useRef, useState } from 'react';
import { akisKilitKapat, akisKilitTemizle, akisKilitYaz, type AkisSayfa } from '../../lib/akisSayfa';
import { sonrakiSecim } from './otomatikIlerle';

export interface Yonlendirme { metin: string; oncekiId: string | null; oncekiAd: string | null }

interface Girdi {
  slug: string;
  veri: AkisSayfa | null;
  seciliId: string | null;
  yenile: () => Promise<AkisSayfa | null>;
  uygula: (v: AkisSayfa) => void;
  goster: (v: AkisSayfa) => void;
  setSecili: (id: string) => void;
  secVeYaz: (id: string, yerine: boolean) => void;
  onSaved: () => void;
  onEylemBitti: () => void;
}

/**
 * Hazırlık eylemleri (kilit aç/kapat, kayıt, onay) ve sonrasındaki yönlendirme kararı. Karar yalnız slug ve
 * seçim eylemden beri değişmediyse uygulanır; yalnız hazırlıkta etkilidir (`sonrakiSecim`).
 */
export function useKilitEylemleri(g: Girdi) {
  const [yonlendirme, setYonlendirme] = useState<Yonlendirme | null>(null);
  const son = useRef(g);
  son.current = g;

  const karar = (onceki: AkisSayfa, yeni: AkisSayfa, seciliId: string, s: string) => {
    const c = son.current;
    if (c.slug !== s || c.seciliId !== seciliId) return;
    const k = sonrakiSecim(onceki, yeni, seciliId, true);
    if (!k.ileti) { setYonlendirme(null); return; }
    const eski = onceki.adimlar.find((a) => a.id === seciliId);
    if (k.secilecek) c.secVeYaz(k.secilecek, true);
    else c.setSecili(seciliId);
    setYonlendirme({ metin: k.ileti, oncekiId: k.secilecek ? seciliId : null, oncekiAd: k.secilecek ? (eski?.ad ?? null) : null });
  };

  // yenile() eylemden sonra başlayan istekten gelen veriyle çözülür; eylem sonucu form kirli olsa da gösterilir.
  const eylemBitti = async () => {
    const { veri: onceki, seciliId, slug: s } = son.current;
    const yeni = await son.current.yenile();
    if (!yeni || son.current.slug !== s) return;
    son.current.goster(yeni);
    if (onceki && seciliId) karar(onceki, yeni, seciliId, s);
  };

  /** PUT sonucu yalnız istek başladığındaki film hâlâ açıksa uygulanır; karar istekten ÖNCEKİ veriyle verilir. */
  const kilitSonrasi = async (s: string, adimId: string, onceki: AkisSayfa | null, yeni: AkisSayfa) => {
    const c = son.current;
    if (c.slug !== s || !onceki) return;
    karar(onceki, yeni, adimId, s);
    c.uygula(yeni);
    c.goster(yeni);
    const taze = await c.yenile();
    if (taze && son.current.slug === s) son.current.goster(taze);
  };

  const kilitAc = async (adimId: string, neden: string) => {
    const { slug: s, veri: onceki } = son.current;
    await kilitSonrasi(s, adimId, onceki, await akisKilitYaz(s, adimId, true, neden));
  };
  const kilitKapat = async (adimId: string) => {
    const { slug: s, veri: onceki } = son.current;
    await kilitSonrasi(s, adimId, onceki, await akisKilitKapat(s, adimId));
  };
  const kaydedildi = () => {
    g.onSaved();
    // Kayıtla tamamlanan adımda eski kilit kaydı kalmasın (en iyi çaba). Yenileme temizlikten SONRA: yoksa eski
    // açık kilit ekranda kalabilir.
    void akisKilitTemizle(g.slug).catch(() => undefined).then(() => eylemBitti());
  };
  const onaylandi = () => { void eylemBitti(); g.onEylemBitti(); };

  return { yonlendirme, setYonlendirme, kilitAc, kilitKapat, kaydedildi, onaylandi };
}
