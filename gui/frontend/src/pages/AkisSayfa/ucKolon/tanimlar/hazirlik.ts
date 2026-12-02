import { onayGerekli, sayfaDurumEtiketi, type SayfaAdim } from '../../../../lib/akisSayfa';
import type { UretimDurum } from '../../../../lib/uretimDurum';
import type { ProjectState } from '../../../../types';
import type { BirlesikAdim } from '../../adimModeli';
import type { Adim13 } from '../../onUcAdim/adim13';
import { devamEylemi, onayEylemi } from '../eylemler';
import type { AdimBag, AdimEylemTanimi, KolonIcerigi, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import { kapiKolonlari } from './kapilar';
import { modSatiri } from './muzikIkiye';

type Bul = (id: string) => SayfaAdim | undefined;

const DURUM: Record<SayfaAdim['durum'], KolonSatiri['durum']> = { yapildi: 'ok', bekleniyor: 'uyari', eskimis: 'uyari', sirada: 'eksik' };

/** Hazırlık adımının satırı: "<ad>: <durum>" + (varsa) özet; adım listede yoksa satır yok. */
function adimSatiri(bul: Bul, id: string, git?: string): KolonSatiri[] {
  const a = bul(id);
  if (!a) return [];
  let ozet: string | undefined;
  if (a.durum !== 'eskimis' && (id === 'kimlikler' || id === 'gorsel_kimlik')) ozet = a.ozet;
  if (id === 'gorsel_kurallar' && a.durum === 'sirada' && a.ozet === 'Kurallar belirlendi, onayınızı bekliyor') {
    ozet = a.ad + ' onay bekliyor';
  }
  return [{ id, ozet, etiket: a.ad, deger: `${sayfaDurumEtiketi(a.durum)}${a.ozet ? ` · ${a.ozet}` : ''}`, durum: DURUM[a.durum], adimId: git }];
}

/** Look DNA satırı `uretim-durum.look_dna`'dan; alınamadıysa "bilinmiyor". */
export function lookSatiri(ud: UretimDurum | null): KolonSatiri {
  const l = ud?.look_dna;
  if (!l) return { id: 'look', etiket: 'Look DNA', deger: 'bilinmiyor', durum: 'bilgi' };
  if (!l.var) return { id: 'look', etiket: 'Look DNA', deger: 'Look DNA yok', durum: 'eksik' };
  const ek = l.uyari_sayisi ? ` · ${l.uyari_sayisi} uyarı` : '';
  return { id: 'look', etiket: 'Look DNA', deger: `${l.kilitli ? 'kilitli' : 'kilitli değil'}${ek}`, durum: l.kilitli && !l.uyari_sayisi ? 'ok' : 'uyari' };
}

function filmSatirlari(ps: ProjectState | null): KolonSatiri[] {
  if (!ps) return [];
  const bolge = Array.isArray(ps.territory) ? ps.territory : [];
  return [
    { id: 'baslik', etiket: 'Başlık', deger: ps.title || 'başlık yok', durum: ps.title ? 'ok' : 'eksik' },
    { id: 'bicim', etiket: 'Biçim', deger: [ps.aspect, ps.fps ? `${ps.fps} fps` : null].filter(Boolean).join(' · ') || 'bilinmiyor', durum: 'bilgi' },
    { id: 'bolge', etiket: 'Gösterim bölgesi', deger: bolge.length ? bolge.join(', ') : 'bölge yok', durum: bolge.length ? 'ok' : 'eksik' },
  ];
}

const icerik = (baslik: string, satirlar: KolonSatiri[], bos = 'Bu adımın girdisi henüz okunmadı.'): KolonIcerigi => ({ baslik, satirlar, bos });

/** Sol/sağ satırları adım başına (spec §10.3 satır 1–4). */
function yanlar(adim: Adim13, bul: Bul, ud: UretimDurum | null, ps: ProjectState | null): [KolonIcerigi, KolonIcerigi] {
  switch (adim.id) {
    case 'brief':
      return [icerik('Film', filmSatirlari(ps)), icerik('Senaryo için', [...adimSatiri(bul, 'temel'), ...filmSatirlari(ps).filter((s) => s.id === 'bolge'), modSatiri(ud)])];
    case 'senaryo':
      // Anlatım bu adımın ilk alt sekmesidir (Anlatım → Sinopsis → Senaryo); sol kolon Brief'ten gelenleri gösterir.
      return [icerik('Brief', [...adimSatiri(bul, 'temel', 'temel'), ...filmSatirlari(ps).filter((s) => s.id === 'bolge')]),
        icerik('Look ve Süreklilik için', [...adimSatiri(bul, 'sahneler'), ...adimSatiri(bul, 'senaryo')], 'Bu adımdan henüz çıktı yok.')];
    case 'look':
      return [icerik('Senaryo', [...adimSatiri(bul, 'senaryo', 'senaryo'), ...adimSatiri(bul, 'sahneler', 'sahneler')]),
        icerik('Süreklilik için', [...adimSatiri(bul, 'gorsel_kurallar'), lookSatiri(ud)], 'Bu adımdan henüz çıktı yok.')];
    case 'sureklilik':
      return [icerik('Look', [...adimSatiri(bul, 'gorsel_kurallar', 'gorsel_kurallar'), lookSatiri(ud)]),
        icerik('Storyboard için', [...adimSatiri(bul, 'kimlikler'), ...adimSatiri(bul, 'gorsel_kimlik')], 'Bu adımdan henüz çıktı yok.')];
    default:
      return [icerik('Önceki adımdan', []), icerik('Sonraki adım için', adim.altlar.flatMap((id) => adimSatiri(bul, id)), 'Bu adımdan henüz çıktı yok.')];
  }
}

/** Onay gereken alt adım (senaryo, kurallar `onay: true`); yoksa null. */
export function onayAlti(adim: Adim13, bul: Bul): SayfaAdim | null {
  return adim.altlar.map(bul).find((a): a is SayfaAdim => a !== undefined && onayGerekli(a)) ?? null;
}

function eylem(adim: Adim13, bul: Bul, ileri: AdimBag | null): AdimEylemTanimi {
  const onay = onayAlti(adim, bul);
  return onay && onay.durum !== 'yapildi' ? onayEylemi(ileri) : devamEylemi(ileri);
}

/**
 * Hazırlık adımları (1–4, kapsanmayanlar) ve kapılar için kolonlar: veri `GET /akis-sayfa`, `projectState`, `uretim-durum`.
 * Onay gereken ve onaysız adımda eylem `onay` türü (düğme yazmaz, odağı not alanına taşır), aksi `Devam`.
 */
export function hazirlikKolonlari(adim: Adim13, birlesik: ReadonlyArray<BirlesikAdim>, ud: UretimDurum | null, ps: ProjectState | null, ileri: AdimBag | null): KolonTanimi {
  const bul: Bul = (id) => birlesik.find((b) => b.id === id)?.hazirlik;
  if (adim.kapi) return kapiKolonlari(adim, bul, ud, ileri);
  const [sol, sag] = yanlar(adim, bul, ud, ps);
  return { sol, sag, eylem: eylem(adim, bul, ileri) };
}
