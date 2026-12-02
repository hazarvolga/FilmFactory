import { sayfaDurumEtiketi, type SayfaAdim } from '../../../../lib/akisSayfa';
import type { UretimDurum } from '../../../../lib/uretimDurum';
import type { Adim13 } from '../../onUcAdim/adim13';
import { kapiDurumu } from '../../onUcAdim/kapiDurumu';
import { devamEylemi, onayEylemi } from '../eylemler';
import type { AdimBag, AdimEylemTanimi, KolonSatiri, KolonTanimi } from '../kolonTipleri';

type Bul = (id: string) => SayfaAdim | undefined;

const DURUM: Record<SayfaAdim['durum'], KolonSatiri['durum']> = { yapildi: 'ok', bekleniyor: 'uyari', eskimis: 'uyari', sirada: 'eksik' };

function kontrol(bul: Bul, id: string, etiket: string, git?: string): KolonSatiri[] {
  const a = bul(id);
  if (!a) return [];
  return [{ id: `k:${id}`, etiket, deger: `${sayfaDurumEtiketi(a.durum)}${id === 'kapilar' && a.ozet ? ` · ${a.ozet}` : ''}`, durum: DURUM[a.durum], adimId: git }];
}

function kilitSatiri(n: 1 | 2, ud: UretimDurum | null): KolonSatiri {
  const d = kapiDurumu(n, ud);
  const durum: KolonSatiri['durum'] = d.durum === 'kilitli' ? 'ok' : d.durum === 'eskimis' ? 'uyari' : d.etiket === 'bilinmiyor' ? 'bilgi' : 'eksik';
  return { id: `kilit${n}`, etiket: n === 1 ? 'Storyboard onayı (KİLİT 1)' : 'Picture lock (KİLİT 2)', deger: d.neden ? `${d.etiket} · ${d.neden}` : d.etiket, durum };
}

/**
 * Kapının alt eylemi: kayıt güncel değilse "Onaya git → …" (yalnız odağı kapının not kutusuna taşır, R12); kilitliyse ya
 * da durum bilinmiyorsa (yazma düğmesi yok) "Devam → …". Hiçbir durumda düğme kendisi yazmaz.
 */
function kapiEylemi(n: 1 | 2, ud: UretimDurum | null, ileri: AdimBag | null): AdimEylemTanimi {
  const d = kapiDurumu(n, ud);
  return d.durum === 'kilitli' || d.etiket === 'bilinmiyor' ? devamEylemi(ileri) : onayEylemi(ileri);
}

const sayi = (n: number | null | undefined, birim: string): string => (typeof n === 'number' ? `${n} ${birim}` : 'bilinmiyor');

/**
 * Kapı kolonları (salt okunur; kilit düğmeleri ortadaki `KilitKapisi`nde). K1: kontrol listesi (senaryo, Look, kimlik
 * kilidi, kapılar, storyboard onayı); K2: kurgu özeti `uretim-durum`'dan. Alt eylem `kapiEylemi`.
 */
export function kapiKolonlari(adim: Adim13, bul: Bul, ud: UretimDurum | null, ileri: AdimBag | null): KolonTanimi {
  if (adim.id === 'kilit-2') {
    const miks = ud?.miks ?? null;
    return {
      sol: { baslik: 'Kurgudan', bos: 'Bu adımın girdisi henüz okunmadı.', satirlar: [
        { id: 'klip', etiket: 'Kesim', deger: sayi(ud?.klip_sayisi, 'klip'), durum: (ud?.klip_sayisi ?? 0) > 0 ? 'ok' : 'bilgi', adimId: 'kurgu' },
        { id: 'sure', etiket: 'Kesim süresi', deger: sayi(ud?.kesim?.sure_sn, 'sn'), durum: 'bilgi', adimId: 'kurgu' },
        { id: 'cikti', etiket: 'Son kurgu çıktısı', deger: ud === null ? 'bilinmiyor' : (ud.kesim?.cikti ?? 'yok'), durum: ud?.kesim?.cikti ? 'ok' : 'bilgi', adimId: 'kurgu' },
        { id: 'miks', etiket: 'Miks', deger: miks ?? 'bilinmiyor', durum: miks === 'tamam' ? 'ok' : miks === 'bayat' ? 'uyari' : 'bilgi' },
      ] },
      sag: { baslik: 'Post için', bos: 'Bu adımdan henüz çıktı yok.', satirlar: [kilitSatiri(2, ud)] },
      eylem: kapiEylemi(2, ud, ileri),
    };
  }
  return {
    sol: { baslik: 'Kontrol listesi', bos: 'Kontrol listesi henüz okunmadı.', satirlar: [
      ...kontrol(bul, 'senaryo', 'Senaryo onayı', 'senaryo'), ...kontrol(bul, 'gorsel_kurallar', 'Look onayı', 'gorsel_kurallar'),
      ...kontrol(bul, 'gorsel_kimlik', 'Kimlik kilidi', 'gorsel_kimlik'), ...kontrol(bul, 'kapilar', 'Kapılar'), kilitSatiri(1, ud),
    ] },
    sag: { baslik: 'Çekim için', bos: 'Bu adımdan henüz çıktı yok.', satirlar: [
      { id: 'tahta', etiket: 'Storyboard tahtası', deger: sayi(ud?.tahta_sayisi, 'tahta'), durum: (ud?.tahta_sayisi ?? 0) > 0 ? 'ok' : 'bilgi', adimId: 'storyboard' },
    ] },
    eylem: kapiEylemi(1, ud, ileri),
  };
}
