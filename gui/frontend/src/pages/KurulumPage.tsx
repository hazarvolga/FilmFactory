import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';
import { CloudApisPanel } from '../components/CloudApisPanel';
import { DoctorList } from '../components/DoctorList';
import { McpSetupPanel } from '../components/McpSetupPanel';
import { ModelsCard } from '../components/ModelsCard';
import { mlxUnloadGosterim, type MlxUnloadGosterim, type MlxUnloadSonuc } from '../lib/mlxUnload';
import type { DoctorResult, TelemetryData } from '../types';
import { Select } from '../components/ui/Select';
import type { Tema } from '../lib/tema';
import { onTablistKeyDown, rovingTabIndex } from '../lib/tabKeys';

interface Props {
  telemetry: TelemetryData | null;
  notify: (msg: string) => void;
  onDone: () => void;
  /** Arayüz teması anahtarı; verilmezse anahtar gösterilmez. */
  tema?: Tema;
  onTema?: (t: Tema) => void;
}

interface QualityPolicy {
  prova_katman: 'taslak' | 'orta' | 'kilit';
  prova_adim: 4 | 6 | 8;
  final_katman: 'orta' | 'kilit';
  final_adim: 6 | 8;
}

const DEFAULT_POLICY: QualityPolicy = {
  prova_katman: 'kilit',
  prova_adim: 8,
  final_katman: 'kilit',
  final_adim: 8,
};

