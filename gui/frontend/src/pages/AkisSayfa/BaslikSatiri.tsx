import { sayfaDurumEtiketi } from '../../lib/akisSayfa';
import { adim13Etiketi } from './onUcAdim/adim13';
import { BOLGE_ALTI } from './onUcAdim/adres13';
import type { AdimDurumu } from './onUcAdim/durumTipleri';
import type { CozulmusSecim } from './useAdimSecimi';

interface Props {
  secim: CozulmusSecim;
  durum: AdimDurumu | null;
  simdiMi: boolean;
}

const BUYUK = (s: string) => (s ? s.charAt(0).toLocaleUpperCase('tr') + s.slice(1) : s);

/** Konum: "adım N/13"; kapıda "kapı"; numarasız (kapsanmayan) adımda yok. */
function konum(s: CozulmusSecim): string | null {
  if (s.adim.kapi) return 'kapı';
  return s.adim.no !== null ? `adım ${s.adim.no}/13` : null;
}

/**
 * Şeridin altında tek satır: "<N Ad>[ · <alt sekme>]" · açıklama · "<durum> · adım N/13". Hazırlık alt sekmesinde durum
 * sunucunun adım durumudur ("Şimdi", "Sırada"…), üretimde `gui_stages` etiketi, kapıda beş durumun etiketi.
 */
export function BaslikSatiri({ secim, durum, simdiMi }: Props) {
  const kapi = secim.adim.kapi;
  const h = kapi ? undefined : secim.birlesik?.hazirlik;
  const u = secim.birlesik?.uretim;
  const altAd = secim.alt === BOLGE_ALTI ? 'Bölge ve lisans' : h && secim.birlesik?.ad !== secim.adim.ad ? secim.birlesik?.ad ?? null : null;
  const etiket = h ? (simdiMi ? 'Şimdi' : sayfaDurumEtiketi(h.durum)) : u ? u.etiket : BUYUK(durum?.etiket ?? '');
  const sinif = h ? `d-${h.durum}` : u ? `u-${u.durum}` : `s13-${durum?.durum ?? 'bos'}`;
  const metin = [etiket, konum(secim)].filter(Boolean).join(' · ');
  return (
    <section className="akis-baslik" data-testid="akis-baslik" aria-live="polite">
      <h2 className="akis-baslik-ad">{adim13Etiketi(secim.adim)}{altAd && <span className="akis-baslik-alt"> · {altAd}</span>}</h2>
      <p className="akis-baslik-aciklama">{h ? h.aciklama : u ? u.ozet : durum?.neden ?? ''}</p>
      <p className={`akis-baslik-durum ${sinif}`}>{metin}</p>
      {/* Üretim adımının etiketi `gui_stages`tendir; kilitten ya da kendi sinyalinden eskimişlik ayrıca yazılır. */}
      {u && durum?.durum === 'eskimis' && (
        <p className="akis-baslik-eskimis"><span aria-hidden="true">▲ </span>Eskimiş{durum.neden ? `: ${durum.neden}` : ''}</p>
      )}
    </section>
  );
}
