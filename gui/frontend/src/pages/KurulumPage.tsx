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
      notify(err instanceof Error ? err.message : 'Tarama calismadi');
    } finally {
      setScanning(false);
    }
  };

  return (
    <div className="page">
      <header className="view-header">
        <div>
          <h1 className="view-title">Kurulum taramasi</h1>
          <p className="view-subtitle">Bu bilgisayarda hangi araclarin hazir oldugunu gosterir. Hicbir sey kurmaz, degistirmez.</p>
        </div>
        <div className="actions-row">
          <button className="btn btn-primary" onClick={scan} disabled={scanning}>
            {scanning ? 'Taraniyor...' : doctor ? 'Yeniden tara' : 'Taramayi baslat'}
          </button>
          <button className="btn" onClick={onDone}>Panoya gec</button>
        </div>
      </header>

      <div className="cards-3">
        <section className="panel">
          <div className="panel-title"><span>Bellek</span></div>
          <p className="big-num">{ram ? `${ram.available_gb.toFixed(1)} / ${ram.total_gb.toFixed(0)} GB bos` : 'olculuyor...'}</p>
          <p className="hint">{ram?.h3_warning || 'Video cekimi icin bellek yeterli gorunuyor.'}</p>
          <p className="hint">Olculmus sureler yalniz 48 GB bellekli makine icin var; digerleri denenmedi.</p>
        </section>
        <section className="panel">
          <div className="panel-title"><span>Yerel model sunucusu</span></div>
          <p className="big-num">{mlx?.online ? `Acik · ${mlx.model_count} model` : 'Kapali'}</p>
          <ul className="plain-list">
            {(mlx?.models || []).map((m) => (
              <li key={m.id} className="mono">{m.id.split('/').pop()} <span className="hint">{m.state}</span></li>
            ))}
          </ul>
        </section>
        <section className="panel">
          <div className="panel-title"><span>GPU</span></div>
          <p className="big-num">{telemetry?.gpu.busy ? 'Mesgul' : 'Uygun'}</p>
          <p className="hint">{telemetry?.gpu.external_process || telemetry?.gpu.active_job_label || 'Su an calisan cekim yok.'}</p>
        </section>
      </div>

      {doctor ? (
        <section className="panel" style={{ marginTop: 16 }}>
          <div className="panel-title">
            <span>Arac listesi</span>
            <span className={`gate-badge ${doctor.ok ? 'pass' : 'flag'}`}>{doctor.ok ? 'Zorunlular hazir' : 'Eksik var'}</span>
          </div>
          <DoctorList doctor={doctor} />
        </section>
      ) : (
        <p className="hint" style={{ marginTop: 16 }}>Tarama, sinema-studyo'nun `doctor` komutunu calistirir (birkac saniye).</p>
      )}
    </div>
  );
}
