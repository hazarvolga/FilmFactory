import { useState } from 'react';
import { apiFetch } from '../api';
import { DoctorList } from '../components/DoctorList';
import type { DoctorResult, TelemetryData } from '../types';

interface Props {
  telemetry: TelemetryData | null;
  notify: (msg: string) => void;
  onDone: () => void;
}

/** First screen: what this machine has, scanned only when the director asks. */
export function KurulumPage({ telemetry, notify, onDone }: Props) {
  const [doctor, setDoctor] = useState<DoctorResult | null>(null);
  const [scanning, setScanning] = useState(false);
  const ram = telemetry?.ram;
  const mlx = telemetry?.mlx_serve;

  const scan = async () => {
    setScanning(true);
    try {
      setDoctor(await apiFetch<DoctorResult>('/api/system/doctor'));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Tarama çalışmadı');
    } finally {
      setScanning(false);
    }
  };

  return (
    <div className="page">
      <header className="view-header">
        <div>
          <h1 className="view-title">Kurulum taraması</h1>
          <p className="view-subtitle">Bu bilgisayarda hangi araçların hazır olduğunu gösterir. Hiçbir şey kurmaz, değiştirmez.</p>
        </div>
        <div className="actions-row">
          <button className="btn btn-primary" onClick={scan} disabled={scanning}>
            {scanning ? 'Taranıyor...' : doctor ? 'Yeniden tara' : 'Taramayı başlat'}
          </button>
          <button className="btn" onClick={onDone}>Panoya geç</button>
        </div>
      </header>

      <div className="cards-3">
        <section className="panel">
          <div className="panel-title"><span>Bellek</span></div>
          <p className="big-num">{ram ? `${ram.available_gb.toFixed(1)} / ${ram.total_gb.toFixed(0)} GB boş` : 'ölçülüyor...'}</p>
          <p className="hint">{ram?.h3_warning || 'Video çekimi için bellek yeterli görünüyor.'}</p>
          <p className="hint">Ölçülmüş süreler yalnız 48 GB bellekli makine için var; diğerleri denenmedi.</p>
        </section>
        <section className="panel">
          <div className="panel-title"><span>Yerel model sunucusu</span></div>
          <p className="big-num">{mlx?.online ? `Açık · ${mlx.model_count} model` : 'Kapalı'}</p>
          <ul className="plain-list">
            {(mlx?.models || []).map((m) => (
              <li key={m.id} className="mono">{m.id.split('/').pop()} <span className="hint">{m.state}</span></li>
            ))}
          </ul>
        </section>
        <section className="panel">
          <div className="panel-title"><span>GPU</span></div>
          <p className="big-num">{telemetry?.gpu.busy ? 'Meşgul' : 'Uygun'}</p>
          <p className="hint">{telemetry?.gpu.external_process || telemetry?.gpu.active_job_label || 'Şu an çalışan çekim yok.'}</p>
        </section>
      </div>

      {doctor ? (
        <section className="panel" style={{ marginTop: 16 }}>
          <div className="panel-title">
            <span>Araç listesi</span>
            <span className={`gate-badge ${doctor.ok ? 'pass' : 'flag'}`}>{doctor.ok ? 'Zorunlular hazır' : 'Eksik var'}</span>
          </div>
          <DoctorList doctor={doctor} />
        </section>
      ) : (
        <p className="hint" style={{ marginTop: 16 }}>Tarama, sinema-studyo&apos;nun `doctor` komutunu çalıştırır (birkaç saniye).</p>
      )}
    </div>
  );
}
