import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';

interface McpClientItem {
  id: string;
  name: string;
  kind: 'json' | 'toml';
  path: string;
  file_exists: boolean;
  configured: boolean;
}

interface McpStatus {
  server_exists: boolean;
  server_path: string;
  sdk_installed: boolean;
  api_url: string;
  clients: McpClientItem[];
  tools: { name: string; desc: string }[];
  json_snippet: string;
  toml_snippet: string;
}

interface Props {
  notify: (msg: string) => void;
}

export function McpSetupPanel({ notify }: Props) {
  const [status, setStatus] = useState<McpStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [installing, setInstalling] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setErr(null);
    try {
      setStatus(await apiFetch<McpStatus>('/api/system/mcp'));
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : 'MCP durumu okunamadı (sunucu yeniden başlatıldığında aktif olur).');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const handleInstallAll = async () => {
    setInstalling(true);
    try {
      const res = await apiFetch<McpStatus & { updated: string[] }>('/api/system/mcp/install', { method: 'POST' });
      setStatus(res);
      notify(`MCP bağlantısı güncellendi: ${res.updated.join(', ') || 'istemci bulunamadı'}. Uygulamaları yeniden açın.`);
    } catch (e: unknown) {
      notify(e instanceof Error ? e.message : 'MCP kurulumu başarısız');
    } finally {
      setInstalling(false);
    }
  };

  const copyText = async (label: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      notify(`${label} panoya kopyalandı.`);
    } catch {
      notify('Kopyalama desteklenmedi.');
    }
  };

  if (loading && !status) {
    return (
      <section className="panel">
        <p className="hint">MCP sunucu durumu kontrol ediliyor…</p>
      </section>
    );
  }

  if (err && !status) {
    return (
      <section className="panel">
        <div className="panel-title">
          <span>FilmFactory MCP Sunucusu (Claude · Codex · Antigravity)</span>
          <span className="gate-badge flag">Yenileme Bekliyor</span>
        </div>
        <p className="hint">{err}</p>
        <p className="hint" style={{ marginTop: 6 }}>
          Aktif çekim bittikten sonra GUI sunucusunu yeniden başlattığınızda canlı MCP durumu ve tek tıkla kurulum burada aktif olur.
        </p>
      </section>
    );
  }

  if (!status) return null;
  const connectedCount = status.clients.filter((c) => c.configured).length;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
      <section className="panel">
        <div className="panel-title">
          <span>FilmFactory MCP Sunucusu (Claude · Codex · Antigravity)</span>
          <span className={`gate-badge ${status.server_exists && status.sdk_installed ? 'pass' : 'flag'}`}>
            {status.server_exists && status.sdk_installed
              ? `Hazır · ${status.tools.length} araç · ${connectedCount}/${status.clients.length} istemci`
              : 'Eksik bileşen'}
          </span>
        </div>
        <p className="hint" style={{ marginBottom: 12 }}>
          Tüm AI istemcileri aynı yerel FilmFactory sunucusuna (<span className="mono">{status.api_url}</span>) bağlanır;
          Claude, Codex veya Antigravity&apos;den verilen komutlar bu arayüzle canlı senkronize olur.
        </p>

        <div className="actions-row" style={{ marginBottom: 12, flexWrap: 'wrap' }}>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={installing || !status.server_exists}
            onClick={handleInstallAll}
          >
            {installing ? 'Bağlanıyor…' : 'Tüm İstemcilere Otomatik Bağla'}
          </button>
          <button type="button" className="btn btn-sm" disabled={loading} onClick={() => void load()}>
            Durumu Yenile
          </button>
          <button type="button" className="btn btn-sm" onClick={() => void copyText('JSON yapılandırması', status.json_snippet)}>
            JSON Kopyala (Claude / Antigravity)
          </button>
          <button type="button" className="btn btn-sm" onClick={() => void copyText('TOML yapılandırması', status.toml_snippet)}>
            TOML Kopyala (Codex)
          </button>
        </div>

        <div className="kurulum-kpi-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))' }}>
          {status.clients.map((c) => (
            <div key={c.id} className="panel" style={{ padding: 10 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                <strong>{c.name}</strong>
                <span className={`gate-badge ${c.configured ? 'pass' : 'flag'}`}>
                  {c.configured ? 'Bağlı' : 'Bağlı değil'}
                </span>
              </div>
              <div className="hint mono" style={{ fontSize: 11, marginTop: 6, wordBreak: 'break-all' }}>
                {c.path}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="panel">
        <div className="panel-title">
          <span>Açık MCP Araçları ({status.tools.length})</span>
          <span className="hint mono">stdio · mcp/filmfactory_mcp.py</span>
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 8 }}>
          {status.tools.map((t) => (
            <div
              key={t.name}
              data-yuvarlak-yok
              style={{
                padding: '6px 9px',
                borderRadius: 7,
                border: '1px solid var(--border-subtle)',
                background: 'rgba(255,255,255,0.02)',
                fontSize: 12,
              }}
            >
              <div className="mono" style={{ color: '#fcd34d', fontWeight: 600 }}>{t.name}</div>
              <div className="hint" style={{ fontSize: 11.5, marginTop: 2 }}>{t.desc}</div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
