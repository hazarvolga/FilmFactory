import type { UretimDurum as UdYaniti } from '../../../lib/uretimDurum';
import type { UretimDurum } from '../adimModeli';
import { durumYap, type AdimDurumu } from './durumTipleri';

/** Kendi eskimişlik sinyali olmayan adımlar (R6). */
const IZLENMEYEN = new Set(['animatik', 'cekim', 'dailies', 'kurgu', 'master']);

const pozitif = (n: number | null | undefined): boolean => typeof n === 'number' && n > 0;

/**
 * Gerçek kısmi çıktı sinyali (spec §12). Durak modelinin SIRADAKI'si (storyboard s4, çekim s5, kurgu s6) tek başına
 * öneri sayılmaz: yalnız sayı sinyali. Dailies/besteci/ses SIRADAKI'si gerçek çıktı demektir (take, cue, miks planı).
 */
function kismiCikti(id: string, g: UretimDurum, ud: UdYaniti | null): boolean {
  switch (id) {
    case 'storyboard': return pozitif(ud?.tahta_sayisi);
    case 'cekim': return pozitif(ud?.take_sayisi);
    case 'kurgu': return pozitif(ud?.klip_sayisi);
    case 'dailies': case 'skor': case 'ses': return g === 'siradaki';
    default: return false;
  }
}

/** Kendi eskimişlik sinyali (spec §5.6); yoksa null. */
function eskime(id: string, ud: UdYaniti | null): string | null {
  const liste = (x: string[] | null | undefined) => (Array.isArray(x) ? x : []);
  if (id === 'storyboard' && liste(ud?.niyet_bayat).length) return `niyeti bayat planlar: ${liste(ud?.niyet_bayat).join(', ')}`;
  if (id === 'skor' && liste(ud?.tema_bayat).length) return `tema onayı bayat: ${liste(ud?.tema_bayat).join(', ')}`;
  if (id === 'ses' && ud?.miks === 'bayat') return 'miks bayat: kurgu sonradan değişti';
  if (id === 'teslim' && ud?.lisans === 'eski') return 'lisans raporu kurgudan eski';
  return null;
}

/** Animatik: animatik dosyası → tamam; yalnız maketli cue → öneri; aksi boş (ud yoksa "bilinmiyor"). */
function animatikDurumu(ud: UdYaniti | null): AdimDurumu {
  if (pozitif(ud?.animatik_sayisi)) return durumYap('onayli', 'tamam', null, true);
  if (pozitif(ud?.maketli_cue_sayisi)) return durumYap('oneri', 'öneri', null, true);
  return durumYap('bos', ud ? 'boş' : 'bilinmiyor', null, true);
}

/** Üretim adımının beş durumu: `gui_stages` (birleşik `uretim.durum`) + `uretim-durum` sinyalleri. */
export function uretimSinyali(id: string, g: UretimDurum, ud: UdYaniti | null): AdimDurumu {
  if (id === 'animatik') return animatikDurumu(ud);
  const izl = IZLENMEYEN.has(id);
  const neden = eskime(id, ud);
  const cikti = g === 'tamam' || kismiCikti(id, g, ud);
  if (neden && cikti) return durumYap('eskimis', 'eskimiş', neden, izl);
  if (g === 'tamam') return durumYap('onayli', 'tamam', null, izl);
  if (g === 'atlandi') return durumYap('bos', 'atlandı', null, izl);
  if (cikti) return durumYap('oneri', 'öneri', null, izl);
  return durumYap('bos', g === 'bilinmiyor' ? 'bilinmiyor' : 'boş', null, izl);
}
