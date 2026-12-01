import type { UretimDurum } from '../../../lib/uretimDurum';
import type { AdimDurumu } from './durumTipleri';

interface Props {
  tur: 1 | 2;
  durum: AdimDurumu;
  ud: UretimDurum | null;
  /** `uretim-durum` alınamadıysa nedeni (eski sunucuda uç yok, ağ hatası). */
  udHata: string | null;
}

const BASLIK: Record<1 | 2, string> = { 1: 'KİLİT 1 · Ön prodüksiyon onayı', 2: 'KİLİT 2 · Picture lock' };
const KAYIT: Record<1 | 2, string> = {
  1: 'Kayıt: storyboard onayı (çekim kapısı). Yönetmen Storyboard ekranındaki onayla verir; pilot durak 1 öneri olarak yazabilir.',
  2: 'Kayıt: picture lock (danışma niteliğinde; sunucuda hiçbir işi engellemez). Yalnız yönetmenin notlu tıklamasıyla verilir.',
};

/**
 * Kapının salt okunur durumu (`uretim-durum.kilit_n`). Kilitleme/kaldırma düğmeleri bir sonraki fazdadır; burada
 * yazan hiçbir denetim yok. Durum bilinmiyorsa bunu dürüstçe söyler (asla kilitli göstermez).
 */
export function KapiPaneli({ tur, durum, ud, udHata }: Props) {
  const k = tur === 1 ? ud?.kilit_1 : ud?.kilit_2;
  return (
    <section className="akis-kapi-paneli" aria-label={BASLIK[tur]}>
      <h3>{BASLIK[tur]}</h3>
      <p className={`akis-kapi-durum s13-${durum.durum}`} role="status">
        Durum: <b>{durum.etiket}</b>{durum.neden ? ` · ${durum.neden}` : ''}
      </p>
      {k?.zaman && <p className="akis-not">Zaman: {k.zaman}{k.kaynak === 'otomatik' ? ' (pilot)' : ''}</p>}
      {k?.not && <p className="akis-not">Yönetmenin sözü: {k.not}</p>}
      {!ud && <p className="akis-not">Üretim durumu alınamadı{udHata ? `: ${udHata}` : ''}. Kilit durumu bilinmiyor.</p>}
      <p className="akis-not">{KAYIT[tur]}</p>
      <p className="akis-not">Pilot durak {tur} burada durur.</p>
    </section>
  );
}
