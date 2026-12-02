import { sayfaDurumEtiketi, type SayfaAdim } from '../../lib/akisSayfa';
import { profilBul } from '../../lib/lookDna';
import { adim13Etiketi, altAciklamasi, altEtiketi } from './onUcAdim/adim13';
import type { MuzikModu } from '../../lib/uretimDurum';
import { BOLGE_ALTI, LOOK_ALTLARI, MUZIK_ALTI, SEKANS_ALTI } from './onUcAdim/adres13';
import { MOD_ADI } from './ucKolon/tanimlar/muzikIkiye';
import { BaslikKilit } from './BaslikKilit';
import { useBaslikYuvasi } from './baslikYuvasi';
import type { AdimDurumu } from './onUcAdim/durumTipleri';
import type { CozulmusSecim } from './useAdimSecimi';

interface Props {
  secim: CozulmusSecim;
  durum: AdimDurumu | null;
  simdiMi: boolean;
  simdi: SayfaAdim | null;
  onKilitAc: (neden: string) => Promise<void>;
  onYenile: () => void;
  /** Sekanslar sekmesinin (kendi sunucu adımı yok) durumu: Senaryo alt adımının durumu. */
  sekansKaynak?: SayfaAdim | null;
  /** "Müzik sırası" sekmesinin durumu: seçili mod; uretim-durum okunamadıysa null ("bilinmiyor"). */
  muzikModu?: MuzikModu | null;
  /** Look DNA'da seçili görsel anlatı profili kimliği (`yonetmen_dili.referans_etiket`). */
  lookProfil?: string | null;
}

const BUYUK = (s: string) => (s ? s.charAt(0).toLocaleUpperCase('tr') + s.slice(1) : s);

/** Konum: "adım N/12"; kapıda "kapı"; numarasız (kapsanmayan) adımda yok. */
function konum(s: CozulmusSecim): string | null {
  if (s.adim.kapi) return 'kapı';
  return s.adim.no !== null ? `adım ${s.adim.no}/12` : null;
}

/**
 * Şeridin altında tek satır: "<N Ad>[ · <alt sekme>]" · önceki/sonraki adım özetleri · "<durum> · adım N/13"
 * (açıklama adın ipucudur). Hazırlık alt sekmesinde durum
 * sunucunun adım durumudur ("Şimdi", "Sırada"…), üretimde `gui_stages` etiketi, kapıda beş durumun etiketi.
 */
export function BaslikSatiri({ secim, durum, simdiMi, simdi, onKilitAc, onYenile, sekansKaynak = null, muzikModu = null, lookProfil = null }: Props) {
  const kapi = secim.adim.kapi;
  const h = kapi ? undefined : secim.alt === SEKANS_ALTI ? sekansKaynak ?? undefined : secim.birlesik?.hazirlik;
  const u = secim.birlesik?.uretim;
  const muzik = secim.alt === MUZIK_ALTI;
  const lookAlt = LOOK_ALTLARI.find((l) => l.id === secim.alt);
  const altAd = secim.alt === BOLGE_ALTI ? 'Bölge ve lisans' : muzik ? 'Müzik sırası' : secim.alt === SEKANS_ALTI ? 'Sekanslar'
    : lookAlt ? lookAlt.ad
    : h && secim.birlesik?.ad !== secim.adim.ad && secim.birlesik ? altEtiketi(secim.birlesik.id, secim.birlesik.ad) : null;
  const etiket = muzik ? (muzikModu ? MOD_ADI[muzikModu] : 'bilinmiyor')
    : h ? (simdiMi ? 'Şimdi' : sayfaDurumEtiketi(h.durum)) : u ? u.etiket : BUYUK(durum?.etiket ?? '');
  const sinif = h ? `d-${h.durum}` : u ? `u-${u.durum}` : `s13-${durum?.durum ?? 'bos'}`;
  const metin = [etiket, konum(secim)].filter(Boolean).join(' · ');
  const sureklilik = secim.adim.id === 'sureklilik';
  const aciklama = secim.alt === 'kimlikler'
    ? 'Senaryo yalnız kayıtlı kimlikleri kullanır.'
    : muzik ? 'Müziğin üretimdeki yeri: çekimden önce tema ve tempo (Music-First) ya da kesimden sonra skor (Picture-First).'
    : secim.alt === SEKANS_ALTI ? 'Sahneler perdeye göre sekanslara ayrılır; yalnız gösterim, veri yazmaz.'
    : altAciklamasi(secim.alt) ?? (h ? h.aciklama : u ? u.ozet : durum?.neden ?? '');
  const yuva = useBaslikYuvasi();
  const gorselProfil = secim.adim.id === 'senaryo' ? profilBul(lookProfil) : null;
  return (
    <section className="akis-baslik" data-testid="akis-baslik" aria-live="polite">
      {/* Açıklama satırda yer kaplamaz: adın ipucu, ekran okuyucuya ise görünmez metin olarak verilir. */}
      <h2 className="akis-baslik-ad"><span title={aciklama || undefined}>{adim13Etiketi(secim.adim)}{!sureklilik && altAd && <span className="akis-baslik-alt"> · {altAd}</span>}</span></h2>
      {gorselProfil && (
        <span className="cast-chip" title={gorselProfil.ozet} data-testid="baslik-gorsel-dil">
          Görsel dil: {gorselProfil.ad}
        </span>
      )}
      <p className="akis-baslik-aciklama sr-only">{aciklama}</p>
      {/* Önceki/sonraki adım özetleri (UcKolon daraltma düğmeleri) buraya çizilir: başlık tek satır. */}
      <div className="akis-baslik-yanlar" ref={yuva?.setYuva} />
      {!u && secim.birlesik?.hazirlik?.durum === 'sirada' && (
        <BaslikKilit key={secim.birlesik.hazirlik.id} adim={secim.birlesik.hazirlik} simdi={simdi} kapida={Boolean(kapi)} onKilitAc={onKilitAc} onYenile={onYenile} />
      )}
      <p className={`akis-baslik-durum ${sinif}`}>{metin}</p>
      {/* Üretim adımının etiketi `gui_stages`tendir; kilitten ya da kendi sinyalinden eskimişlik ayrıca yazılır. */}
      {u && durum?.durum === 'eskimis' && (
        <p className="akis-baslik-eskimis" title={durum.neden ?? undefined}><span aria-hidden="true">▲ </span>Eskimiş{durum.neden ? `: ${durum.neden}` : ''}</p>
      )}
    </section>
  );
}
