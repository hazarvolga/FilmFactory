import { useCallback, useEffect, useState, type JSX } from 'react';
import {
  bulutApiKaydet,
  bulutApileriOku,
  bulutApiSil,
  bulutApiTest,
  doctorOku,
  kalitePolitikasiKaydet,
  kalitePolitikasiOku,
  mcpDurumOku,
  mcpKur,
  mlxBaslat,
  mlxBosalt,
  modelleriKaydet,
  modelleriOku,
  telemetriOku,
  type BulutSaglayici,
  type DoctorYaniti,
  type KalitePolitikasi,
  type McpDurumYaniti,
  type MlxBosaltYaniti,
  type ModellerYaniti,
  type ModelSecenegi,
  type TelemetriYaniti,
} from './api';

type KurulumSekmesi = 'doctor' | 'modeller' | 'bulut' | 'mcp';

const VARSAYILAN_POLITIKA: KalitePolitikasi = {
  prova_katman: 'kilit',
  prova_adim: 8,
  final_katman: 'kilit',
  final_adim: 8,
};

const VIDEO_ETIKET: Record<string, string> = {
  h3: 'MiniMax H3 (VideoTurko)',
  videoturko: 'MiniMax H3 (VideoTurko)',
  minimax_h3: 'MiniMax H3 (VideoTurko)',
  comfyui: 'ComfyUI',
  comfy: 'ComfyUI',
  ltx: 'LTX-2.x (MLX)',
  ltx2: 'LTX-2.x (MLX)',
  'ltx-2': 'LTX-2.x (MLX)',
  cli: 'CLI Şablonu',
  sablon: 'CLI Şablonu',
};

function secenekEtiketi(rol: string, opt: ModelSecenegi): string {
  if (rol === 'video') {
    const k = opt.id.toLowerCase();
    if (VIDEO_ETIKET[k]) return VIDEO_ETIKET[k];
    if (k.includes('h3') || k.includes('minimax') || k.includes('videoturko')) return 'MiniMax H3 (VideoTurko)';
    if (k.includes('comfy')) return 'ComfyUI';
    if (k.includes('ltx')) return 'LTX-2.x (MLX)';
  }
  return opt.label.length > 56 ? `${opt.label.slice(0, 53)}...` : opt.label;
}

