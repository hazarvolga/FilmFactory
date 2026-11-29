import { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../api';

export interface CloudProvider {
  id: string;
  name: string;
  role: string;
  env_var: string;
  docs_url: string;
  pricing_hint: string;
  auth_type: 'api_key' | 'cli_oauth';
  configured: boolean;
  source: 'saved' | 'env' | 'cli' | 'none';
  masked_key: string;
}

interface CloudListRes {
  providers: CloudProvider[];
  store_path: string;
}

export function CloudApisPanel({ notify }: { notify: (msg: string) => void }) {
  const [providers, setProviders] = useState<CloudProvider[]>([]);
  const [storePath, setStorePath] = useState('~/.filmfactory/cloud_apis.json');
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [testNote, setTestNote] = useState<Record<string, { ok: boolean; msg: string }>>({});

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<CloudListRes>('/api/system/cloud-apis');
      setProviders(res.providers || []);
      if (res.store_path) setStorePath(res.store_path);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Bulut API listesi yüklenemedi');
    }
  }, [notify]);

  useEffect(() => { load(); }, [load]);

  const saveKey = async (id: string) => {
    const val = (drafts[id] || '').trim();
    if (val.length < 8) {
      notify('Geçerli bir API anahtarı girin (en az 8 karakter).');
      return;
    }
    setBusyId(id);
    try {
      const res = await apiFetch<{ providers: CloudProvider[] }>(`/api/system/cloud-apis/${id}`, {
        method: 'PUT',
        body: JSON.stringify({ api_key: val }),
      });
      setProviders(res.providers || []);
      setDrafts((d) => ({ ...d, [id]: '' }));
      setTestNote((t) => ({ ...t, [id]: { ok: true, msg: 'Anahtar güvenle kaydedildi.' } }));
      notify('API anahtarı yerel kasaya (0600) kaydedildi.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Anahtar kaydedilemedi');
    } finally {
      setBusyId(null);
    }
  };

  const removeKey = async (id: string) => {
    setBusyId(id);
    try {
      const res = await apiFetch<{ providers: CloudProvider[] }>(`/api/system/cloud-apis/${id}`, { method: 'DELETE' });
      setProviders(res.providers || []);
      setTestNote((t) => {
        const next = { ...t };
        delete next[id];
        return next;
      });
      notify('Kayıtlı API anahtarı kaldırıldı.');
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Anahtar kaldırılamadı');
    } finally {
      setBusyId(null);
    }
  };

  const testProvider = async (id: string) => {
    setBusyId(id);
    try {
      const res = await apiFetch<{ ok: boolean; message: string }>(`/api/system/cloud-apis/${id}/test`, { method: 'POST' });
      setTestNote((t) => ({ ...t, [id]: { ok: res.ok, msg: res.message } }));
      notify(res.message);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Bağlantı testi başarısız');
    } finally {
      setBusyId(null);
    }
  };

  const connectedCount = providers.filter((p) => p.configured).length;

  return (
    <section className="panel">
      <div className="panel-title">
        <span>Bulut Servisleri &amp; API Bağlantıları</span>
        <span className="actions-row">
          <span className={`gate-badge ${connectedCount > 0 ? 'pass' : 'wait'}`}>
            {connectedCount}/{providers.length} bağlı
          </span>
          <button className="btn btn-sm" onClick={load}>Yenile</button>
        </span>
      </div>
      <p className="hint" style={{ marginBottom: 12 }}>
        Opsiyonel bulut motorları (2K MiniMax H3, Veo 3, Colab A100 SeedVR2-3B 4K, bulut ses). Boş bırakılanlar yerel motorla ücretsiz çalışır.
        Anahtarlar yalnızca <span className="mono">{storePath}</span> (<span className="mono">0600</span>) dosyasında tutulur; git deposuna asla girmez.
      </p>

      <div className="cloud-api-grid">
        {providers.map((p) => {
          const busy = busyId === p.id;
          const note = testNote[p.id];
          return (
            <article key={p.id} className={`cloud-api-card ${p.configured ? 'connected' : ''}`}>
              <div className="cloud-api-head">
                <div>
                  <h3 className="cloud-api-name">{p.name}</h3>
                  <div className="cloud-api-role">{p.role}</div>
                </div>
                <span className={`gate-badge ${p.configured ? 'pass' : 'wait'}`}>
                  {p.configured ? (p.source === 'cli' ? 'CLI Hazır' : 'Bağlı') : 'Bağlı değil'}
                </span>
              </div>

              <div className="cloud-api-meta">
                <span>{p.pricing_hint}</span>
                {p.masked_key && (
                  <span className="mono cloud-api-mask">
                    {p.masked_key}{p.source === 'env' ? ' (env)' : ''}
                  </span>
                )}
              </div>

              {p.auth_type === 'api_key' ? (
                <div className="cloud-api-form">
                  <input
                    type="password"
                    className="input-field"
                    placeholder={p.configured ? 'Yeni anahtar ile değiştir...' : `${p.env_var} yapıştırın`}
                    value={drafts[p.id] || ''}
                    aria-label={`${p.name} API anahtarı`}
                    onChange={(e) => setDrafts((d) => ({ ...d, [p.id]: e.target.value }))}
                  />
                  <div className="actions-row" style={{ marginTop: 8 }}>
                    <button
                      className="btn btn-primary btn-sm"
                      disabled={busy || !(drafts[p.id] || '').trim()}
                      onClick={() => saveKey(p.id)}
                    >
                      Kaydet
                    </button>
                    <button className="btn btn-sm" disabled={busy || !p.configured} onClick={() => testProvider(p.id)}>
                      Test et
                    </button>
                    {p.source === 'saved' && (
                      <button className="btn btn-sm" disabled={busy} onClick={() => removeKey(p.id)}>
                        Kaldır
                      </button>
                    )}
                    <a className="btn btn-sm" href={p.docs_url} target="_blank" rel="noreferrer">
                      Portal ↗
                    </a>
                  </div>
                </div>
              ) : (
                <div className="actions-row" style={{ marginTop: 10 }}>
                  <button className="btn btn-sm" disabled={busy} onClick={() => testProvider(p.id)}>
                    CLI Durumunu Kontrol Et
                  </button>
                  <a className="btn btn-sm" href={p.docs_url} target="_blank" rel="noreferrer">
                    Colab ↗
                  </a>
                </div>
              )}

              {note && (
                <p className={`hint cloud-api-note ${note.ok ? 'ok' : 'err'}`}>{note.msg}</p>
              )}
            </article>
          );
        })}
      </div>
    </section>
  );
}