/** Operational Studio Control & Setup Dashboard (F-pattern layout). */
export function KurulumPage({ telemetry, notify, onDone, tema, onTema }: Props) {
  const [doctor, setDoctor] = useState<DoctorResult | null>(null);
  const [scanning, setScanning] = useState(false);
  const [lastScan, setLastScan] = useState<string>('');
  const [mlxBusy, setMlxBusy] = useState(false);
  const [policy, setPolicy] = useState<QualityPolicy>(DEFAULT_POLICY);
  const [policySaving, setPolicySaving] = useState(false);
  const [tab, setTab] = useState<'cloud' | 'models' | 'mcp' | 'doctor'>('cloud');

  const ram = telemetry?.ram;
  const mlx = telemetry?.mlx_serve;

  const scan = useCallback(async () => {
    setScanning(true);
    try {
      setDoctor(await apiFetch<DoctorResult>('/api/system/doctor'));
      setLastScan(new Date().toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit', second: '2-digit' }));
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Tarama çalışmadı');
    } finally {
      setScanning(false);
    }
  }, [notify]);

  useEffect(() => {
    scan();
    apiFetch<QualityPolicy>('/api/system/quality-policy').then(setPolicy).catch(() => undefined);
  }, [scan]);

  const launchMlx = async () => {
    setMlxBusy(true);
    try {
      await apiFetch('/api/system/mlx/launch', { method: 'POST' });
      notify('MLX-Serve açılıyor... birkaç saniye içinde çevrimiçi görünür.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'MLX-Serve açılamadı');
    } finally {
      setMlxBusy(false);
    }
  };

  const [unloadSonuc, setUnloadSonuc] = useState<MlxUnloadGosterim | null>(null);

  const unloadMlx = async () => {
    setMlxBusy(true);
    try {
      const res = await apiFetch<MlxUnloadSonuc>('/api/system/mlx/unload', { method: 'POST' });
      const g = mlxUnloadGosterim(res ?? {});
      setUnloadSonuc(g);
      notify(g.ipucu ? `${g.mesaj} ${g.ipucu}` : g.mesaj);
    } catch (err: unknown) {
      setUnloadSonuc(null);
      notify(err instanceof Error ? err.message : 'Bellek boşaltılamadı');
    } finally {
      setMlxBusy(false);
    }
  };

  const updatePolicy = async (patch: Partial<QualityPolicy>) => {
    const next: QualityPolicy = { ...policy, ...patch };
    if (next.prova_katman !== 'taslak' && next.prova_adim === 4) next.prova_adim = 6;
    setPolicy(next);
    setPolicySaving(true);
    try {
      const saved = await apiFetch<QualityPolicy>('/api/system/quality-policy', {
        method: 'PUT',
        body: JSON.stringify(next),
      });
      setPolicy(saved);
      notify(`Çekim netlik politikası kaydedildi (Prova: ${saved.prova_katman}, Final: ${saved.final_katman}).`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Politika kaydedilemedi');
    } finally {
      setPolicySaving(false);
    }
  };

  const freePct = ram && ram.total_gb > 0 ? Math.min(100, Math.round((ram.available_gb / ram.total_gb) * 100)) : 0;
  const ramSafe = ram ? ram.available_gb >= 20 : true;

  const insightTitle = doctor && !doctor.ok
    ? 'Eksik zorunlu araç var — aşağıdan inceleyin'
    : !mlx?.online
      ? 'Yerel çekim hazır · MLX-Serve şu an kapalı'
      : 'Stüdyo çekime ve üretime tamamen hazır';

  return (
    <div className="page">
      <header className="view-header">
        <div>
          <h1 className="view-title">{insightTitle}</h1>
          <p className="view-subtitle">
            Makine sağlığı, yerel/bulut AI motorları ve tüm projelere uygulanan otomatik netlik politikası.
            {lastScan && <> · Son tarama: <span className="mono">{lastScan}</span></>}
          </p>
        </div>
        <div className="actions-row">
          {tema && onTema && (
            <div className="actions-row" role="group" aria-label="Arayüz teması">
              <span className="muted">Arayüz teması:</span>
              <button className={`btn${tema === 'yeni' ? ' btn-primary' : ''}`} aria-pressed={tema === 'yeni'}
                onClick={() => onTema('yeni')}>Yeni</button>
              <button className={`btn${tema === 'eski' ? ' btn-primary' : ''}`} aria-pressed={tema === 'eski'}
                onClick={() => onTema('eski')}>Eski</button>
            </div>
          )}
          <button className="btn btn-primary" onClick={scan} disabled={scanning}>
            {scanning ? 'Taranıyor...' : 'Yeniden tara'}
          </button>
          <button className="btn" onClick={onDone}>Panoya geç</button>
        </div>
      </header>

      {/* Level 1: 4 Headline Operational KPIs */}
      <div className="cards-4">
        <section className="panel kpi-card">
          <div className="panel-title">
            <span>Bellek &amp; Metal Kapısı</span>
            <span className={`gate-badge ${ramSafe ? 'pass' : 'flag'}`}>{ramSafe ? 'H3 Güvenli' : 'Düşük'}</span>
          </div>
          <p className="big-num">{ram ? `${ram.available_gb.toFixed(1)} / ${ram.total_gb.toFixed(0)} GB` : 'ölçülüyor...'}</p>
          <div className="ram-meter" aria-hidden="true">
            <div className={`ram-meter-fill ${ramSafe ? 'ok' : 'warn'}`} style={{ width: `${freePct}%` }} />
          </div>
          <p className="hint">{ram?.h3_warning || 'Boşta Metal önbellek eşiği 20 GB; H3 çekimi için hazır.'}</p>
          {mlx?.online && (
            <div className="actions-row" style={{ marginTop: 8 }}>
              <button className="btn btn-sm" disabled={mlxBusy} onClick={unloadMlx}>
                {mlxBusy ? 'Boşaltılıyor...' : 'RAM / Modelleri Boşalt'}
              </button>
            </div>
          )}
          {unloadSonuc && (
            <div data-testid="unload-sonuc" style={{ marginTop: 8 }}>
              <p className="hint" role="status">{unloadSonuc.mesaj}</p>
              {unloadSonuc.ipucu && <div className="banner-warn" role="status" data-testid="unload-ipucu"><span>{unloadSonuc.ipucu}</span></div>}
            </div>
          )}
        </section>

        <section className="panel kpi-card">
          <div className="panel-title">
            <span>Yerel Model Sunucusu</span>
            <span className={`gate-badge ${mlx?.online ? 'pass' : 'wait'}`}>{mlx?.online ? 'Çevrimiçi' : 'Kapalı'}</span>
          </div>
          <p className="big-num">{mlx?.online ? `Açık · ${mlx.model_count} model` : 'Kapalı'}</p>
          {mlx?.online ? (
            <ul className="plain-list" style={{ marginTop: 4 }}>
              {(mlx.models || []).length ? (
                mlx.models.map((m) => (
                  <li key={m.id} className="mono">{m.id.split('/').pop()} <span className="hint">{m.state}</span></li>
                ))
              ) : (
                <li className="hint">0 model yüklü (H3 için ideal boş bellek).</li>
              )}
            </ul>
          ) : (
            <>
              <p className="hint">Hikâye, FLUX görsel ve müzik üretimi için MLX-Serve gerekir.</p>
              <div className="actions-row" style={{ marginTop: 8 }}>
                <button className="btn btn-primary btn-sm" disabled={mlxBusy} onClick={launchMlx}>
                  {mlxBusy ? 'Açılıyor...' : "MLX-Serve'i Aç"}
                </button>
              </div>
            </>
          )}
        </section>

        <section className="panel kpi-card">
          <div className="panel-title">
            <span>GPU &amp; Aktif İş</span>
            <span className={`gate-badge ${telemetry?.gpu.busy ? 'wait' : 'pass'}`}>
              {telemetry?.gpu.busy ? 'Meşgul' : 'Uygun'}
            </span>
          </div>
          <p className="big-num">{telemetry?.gpu.busy ? 'Çalışıyor' : 'Uygun'}</p>
          <p className="hint">{telemetry?.gpu.external_process || telemetry?.gpu.active_job_label || 'Şu an çalışan çekim veya render yok.'}</p>
        </section>

        <section className="panel kpi-card">
          <div className="panel-title">
            <span>Otomatik Netlik Politikası</span>
            <span className="gate-badge pass">{policySaving ? 'Kaydediliyor' : 'Aktif'}</span>
          </div>
          <div className="policy-grid">
            <label className="policy-row">
              <span>Prova (Durak 2)</span>
              <Select
                className="input-field"
                aria-label="Prova çekim katmanı"
                value={policy.prova_katman}
                onChange={(v) => updatePolicy({ prova_katman: v as QualityPolicy['prova_katman'] })}
              >
                <option value="orta">Orta · 960×544 (6 adım)</option>
                <option value="kilit">Kilit · 1344×768 (yüksek)</option>
                <option value="taslak">Taslak · 640×384 (hızlı)</option>
              </Select>
            </label>
            <label className="policy-row">
              <span>Final Master</span>
              <Select
                className="input-field"
                aria-label="Final çekim katmanı"
                value={`${policy.final_katman}:${policy.final_adim}`}
                onChange={(v) => {
                  const [k, a] = v.split(':');
                  updatePolicy({ final_katman: k as 'orta' | 'kilit', final_adim: Number(a) as 6 | 8 });
                }}
              >
                <option value="kilit:8">Kilit · 1344×768 (8 adım)</option>
                <option value="kilit:6">Kilit · 1344×768 (6 adım)</option>
                <option value="orta:6">Orta · 960×544 (6 adım)</option>
              </Select>
            </label>
          </div>
          <p className="hint" style={{ marginTop: 6 }}>Tüm yeni projelerde otomatik seçili gelir.</p>
        </section>
      </div>

      {/* Compact Tab Navigation — keeps the whole control center inside one viewport */}
      <div className="kurulum-tabs" role="tablist" aria-label="Kurulum bölümleri" onKeyDown={onTablistKeyDown}>
        <button
          role="tab"
          aria-selected={tab === 'cloud'}
          tabIndex={rovingTabIndex(tab === 'cloud', true, false)}
          className={`tab-btn ${tab === 'cloud' ? 'active' : ''}`}
          onClick={() => setTab('cloud')}
        >
          Bulut API&apos;ler
        </button>
        <button
          role="tab"
          aria-selected={tab === 'models'}
          tabIndex={rovingTabIndex(tab === 'models', true, false)}
          className={`tab-btn ${tab === 'models' ? 'active' : ''}`}
          onClick={() => setTab('models')}
        >
          Yerel Modeller
        </button>
        <button
          role="tab"
          aria-selected={tab === 'mcp'}
          tabIndex={rovingTabIndex(tab === 'mcp', true, false)}
          className={`tab-btn ${tab === 'mcp' ? 'active' : ''}`}
          onClick={() => setTab('mcp')}
        >
          MCP &amp; Ajanlar
        </button>
        <button
          role="tab"
          aria-selected={tab === 'doctor'}
          tabIndex={rovingTabIndex(tab === 'doctor', true, false)}
          className={`tab-btn ${tab === 'doctor' ? 'active' : ''}`}
          onClick={() => setTab('doctor')}
        >
          Araç Taraması
          {doctor && (
            <span className={`tab-dot ${doctor.ok ? 'ok' : 'err'}`} aria-hidden="true" />
          )}
        </button>
      </div>

      <div className="kurulum-tab-body">
        {tab === 'cloud' && <CloudApisPanel notify={notify} />}
        {tab === 'models' && <ModelsCard notify={notify} />}
        {tab === 'mcp' && <McpSetupPanel notify={notify} />}
        {tab === 'doctor' && (
          <section className="panel">
            <div className="panel-title">
              <span>Araç &amp; Altyapı Taraması</span>
              <span className={`gate-badge ${doctor?.ok ? 'pass' : 'flag'}`}>
                {scanning ? 'Taranıyor...' : doctor?.ok ? 'Zorunlular hazır' : 'Eksik var'}
              </span>
            </div>
            {doctor ? (
              <DoctorList doctor={doctor} />
            ) : (
              <p className="hint">sinema-studyo `doctor` taraması çalıştırılıyor...</p>
            )}
          </section>
        )}
      </div>
    </div>
  );
}
