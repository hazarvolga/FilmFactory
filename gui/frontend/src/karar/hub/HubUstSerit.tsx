import type { JSX } from 'react';
import type { PilotDurum } from '../api';
import type { EkranDurumu } from '../ekranlar';
import { EkranSeridi } from '../EkranSeridi';
import { TelemetriBandi } from '../TelemetriBandi';
import { Rozet, type RozetDurum } from './Rozet';
import { UstGezinme, type StudyoSayfa } from './UstGezinme';

const PILOT_ROZET: Record<PilotDurum, { durum: RozetDurum; metin: string }> = {
  calisiyor: { durum: 'secili', metin: 'Çalışıyor' },
  duraklatildi: { durum: 'bekliyor', metin: 'Duraklatıldı' },
  karar_bekliyor: { durum: 'bekliyor', metin: 'Karar bekliyor' },
  hata: { durum: 'hata', metin: 'Hata' },
  bitti: { durum: 'hazir', metin: 'Bitti' },
  bosta: { durum: 'bekliyor', metin: 'Boşta' },
};

export function HubUstSerit({
  slug,
  aktifSayfa,
  ozetAcik,
  ekranlar,
  gozdeki,
  serbestGezinme,
  pilotDurum,
  isSayisi,
  durumNotu,
  onSayfaSec,
  onOzetAc,
  onEkranSec,
  onIsKuyrugu,
}: {
  slug: string;
  aktifSayfa: StudyoSayfa;
  ozetAcik: boolean;
  ekranlar: EkranDurumu[];
  gozdeki: number | null;
  serbestGezinme: boolean;
  pilotDurum: PilotDurum | null;
  isSayisi: number | null;
  durumNotu?: string;
  onSayfaSec: (sayfa: StudyoSayfa) => void;
  onOzetAc: () => void;
  onEkranSec: (no: number) => void;
  onIsKuyrugu: () => void;
}): JSX.Element {
  const rozet = pilotDurum ? PILOT_ROZET[pilotDurum] : null;
  return (
    <header>
      <div className="wrap">
        <div className="top">
          <div className="l">
            <span className="hub-baslik">Cinema Studio Hub</span>
            <UstGezinme aktifSayfa={aktifSayfa} filmAcik onSayfaSec={onSayfaSec} />
            <span className="ayrac" aria-hidden="true">/</span>
            <strong>{slug}</strong>
          </div>
          <TelemetriBandi />
          <div className="row">
            {rozet ? (
              <span aria-label="Pilot durumu">
                <Rozet durum={rozet.durum}>{rozet.metin}</Rozet>
              </span>
            ) : null}
            {isSayisi !== null ? (
              <button type="button" className="btn small" onClick={onIsKuyrugu}>
                {`${isSayisi} iş sırada`}
              </button>
            ) : null}
          </div>
        </div>
        <div className="hub-serit">
          <button
            type="button"
            className={`hub-ozet-dugme${ozetAcik ? ' on' : ''}`}
            aria-current={ozetAcik ? 'page' : undefined}
            onClick={onOzetAc}
          >
            Proje özeti
          </button>
          <EkranSeridi
            ekranlar={ekranlar}
            gozdeki={gozdeki}
            serbestGezinme={serbestGezinme}
            onSec={onEkranSec}
          />
        </div>
        {durumNotu ? <div className="bar-note">{durumNotu}</div> : null}
      </div>
    </header>
  );
}