export function KurulumEkrani(): JSX.Element {
  const [sekme, setSekme] = useState<KurulumSekmesi>('doctor');
  const [telemetri, setTelemetri] = useState<TelemetriYaniti | null>(null);
  const [doctor, setDoctor] = useState<DoctorYaniti | null>(null);
  const [modeller, setModeller] = useState<ModellerYaniti | null>(null);
  const [politika, setPolitika] = useState<KalitePolitikasi>(VARSAYILAN_POLITIKA);
  const [saglayicilar, setSaglayicilar] = useState<BulutSaglayici[]>([]);
  const [bulutYolu, setBulutYolu] = useState('~/.filmfactory/cloud_apis.json');
  const [mcp, setMcp] = useState<McpDurumYaniti | null>(null);

  const [taraniyor, setTaraniyor] = useState(false);
  const [mlxMesgul, setMlxMesgul] = useState(false);
  const [mlxSonuc, setMlxSonuc] = useState<MlxBosaltYaniti | null>(null);
  const [politikaKaydediliyor, setPolitikaKaydediliyor] = useState(false);

  const [secimler, setSecimler] = useState<Record<string, string>>({});
  const [modelMesgul, setModelMesgul] = useState(false);

  const [taslakAnahtar, setTaslakAnahtar] = useState<Record<string, string>>({});
  const [bulutMesgulId, setBulutMesgulId] = useState<string | null>(null);
  const [bulutNot, setBulutNot] = useState<Record<string, { ok: boolean; msg: string }>>({});

  const [mcpKuruluyor, setMcpKuruluyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const tara = useCallback(async () => {
    setTaraniyor(true);
    setHata(null);
    const [tRes, dRes, mRes, pRes, bRes, mcpRes] = await Promise.allSettled([
      telemetriOku(),
      doctorOku(),
      modelleriOku(),
      kalitePolitikasiOku(),
      bulutApileriOku(),
      mcpDurumOku(),
    ]);
    if (tRes.status === 'fulfilled') setTelemetri(tRes.value);
    if (dRes.status === 'fulfilled') setDoctor(dRes.value);
    if (mRes.status === 'fulfilled') {
      setModeller(mRes.value);
      setSecimler({});
    }
    if (pRes.status === 'fulfilled') setPolitika(pRes.value);
    if (bRes.status === 'fulfilled') {
      setSaglayicilar(bRes.value.providers || []);
      if (bRes.value.store_path) setBulutYolu(bRes.value.store_path);
    }
    if (mcpRes.status === 'fulfilled') setMcp(mcpRes.value);
    setTaraniyor(false);
  }, []);

  useEffect(() => {
    void tara();
  }, [tara]);

  const bellekBosalt = async () => {
    setMlxMesgul(true);
    setHata(null);
    setBildirim(null);
    try {
      const res = await mlxBosalt();
      setMlxSonuc(res);
      if (res.telemetry) setTelemetri(res.telemetry);
      const acilan = typeof res.mlx_rss_freed_gb === 'number' ? `${res.mlx_rss_freed_gb.toFixed(1)} GB` : 'bellek';
      setBildirim(res.bellek_ipucu || `MLX-Serve boşaltıldı (${acilan}).`);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Bellek boşaltılamadı');
    } finally {
      setMlxMesgul(false);
    }
  };

  const mlxAc = async () => {
    setMlxMesgul(true);
    setHata(null);
    try {
      const res = await mlxBaslat();
      if (res.telemetry) setTelemetri(res.telemetry);
      setBildirim('MLX-Serve açılıyor; birkaç saniye içinde çevrimiçi görünür.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'MLX-Serve açılamadı');
    } finally {
      setMlxMesgul(false);
    }
  };

  const politikaGuncelle = async (yama: Partial<KalitePolitikasi>) => {
    const sonraki: KalitePolitikasi = { ...politika, ...yama };
    if (sonraki.prova_katman !== 'taslak' && sonraki.prova_adim === 4) {
      sonraki.prova_adim = 6;
    }
    setPolitika(sonraki);
    setPolitikaKaydediliyor(true);
    setHata(null);
    try {
      const kayitli = await kalitePolitikasiKaydet(sonraki);
      setPolitika(kayitli);
      setBildirim(`Netlik politikası kaydedildi (Prova: ${kayitli.prova_katman}, Final: ${kayitli.final_katman}).`);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Politika kaydedilemedi');
    } finally {
      setPolitikaKaydediliyor(false);
    }
  };

  const modelleriSakla = async () => {
    setModelMesgul(true);
    setHata(null);
    try {
      const guncel = await modelleriKaydet(secimler);
      setModeller(guncel);
      setSecimler({});
      setBildirim('Model seçimleri kaydedildi.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Model seçimleri kaydedilemedi');
    } finally {
      setModelMesgul(false);
    }
  };

  const anahtarKaydet = async (id: string) => {
    const val = (taslakAnahtar[id] || '').trim();
    if (val.length < 8) {
      setHata('Geçerli bir API anahtarı girin (en az 8 karakter).');
      return;
    }
    setBulutMesgulId(id);
    setHata(null);
    try {
      const res = await bulutApiKaydet(id, val);
      setSaglayicilar(res.providers || []);
      setTaslakAnahtar((eski) => ({ ...eski, [id]: '' }));
      setBulutNot((eski) => ({ ...eski, [id]: { ok: true, msg: 'Anahtar yerel kasaya (0600) kaydedildi.' } }));
      setBildirim('API anahtarı kaydedildi.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Anahtar kaydedilemedi');
    } finally {
      setBulutMesgulId(null);
    }
  };

  const anahtarKaldir = async (id: string) => {
    setBulutMesgulId(id);
    setHata(null);
    try {
      const res = await bulutApiSil(id);
      setSaglayicilar(res.providers || []);
      setBulutNot((eski) => {
        const sonraki = { ...eski };
        delete sonraki[id];
        return sonraki;
      });
      setBildirim('Kayıtlı API anahtarı kaldırıldı.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Anahtar kaldırılamadı');
    } finally {
      setBulutMesgulId(null);
    }
  };

  const saglayiciTestEt = async (id: string) => {
    setBulutMesgulId(id);
    setHata(null);
    try {
      const res = await bulutApiTest(id);
      setBulutNot((eski) => ({ ...eski, [id]: { ok: res.ok, msg: res.message } }));
      setBildirim(res.message);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Bağlantı testi başarısız');
    } finally {
      setBulutMesgulId(null);
    }
  };

  const mcpBagla = async () => {
    setMcpKuruluyor(true);
    setHata(null);
    try {
      const res = await mcpKur();
      setMcp(res);
      setBildirim(`MCP bağlantısı güncellendi: ${(res.updated || []).join(', ') || 'istemci bulunamadı'}.`);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'MCP kurulumu başarısız');
    } finally {
      setMcpKuruluyor(false);
    }
  };

  const kopyala = async (etiket: string, metin: string) => {
    try {
      await navigator.clipboard.writeText(metin);
      setBildirim(`${etiket} panoya kopyalandı.`);
    } catch {
      setHata('Panoya kopyalama desteklenmedi.');
    }
  };

  const ram = telemetri?.ram;
  const mlx = telemetri?.mlx_serve;
  const gpu = telemetri?.gpu;
  const degisenModelVar = Object.keys(secimler).length > 0;
  const bagliBulut = saglayicilar.filter((p) => p.configured).length;

  return (
    <section className="studyo-bolum">
      <div className="panel-baslik">
        <div>
          <h2>Kurulum</h2>
          <p className="sub">
            Ortam sağlığı, yerel ve bulut AI motorları, MLX-Serve bellek yönetimi, netlik politikası ve MCP bağlantıları.
          </p>
        </div>
        <button className="btn main small" type="button" disabled={taraniyor} onClick={() => void tara()}>
          {taraniyor ? 'Taranıyor...' : 'Yeniden tara'}
        </button>
      </div>

      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu">{bildirim}</div>}

      <div className="stats stats4">
        <div className="stat">
          <div className="panel-baslik">
            <span className="kucuk muted">MLX-Serve &amp; Bellek</span>
            <span className={`rozet ${ram?.h3_preflight_ok === false ? 'bad' : 'ok'}`}>
              {ram?.h3_preflight_ok === false ? 'Düşük' : 'H3 Güvenli'}
            </span>
          </div>
          <b>{ram ? `${ram.available_gb.toFixed(1)} / ${ram.total_gb.toFixed(0)} GB` : '—'}</b>
          <div className="kucuk muted">
            {ram ? `MLX RSS: ${ram.mlx_serve_rss_gb.toFixed(1)} GB` : 'Ölçülüyor...'}
          </div>
          {ram?.h3_warning && <div className="kucuk bad">{ram.h3_warning}</div>}
          <div className="row ust-bosluk">
            <button className="btn small" type="button" disabled={mlxMesgul} onClick={() => void bellekBosalt()}>
              {mlxMesgul ? 'Boşaltılıyor...' : 'Belleği boşalt'}
            </button>
          </div>
          {mlxSonuc?.bellek_ipucu && <div className="kucuk uyari-metin">{mlxSonuc.bellek_ipucu}</div>}
        </div>

        <div className="stat">
          <div className="panel-baslik">
            <span className="kucuk muted">Yerel Model Sunucusu</span>
            <span className={`rozet ${mlx?.online ? 'ok' : ''}`}>{mlx?.online ? 'Çevrimiçi' : 'Kapalı'}</span>
          </div>
          <b>{mlx?.online ? `${mlx.model_count} model` : 'Kapalı'}</b>
          {mlx?.online ? (
            <div className="kucuk mono muted">
              {(mlx.models || []).length > 0
                ? mlx.models.slice(0, 3).map((m) => m.id.split('/').pop()).join(', ')
                : '0 model yüklü (H3 için ideal)'}
            </div>
          ) : (
            <div className="row ust-bosluk">
              <button className="btn small" type="button" disabled={mlxMesgul} onClick={() => void mlxAc()}>
                {mlxMesgul ? 'Açılıyor...' : "MLX-Serve'i Aç"}
              </button>
            </div>
          )}
        </div>

        <div className="stat">
          <div className="panel-baslik">
            <span className="kucuk muted">GPU &amp; Aktif İş</span>
            <span className={`rozet ${gpu?.busy ? 'vurgu' : 'ok'}`}>{gpu?.busy ? 'Meşgul' : 'Uygun'}</span>
          </div>
          <b>{gpu?.busy ? 'Çalışıyor' : 'Uygun'}</b>
          <div className="kucuk muted">
            {gpu?.external_process || gpu?.active_job_label || 'Aktif çekim veya render yok.'}
          </div>
        </div>

        <div className="stat">
          <div className="panel-baslik">
            <span className="kucuk muted">Netlik Politikası</span>
            <span className="rozet ok">{politikaKaydediliyor ? 'Kaydediliyor' : 'Aktif'}</span>
          </div>
          <div className="politika-alan">
            <label className="kucuk muted" htmlFor="politika-prova">Prova (Durak 2)</label>
            <select
              id="politika-prova"
              className="giris"
              aria-label="Prova çekim katmanı"
              value={politika.prova_katman}
              onChange={(e) =>
                void politikaGuncelle({ prova_katman: e.target.value as KalitePolitikasi['prova_katman'] })
              }
            >
              <option value="orta">Orta · 960×544 (6 adım)</option>
              <option value="kilit">Kilit · 1344×768 (yüksek)</option>
              <option value="taslak">Taslak · 640×384 (hızlı)</option>
            </select>
            <label className="kucuk muted" htmlFor="politika-final">Final Master</label>
            <select
              id="politika-final"
              className="giris"
              aria-label="Final çekim katmanı"
              value={`${politika.final_katman}:${politika.final_adim}`}
              onChange={(e) => {
                const [k, a] = e.target.value.split(':');
                void politikaGuncelle({
                  final_katman: k as 'orta' | 'kilit',
                  final_adim: Number(a) as 6 | 8,
                });
              }}
            >
              <option value="kilit:8">Kilit · 1344×768 (8 adım)</option>
              <option value="kilit:6">Kilit · 1344×768 (6 adım)</option>
              <option value="orta:6">Orta · 960×544 (6 adım)</option>
            </select>
          </div>
        </div>
      </div>

      <div className="sekme-seridi" role="tablist" aria-label="Kurulum bölümleri">
        <button
          type="button"
          role="tab"
          aria-selected={sekme === 'doctor'}
          className={`btn small${sekme === 'doctor' ? ' main' : ''}`}
          onClick={() => setSekme('doctor')}
        >
          Ortam Sağlığı {doctor ? (doctor.ok ? '(Hazır)' : '(Eksik)') : ''}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={sekme === 'modeller'}
          className={`btn small${sekme === 'modeller' ? ' main' : ''}`}
          onClick={() => setSekme('modeller')}
        >
          Model Seçimleri
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={sekme === 'bulut'}
          className={`btn small${sekme === 'bulut' ? ' main' : ''}`}
          onClick={() => setSekme('bulut')}
        >
          Bulut API&apos;ler ({bagliBulut}/{saglayicilar.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={sekme === 'mcp'}
          className={`btn small${sekme === 'mcp' ? ' main' : ''}`}
          onClick={() => setSekme('mcp')}
        >
          MCP &amp; Ajanlar
        </button>
      </div>

      {sekme === 'doctor' && (
        <section className="card">
          <div className="panel-baslik">
            <strong>Ortam Sağlığı (doctor)</strong>
            <div className="row">
              <span className={`rozet ${doctor?.ok ? 'ok' : 'bad'}`}>
                {doctor ? (doctor.ok ? 'Zorunlular hazır' : 'Eksik var') : 'Taranıyor'}
              </span>
              <button className="btn small" type="button" disabled={taraniyor} onClick={() => void tara()}>
                Yenile
              </button>
            </div>
          </div>
          {doctor?.ace_step_capabilities?.missing_fsq_reason && (
            <div className="uyari-kutu">{doctor.ace_step_capabilities.missing_fsq_reason}</div>
          )}
          {doctor ? (
            <div className="kontrol-listesi">
              {doctor.items.map((item, idx) => (
                <div className="kontrol-satir" key={`${item.ad}-${idx}`}>
                  <span className={`rozet ${item.ok ? 'ok' : item.seviye === 'ZORUNLU' ? 'bad' : 'vurgu'}`}>
                    {item.seviye}
                  </span>
                  <strong>{item.ad}</strong>
                  <span className="kucuk mono muted" title={item.ne_icin}>{item.detay}</span>
                  <span className={`kucuk mono ${item.ok ? 'ok' : 'bad'}`}>{item.ok ? 'HAZIR' : 'EKSİK'}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="muted">Ortam taraması çalışıyor...</p>
          )}
        </section>
      )}

      {sekme === 'modeller' && (
        <section className="card">
          <div className="panel-baslik">
            <div>
              <strong>Model Seçimleri</strong>
              <div className="kucuk muted">
                Rol bazında yerel model seçimleri (tüm filmlerde geçerli).
                {modeller ? ` Boş bellek: ${modeller.free_gb || '?'} GB.` : ''}
              </div>
            </div>
            <div className="row">
              {degisenModelVar && (
                <button
                  className="btn main small"
                  type="button"
                  disabled={modelMesgul}
                  onClick={() => void modelleriSakla()}
                >
                  {modelMesgul ? 'Kaydediliyor...' : 'Seçimleri kaydet'}
                </button>
              )}
              <button
                className="btn small"
                type="button"
                disabled={modelMesgul}
                onClick={() => void modelleriOku().then(setModeller).catch(() => undefined)}
              >
                Tara
              </button>
            </div>
          </div>

          {modeller && !modeller.server_online && (
            <div className="uyari-kutu">
              MLX-Serve kapalı: canlı model listesi alınamadı. Uygulamayı açıp &quot;Tara&quot; deyin.
            </div>
          )}

          <div className="grid2">
            {(modeller?.roles || []).map((r) => {
              const deger = secimler[r.role] ?? r.current ?? '';
              const seciliOpt = r.options.find((o) => o.id === deger);
              return (
                <article className="card alt-kart" key={r.role}>
                  <strong>{r.title}</strong>
                  <p className="kucuk muted">{r.help}</p>
                  <select
                    className="giris"
                    aria-label={`${r.title} modeli`}
                    value={deger}
                    disabled={r.options.length === 0}
                    onChange={(e) => setSecimler((eski) => ({ ...eski, [r.role]: e.target.value }))}
                  >
                    {r.options.length === 0 && <option value="">Kurulu seçenek yok</option>}
                    {deger && !seciliOpt && <option value={deger}>{deger} (kurulu değil)</option>}
                    {r.options.map((o) => (
                      <option key={o.id} value={o.id}>
                        {secenekEtiketi(r.role, o)}
                        {o.size_gb ? ` · ${o.size_gb} GB` : ''}
                        {o.installed === false ? ' · kurulu değil' : ''}
                      </option>
                    ))}
                  </select>
                  <div className="row ust-bosluk">
                    {seciliOpt?.loaded && <span className="rozet ok">Yüklü</span>}
                    {seciliOpt && seciliOpt.fits === false && <span className="rozet bad">Belleğe sığmayabilir</span>}
                    {seciliOpt?.verified === false && <span className="rozet">Denenmedi</span>}
                    {secimler[r.role] && <span className="rozet vurgu">Kaydedilmedi</span>}
                  </div>
                </article>
              );
            })}
          </div>

          {modeller && modeller.cache_only.length > 0 && (
            <p className="kucuk muted ust-bosluk">
              İndirilmiş ama MLX-Serve&apos;de yüklü olmayanlar: {modeller.cache_only.slice(0, 8).join(', ')}
            </p>
          )}
        </section>
      )}

      {sekme === 'bulut' && (
        <section className="card">
          <div className="panel-baslik">
            <div>
              <strong>Bulut Servisleri &amp; API Bağlantıları</strong>
              <div className="kucuk muted">
                Anahtarlar yalnız <span className="mono">{bulutYolu}</span> (0600) dosyasında saklanır.
              </div>
            </div>
            <span className={`rozet ${bagliBulut > 0 ? 'ok' : ''}`}>
              {bagliBulut}/{saglayicilar.length} bağlı
            </span>
          </div>

          <div className="grid2">
            {saglayicilar.map((p) => {
              const mesgul = bulutMesgulId === p.id;
              const not = bulutNot[p.id];
              return (
                <article className="card alt-kart" key={p.id}>
                  <div className="panel-baslik">
                    <div>
                      <strong>{p.name}</strong>
                      <div className="kucuk muted">{p.role}</div>
                    </div>
                    <span className={`rozet ${p.configured ? 'ok' : ''}`}>
                      {p.configured ? (p.source === 'cli' ? 'CLI Hazır' : 'Bağlı') : 'Bağlı değil'}
                    </span>
                  </div>
                  <div className="kucuk muted">{p.pricing_hint}</div>
                  {p.masked_key && (
                    <div className="kucuk mono">
                      {p.masked_key}{p.source === 'env' ? ' (env)' : ''}
                    </div>
                  )}

                  {p.auth_type === 'api_key' ? (
                    <div className="ust-bosluk">
                      <input
                        type="password"
                        className="giris"
                        placeholder={p.configured ? 'Yeni anahtar ile değiştir...' : `${p.env_var} yapıştırın`}
                        aria-label={`${p.name} API anahtarı`}
                        value={taslakAnahtar[p.id] || ''}
                        onChange={(e) => setTaslakAnahtar((eski) => ({ ...eski, [p.id]: e.target.value }))}
                      />
                      <div className="row ust-bosluk">
                        <button
                          className="btn main small"
                          type="button"
                          disabled={mesgul || !(taslakAnahtar[p.id] || '').trim()}
                          onClick={() => void anahtarKaydet(p.id)}
                        >
                          Kaydet
                        </button>
                        <button
                          className="btn small"
                          type="button"
                          disabled={mesgul || !p.configured}
                          onClick={() => void saglayiciTestEt(p.id)}
                        >
                          Test et
                        </button>
                        {p.source === 'saved' && (
                          <button
                            className="btn small ghost"
                            type="button"
                            disabled={mesgul}
                            onClick={() => void anahtarKaldir(p.id)}
                          >
                            Kaldır
                          </button>
                        )}
                        <a className="btn small ghost" href={p.docs_url} target="_blank" rel="noreferrer">
                          Portal
                        </a>
                      </div>
                    </div>
                  ) : (
                    <div className="row ust-bosluk">
                      <button
                        className="btn small"
                        type="button"
                        disabled={mesgul}
                        onClick={() => void saglayiciTestEt(p.id)}
                      >
                        CLI Durumunu Kontrol Et
                      </button>
                      <a className="btn small ghost" href={p.docs_url} target="_blank" rel="noreferrer">
                        Colab
                      </a>
                    </div>
                  )}

                  {not && <p className={`kucuk ${not.ok ? 'ok' : 'bad'}`}>{not.msg}</p>}
                </article>
              );
            })}
          </div>
        </section>
      )}

      {sekme === 'mcp' && (
        <section className="card">
          <div className="panel-baslik">
            <div>
              <strong>AffeXFILM MCP Sunucusu (Claude · Codex · Antigravity)</strong>
              <div className="kucuk muted">
                {mcp ? `Yerel sunucu: ${mcp.api_url} · ${mcp.tools.length} araç` : 'MCP durumu okunuyor...'}
              </div>
            </div>
            {mcp && (
              <span className={`rozet ${mcp.server_exists && mcp.sdk_installed ? 'ok' : 'bad'}`}>
                {mcp.server_exists && mcp.sdk_installed ? 'Hazır' : 'Eksik bileşen'}
              </span>
            )}
          </div>

          {mcp ? (
            <>
              <div className="row alt-bosluk">
                <button
                  className="btn main small"
                  type="button"
                  disabled={mcpKuruluyor || !mcp.server_exists}
                  onClick={() => void mcpBagla()}
                >
                  {mcpKuruluyor ? 'Bağlanıyor...' : 'Tüm İstemcilere Otomatik Bağla'}
                </button>
                <button
                  className="btn small"
                  type="button"
                  onClick={() => void kopyala('JSON yapılandırması', mcp.json_snippet)}
                >
                  JSON Kopyala
                </button>
                <button
                  className="btn small"
                  type="button"
                  onClick={() => void kopyala('TOML yapılandırması', mcp.toml_snippet)}
                >
                  TOML Kopyala
                </button>
              </div>

              <div className="grid2 alt-bosluk">
                {mcp.clients.map((c) => (
                  <div className="card alt-kart" key={c.id}>
                    <div className="panel-baslik">
                      <strong>{c.name}</strong>
                      <span className={`rozet ${c.configured ? 'ok' : ''}`}>
                        {c.configured ? 'Bağlı' : 'Bağlı değil'}
                      </span>
                    </div>
                    <div className="kucuk mono muted">{c.path}</div>
                  </div>
                ))}
              </div>

              <details>
                <summary className="kucuk muted">Açık MCP Araçları ({mcp.tools.length})</summary>
                <div className="grid2 ust-bosluk">
                  {mcp.tools.map((t) => (
                    <div className="card alt-kart" key={t.name}>
                      <div className="kucuk mono">{t.name}</div>
                      <div className="kucuk muted">{t.desc}</div>
                    </div>
                  ))}
                </div>
              </details>
            </>
          ) : (
            <p className="muted">MCP sunucu durumu alınamadı.</p>
          )}
        </section>
      )}
    </section>
  );
}
