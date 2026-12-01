import type { ReactNode } from 'react';
import type { ProjectState, TelemetryData } from '../../types';
import type { AdresYaz } from './useAdres';
import type { PilotGit } from './usePilotGezinme';

export interface AkisSayfaProps {
  slug: string;
  /** Rotanın aşama parçası; açılışta ve geri/ileri ile seçilecek adımı belirler (şema: `adresHedefi.ts`). */
  adres?: string;
  /** Seçim değişince adresi yazar (FilmWorkspace rotayı günceller); verilmezse adres hiç değişmez. */
  onAdres?: AdresYaz;
  notify?: (msg: string) => void;
  onPilotChanged?: () => void;
  onSaved?: () => void;
  /** Çalışma alanı sürümü; canlı yenileme bunu artırmaz. */
  refreshTick?: number;
  onKirli?: (kirli: boolean) => void;
  /** Onay başarıyla kaydedilince de çağrılır (yönlendirmeden bağımsız bildirim). */
  onEylemBitti?: () => void;
  /** Arka planda iş (pilot, model) çalışıyorsa sayfa 5 sn'de bir yeniden okunur. */
  isCalisiyor?: boolean;
  /** Üretim adımları: durumlar (`gui_stages`) ve gömülü ekranların prop'ları (FilmWorkspace'ten). */
  projectState?: ProjectState | null;
  telemetry?: TelemetryData | null;
  onJobStarted?: (jobId: string) => void;
  /** Üst çubuk: durum dosyasını yeniden tara (FilmWorkspace `refreshDurum`); yoksa "Yenile" çıkmaz. */
  onDurumYenile?: () => void | Promise<void>;
  durumYenileniyor?: boolean;
  /**
   * Proje durumunu salt okunur yeniden okur (FilmWorkspace `loadState`: GET state; alt süreç, bildirim, tik yok).
   * Kilit kapısı başarılı yazımdan sonra çağırır; `gui_stages` okumada canlı hesaplanır (onaylar.json dahil).
   */
  onDurumOku?: () => void | Promise<void>;
  /** Üst çubuk: film klasörünü Finder'da aç (FilmWorkspace `revealRoot`); yoksa düğme çıkmaz. */
  onFinderAc?: () => void;
  /** Otomatik pilot çubuğu: göster/gizle tercihi (FilmWorkspace sahibi) ve çubuğu üreten render-prop (gezinme işleyicisini sayfa verir). */
  pilotGoster?: boolean;
  onPilotGosterDegis?: () => void;
  pilot?: (onNavigate: PilotGit) => ReactNode;
}
