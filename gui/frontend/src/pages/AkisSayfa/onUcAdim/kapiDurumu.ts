import type { UretimDurum } from '../../../lib/uretimDurum';
import { durumYap, type AdimDurumu } from './durumTipleri';

const BAYAT: Record<1 | 2, string> = {
  1: 'tahta onaydan sonra değişti',
  2: 'kesim kilitten sonra değişti',
};

/** KİLİT 1/2 durumu `uretim-durum.kilit_n`'den; sinyal yoksa "bilinmiyor" (asla kilitli değil). */
export function kapiDurumu(n: 1 | 2, ud: UretimDurum | null): AdimDurumu {
  const k = n === 1 ? ud?.kilit_1 : ud?.kilit_2;
  if (!k || typeof k !== 'object') return durumYap('bos', 'bilinmiyor', ud ? 'kilit kaydı okunamadı' : 'üretim durumu alınamadı');
  switch (k.durum) {
    case 'ok': return durumYap('kilitli', 'kilitli');
    case 'otomatik': return durumYap('oneri', 'pilot önerisi', 'pilot ön-onayladı; yönetmen onayı bekleniyor');
    case 'bayat': return durumYap('eskimis', 'eskimiş', BAYAT[n]);
    case 'kaldirildi': return durumYap('eskimis', 'eskimiş', `kilit kaldırıldı${k.zaman ? `, ${k.zaman}` : ''}`);
    case 'yok': return durumYap('bos', 'boş');
    default: return durumYap('bos', 'bilinmiyor', 'tanınmayan kilit durumu');
  }
}
