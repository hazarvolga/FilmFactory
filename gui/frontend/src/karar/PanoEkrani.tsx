import { useCallback, useEffect, useMemo, useRef, useState, type JSX } from 'react';
import {
  finderdaAc,
  isGunluguneAboneOl,
  isleriOku,
  kuyrukOku,
  projeleriOku,
  saglikOku,
  telemetriOku,
  type IsOzeti,
  type KuyrukVerisi,
  type ProjeOzeti,
  type SaglikYaniti,
  type TelemetriYaniti,
} from './api';
import { boyutBicimle, projeFiltrele, ProjeTemizleDialog } from './ProjeTemizleDialog';

interface Props {
  onFilmAc: (slug: string) => void;
  onTumProjeler: () => void;
}

const IS_DURUM_ETIKET: Record<IsOzeti['status'], string> = {
  running: 'Sürüyor',
  done: 'Bitti',
  error: 'Hata',
  stopped: 'Durdu',
};

export function PanoEkrani({ onFilmAc, onTumProjeler }: Props): JSX.Element {
  const [saglik, setSaglik] = useState<SaglikYaniti | null>(null);
  const [telemetri, setTelemetri] = useState<TelemetriYaniti | null>(null);
  const [kuyruk, setKuyruk] = useState<KuyrukVerisi | null>(null);
  const [isler, setIsler] = useState<IsOzeti[]>([]);
  const [projeler, setProjeler] = useState<ProjeOzeti[]>([]);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [arama, setArama] = useState('');
  const [gorunum, setGorunum] = useState<'kartlar' | 'tablo'>('kartlar');
  const [temizleProje, setTemizleProje] = useState<ProjeOzeti | null>(null);
  const [seciliIsId, setSeciliIsId] = useState<string | null>(null);
  const [gunlukler, setGunlukler] = useState<string[]>([]);
  const abonelikRef = useRef<(() => void) | null>(null);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    const sonuclar = await Promise.allSettled([
      saglikOku(),
      telemetriOku(),
      kuyrukOku(),
      isleriOku(),
      projeleriOku(),
    ]);
    const [sRes, tRes, kRes, iRes, pRes] = sonuclar;
    if (sRes.status === 'fulfilled') setSaglik(sRes.value);
    if (tRes.status === 'fulfilled') setTelemetri(tRes.value);
    if (kRes.status === 'fulfilled') setKuyruk(kRes.value);
    if (iRes.status === 'fulfilled') setIsler(iRes.value);
    if (pRes.status === 'fulfilled') setProjeler(pRes.value);
    if (sonuclar.every((r) => r.status === 'rejected')) {
      setHata('Sunucu verileri okunamadı.');
    }
    setYukleniyor(false);
  }, []);

  useEffect(() => {
    void yukle();
    return () => {
      abonelikRef.current?.();
      abonelikRef.current = null;
    };
  }, [yukle]);

  const gunlukAc = (jobId: string) => {
    abonelikRef.current?.();
    setSeciliIsId(jobId);
    setGunlukler([`İş günlüğü bağlanıyor: ${jobId}...`]);
    abonelikRef.current = isGunluguneAboneOl(jobId, (ev) => {
      if (ev.line) {
        setGunlukler((onceki) => [...onceki.slice(-120), ev.line!]);
      }
      if (ev.type === 'done' || ev.type === 'error') {
        void isleriOku().then(setIsler).catch(() => undefined);
      }
    });
  };

  const finderAc = async (slug: string) => {
    try {
      await finderdaAc(slug);
      setBildirim(`${slug} Finder'da açıldı.`);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Finder açılamadı');
    }
  };

  const calisanIsler = useMemo(() => isler.filter((j) => j.status === 'running'), [isler]);
  const bekleyenKuyruk = useMemo(
    () => (kuyruk?.items || []).filter((i) => i.durum === 'bekliyor').length,
    [kuyruk],
  );
  const gosterilenProjeler = useMemo(() => {
    if (arama.trim()) return projeFiltrele(projeler, arama);
    return projeler.slice(0, 8);
  }, [projeler, arama]);

  const ram = telemetri?.ram;
  const mlx = telemetri?.mlx_serve;
  const gpu = telemetri?.gpu;

  return (
    <section className="studyo-bolum">
      <div className="panel-baslik">
        <div>
          <h2>Pano</h2>
          <p className="sub">Sistem durumu, bellek, aktif işler ve son güncellenen filmleriniz.</p>
        </div>
        <div className="row">
          <button className="btn small" type="button" disabled={yukleniyor} onClick={() => void yukle()}>
            {yukleniyor ? 'Yenileniyor...' : 'Yenile'}
          </button>
          <button className="btn main small" type="button" onClick={onTumProjeler}>
            Yeni film / Tümü
          </button>
        </div>
      </div>

      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu">{bildirim}</div>}

      <div className="stats stats4">
        <div className="stat">
          <span className="kucuk muted">Sistem &amp; Hat</span>
          <b>{saglik ? `v${saglik.sinema_version}` : '—'}</b>
          <span className={`kucuk ${saglik?.status === 'ok' ? 'ok' : saglik?.status === 'error' ? 'bad' : 'muted'}`}>
            {saglik
              ? `${saglik.status === 'ok' ? 'Hazır' : saglik.status === 'degraded' ? 'Kısmi' : 'Hata'}${saglik.ffmpeg ? ` · FFmpeg ${saglik.ffmpeg}` : ''}`
              : 'Ölçülüyor...'}
          </span>
        </div>

        <div className="stat">
          <span className="kucuk muted">RAM &amp; GPU</span>
          <b>{ram ? `${ram.available_gb.toFixed(1)} / ${ram.total_gb.toFixed(0)} GB` : '—'}</b>
          <span className={`kucuk ${gpu?.busy ? 'uyari-metin' : 'muted'}`}>
            {gpu?.busy
              ? `GPU meşgul: ${gpu.active_job_label || gpu.external_process || 'Çalışıyor'}`
              : ram?.h3_warning || 'GPU uygun · Çekim için hazır'}
          </span>
        </div>

        <div className="stat">
          <span className="kucuk muted">MLX-Serve Bellek</span>
          <b>{mlx ? (mlx.online ? `${ram ? ram.mlx_serve_rss_gb.toFixed(1) : '0.0'} GB` : 'Kapalı') : '—'}</b>
          <span className="kucuk muted">
            {mlx
              ? mlx.online
                ? `Çevrimiçi · ${mlx.model_count} model`
                : 'Çevrimdışı'
              : 'Kontrol ediliyor...'}
          </span>
        </div>

        <div className="stat">
          <span className="kucuk muted">İşler &amp; Kuyruk</span>
          <b>{`${calisanIsler.length} / ${isler.length}`}</b>
          <span className="kucuk muted">
            {kuyruk
              ? `Kuyruk: ${bekleyenKuyruk} bekliyor (~${Math.round(kuyruk.pending_minutes)} dk)`
              : `${calisanIsler.length} aktif iş`}
          </span>
        </div>
      </div>

      <div className="pano-izgara">
        <section className="card">
          <div className="panel-baslik">
            <div>
              <strong>
                {arama.trim()
                  ? `Filmler (${gosterilenProjeler.length} sonuç)`
                  : `Son Projeler (${gosterilenProjeler.length}/${projeler.length})`}
              </strong>
            </div>
            <div className="row">
              <div className="row" role="group" aria-label="Pano görünüm biçimi">
                <button
                  type="button"
                  className={`btn small${gorunum === 'kartlar' ? ' main' : ''}`}
                  aria-pressed={gorunum === 'kartlar'}
                  onClick={() => setGorunum('kartlar')}
                >
                  Kartlar
                </button>
                <button
                  type="button"
                  className={`btn small${gorunum === 'tablo' ? ' main' : ''}`}
                  aria-pressed={gorunum === 'tablo'}
                  onClick={() => setGorunum('tablo')}
                >
                  Tablo
                </button>
              </div>
              <button className="btn small ghost" type="button" onClick={onTumProjeler}>
                Tümü ({projeler.length})
              </button>
            </div>
          </div>

          <div className="arama-kutu alt-bosluk">
            <input
              className="giris"
              placeholder="Film ara..."
              aria-label="Panoda film ara"
              value={arama}
              onChange={(e) => setArama(e.target.value)}
            />
            {arama && (
              <button type="button" className="btn small ghost" onClick={() => setArama('')}>
                Temizle
              </button>
            )}
          </div>

          {projeler.length === 0 ? (
            <p className="muted">Henüz film yok. Projeler sekmesinden ilk filmi açabilirsiniz.</p>
          ) : gosterilenProjeler.length === 0 ? (
            <p className="muted">Eşleşen film yok.</p>
          ) : gorunum === 'tablo' ? (
            <div className="tablo-kap">
              <table className="veri-tablo">
                <thead>
                  <tr>
                    <th>Film</th>
                    <th>Aşama</th>
                    <th>Boyut</th>
                    <th>İşlem</th>
                  </tr>
                </thead>
                <tbody>
                  {gosterilenProjeler.map((p) => (
                    <tr key={p.slug}>
                      <td>
                        <strong>{p.display_title || p.title || p.slug}</strong>
                        <div className="kucuk mono muted">{p.slug}</div>
                      </td>
                      <td>{p.current_stage || '-'}</td>
                      <td className="mono">{typeof p.disk_bytes === 'number' ? boyutBicimle(p.disk_bytes) : '—'}</td>
                      <td>
                        <div className="row">
                          <button className="btn main small" type="button" onClick={() => onFilmAc(p.slug)}>
                            Projeyi aç
                          </button>
                          <button className="btn small ghost" type="button" onClick={() => setTemizleProje(p)}>
                            Temizle
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="proje-listesi">
              {gosterilenProjeler.map((p) => {
                const engel = p.brief_gate_error || p.h3_gate_error;
                return (
                  <article className="proje-kart" key={p.slug}>
                    <div className="proje-kart-ana">
                      <div className="panel-baslik">
                        <strong>{p.display_title || p.title || p.slug}</strong>
                        <span className="rozet">{p.current_stage || 'Hazır'}</span>
                      </div>
                      <div className="kucuk mono muted">
                        {p.slug} · {p.shot_count ?? 0} plan · {p.take_count ?? 0} take
                        {typeof p.disk_bytes === 'number' ? ` · ${boyutBicimle(p.disk_bytes)}` : ''}
                      </div>
                      {engel && <div className="kucuk bad">{engel}</div>}
                    </div>
                    <div className="row">
                      <button className="btn main small" type="button" onClick={() => onFilmAc(p.slug)}>
                        Projeyi aç
                      </button>
                      <button className="btn small" type="button" onClick={() => void finderAc(p.slug)}>
                        Finder
                      </button>
                      <button className="btn small ghost" type="button" onClick={() => setTemizleProje(p)}>
                        Temizle
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>

        <section className="card">
          <div className="panel-baslik">
            <strong>Aktif / Son İşler ({isler.length})</strong>
            <button
              className="btn small"
              type="button"
              onClick={() => void isleriOku().then(setIsler).catch(() => undefined)}
            >
              İşleri yenile
            </button>
          </div>

          {isler.length === 0 ? (
            <p className="muted">Bu oturumda başlatılan arka plan işi yok.</p>
          ) : (
            <div className="is-listesi">
              {isler.map((j) => (
                <div className="is-satir" key={j.job_id}>
                  <span
                    className={`rozet ${
                      j.status === 'done' ? 'ok' : j.status === 'error' ? 'bad' : j.status === 'running' ? 'vurgu' : ''
                    }`}
                  >
                    {IS_DURUM_ETIKET[j.status] ?? j.status}
                  </span>
                  <div className="is-bilgi">
                    <strong>{j.command_label}</strong>
                    <div className="kucuk mono muted">
                      {j.started_at ? j.started_at.slice(11, 19) : ''}
                      {j.slug ? ` · ${j.slug}` : ''}
                    </div>
                  </div>
                  <button
                    className={`btn small${seciliIsId === j.job_id ? ' main' : ''}`}
                    type="button"
                    onClick={() => gunlukAc(j.job_id)}
                  >
                    Günlük
                  </button>
                </div>
              ))}
            </div>
          )}

          {gunlukler.length > 0 && (
            <div className="gunluk-kutu">
              <div className="panel-baslik">
                <span className="kucuk mono muted">İş günlüğü ({seciliIsId})</span>
                <button
                  className="btn small ghost"
                  type="button"
                  onClick={() => {
                    abonelikRef.current?.();
                    setSeciliIsId(null);
                    setGunlukler([]);
                  }}
                >
                  Kapat
                </button>
              </div>
              <pre className="gunluk-icerik">{gunlukler.join('\n')}</pre>
            </div>
          )}
        </section>
      </div>

      {temizleProje && (
        <ProjeTemizleDialog
          proje={temizleProje}
          onKapat={() => setTemizleProje(null)}
          onTamam={(mesaj) => {
            setTemizleProje(null);
            setBildirim(mesaj);
            void yukle();
          }}
        />
      )}
    </section>
  );
}
