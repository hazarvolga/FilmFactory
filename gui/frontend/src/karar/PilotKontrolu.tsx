import type { JSX } from 'react';
import type { KararKipi, OlayAdi, PilotDurum } from './api';

function KipAnahtari({
  kip,
  gonderiliyor,
  onDegistir,
}: {
  kip: KararKipi;
  gonderiliyor: boolean;
  onDegistir: (yeniKip: KararKipi) => void;
}): JSX.Element {
  return (
    <div className="kip-secici" role="group" aria-label="Karar kipi">
      <button
        type="button"
        className={`btn small${kip === 'otomatik' ? ' main' : ''}`}
        aria-pressed={kip === 'otomatik'}
        disabled={gonderiliyor || kip === 'otomatik'}
        onClick={() => onDegistir('otomatik')}
      >
        Otomatik
      </button>
      <button
        type="button"
        className={`btn small${kip === 'yonetmen' ? ' main' : ''}`}
        aria-pressed={kip === 'yonetmen'}
        disabled={gonderiliyor || kip === 'yonetmen'}
        onClick={() => onDegistir('yonetmen')}
      >
        Yönetmen
      </button>
    </div>
  );
}

export function PilotKontrolu({
  kip,
  durum,
  gonderiliyor,
  onKipDegistir,
  onOlay,
}: {
  kip: KararKipi;
  durum: PilotDurum;
  gonderiliyor: boolean;
  onKipDegistir: (yeniKip: KararKipi) => void;
  onOlay: (ad: OlayAdi) => void;
}): JSX.Element {
  return (
    <div className="pilot-kontrol" role="group" aria-label="Pilot kontrolü">
      <KipAnahtari
        kip={kip}
        gonderiliyor={gonderiliyor}
        onDegistir={onKipDegistir}
      />
      {durum === 'bosta' && (
        <button
          className="btn main small"
          type="button"
          disabled={gonderiliyor}
          onClick={() => onOlay('basla')}
        >
          Pilotu başlat
        </button>
      )}
      {durum === 'calisiyor' && (
        <>
          <button
            className="btn small"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('duraklat')}
          >
            Duraklat
          </button>
          <button
            className="btn small ghost"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('durdur')}
          >
            Durdur
          </button>
        </>
      )}
      {durum === 'duraklatildi' && (
        <>
          <button
            className="btn main small"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('devam')}
          >
            Devam et
          </button>
          <button
            className="btn small ghost"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('durdur')}
          >
            Durdur
          </button>
        </>
      )}
      {durum === 'bekliyor' && (
        <>
          <button
            className="btn main small"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('basla')}
          >
            Yeniden dene
          </button>
          <button
            className="btn small ghost"
            type="button"
            disabled={gonderiliyor}
            onClick={() => onOlay('durdur')}
          >
            Durdur
          </button>
        </>
      )}
      {durum === 'karar_bekliyor' && (
        <button
          className="btn small ghost"
          type="button"
          disabled={gonderiliyor}
          onClick={() => onOlay('durdur')}
        >
          Pilotu durdur
        </button>
      )}
    </div>
  );
}
