import { useCallback, useEffect, useRef, useState, type JSX } from 'react';
import { MasterEskiGorunum } from './EskiGorunumler';
import { finderdaAc, isGunluguneAboneOl, mediaUrl } from '../api';
import type { MasterData } from '../../types';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

interface QcYaniti {
  ok: boolean;
  exit_code: number;
  output: string;
  stderr?: string;
}

async function jsonIstek<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      ...(init?.headers ?? {}),
    },
  });
  const text = await resp.text();
  let veri: Record<string, unknown> = {};
  try {
    veri = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    veri = { detail: text };
  }
  if (!resp.ok) {
    const detail = typeof veri.detail === 'string' && veri.detail.trim()
      ? veri.detail.trim()
      : resp.statusText || `HTTP ${resp.status}`;
    throw new Error(detail);
  }
  return veri as T;
}

function boyutSecenekleri(aspect?: string, defaultSize?: string): { value: string; label: string }[] {
  const temel = aspect === '21:9'
    ? [
        { value: '1920x804', label: '1080p (1920×804)' },
        { value: '3840x1608', label: '4K (3840×1608)' },
      ]
    : aspect === '9:16'
      ? [
          { value: '1080x1920', label: '1080p Dikey (1080×1920)' },
          { value: '2160x3840', label: '4K Dikey (2160×3840)' },
        ]
      : [
          { value: '1920x1080', label: '1080p (1920×1080)' },
          { value: '2560x1440', label: '1440p / 2K (2560×1440)' },
          { value: '3840x2160', label: '4K (3840×2160)' },
        ];
  if (defaultSize && !temel.some((s) => s.value === defaultSize)) {
    return [{ value: defaultSize, label: defaultSize }, ...temel];
  }
  return temel;
}

function cozunurlukEtiketi(size: string): string {
  const uzun = Math.max(...size.split('x').map(Number));
  return uzun >= 3840 ? '4k' : uzun >= 2560 ? '1440p' : '1080p';
}

export function MasterEkrani({ slug, onDegisti }: EkranBilesenProps): JSX.Element {
  const enc = encodeURIComponent(slug);
  const [data, setData] = useState<MasterData | null>(null);
  const [yukleniyor, setYukleniyor] = useState(true);
  const [mesgul, setMesgul] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const [sourceRel, setSourceRel] = useState('');
  const [targetSize, setTargetSize] = useState('');
  const [engine, setEngine] = useState<'realesrgan' | 'optical' | 'hybrid'>('realesrgan');
  const [codec, setCodec] = useState<'hevc10' | 'prores' | 'h264'>('hevc10');
  const [loudnorm, setLoudnorm] = useState(true);

  const [previewPath, setPreviewPath] = useState('');
  const [qcSonuc, setQcSonuc] = useState<QcYaniti | null>(null);

  const aboneKapatRef = useRef<(() => void)[]>([]);

  const abonelikleriKapat = useCallback(() => {
    for (const kapat of aboneKapatRef.current) {
      kapat();
    }
    aboneKapatRef.current = [];
  }, []);

  useEffect(() => {
    setSourceRel('');
    setTargetSize('');
    setPreviewPath('');
    setQcSonuc(null);
    return () => abonelikleriKapat();
  }, [slug, abonelikleriKapat]);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const m = await jsonIstek<MasterData>(`/api/projects/${enc}/master`);
      setData(m);
      setTargetSize((onceki) => onceki || m.default_size || '3840x2160');
      setSourceRel(
        (onceki) =>
          onceki || m.masters?.[0]?.rel_path || m.rough_cuts?.[0]?.rel_path || m.clips_4k?.[0]?.rel_path || '',
      );
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Master verisi yüklenemedi');
    } finally {
      setYukleniyor(false);
    }
  }, [enc]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const iseAboneOl = useCallback(
    (jobId: string, basariMetni: string) => {
      if (typeof EventSource === 'undefined') return;
      const kapat = isGunluguneAboneOl(jobId, (ev) => {
        if (ev.type === 'done') {
          setBildirim(basariMetni);
          void yukle();
          onDegisti?.();
        } else if (ev.type === 'error') {
          setHata(ev.line || 'Master işi hata ile sonlandı.');
        }
      });
      aboneKapatRef.current.push(kapat);
    },
    [yukle, onDegisti],
  );

  const resolvedSize = targetSize || data?.default_size || '3840x2160';
  const secenekler = boyutSecenekleri(data?.aspect, data?.default_size);

  const camGibiMasterBaslat = async () => {
    if (!data) return;
    setMesgul('conform');
    setHata(null);
    setBildirim(null);
    try {
      const res = await jsonIstek<{ ok: boolean; job_id: string }>(
        `/api/projects/${enc}/master/conform`,
        {
          method: 'POST',
          body: JSON.stringify({ size: resolvedSize, engine, loudnorm }),
        },
      );
      setBildirim(`Take bazlı master (${resolvedSize}, ${engine}, LOOK=0) başlatıldı.`);
      if (res.job_id) {
        iseAboneOl(res.job_id, 'Take bazlı master hazır.');
      }
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Master başlatılamadı');
    } finally {
      setMesgul(null);
    }
  };

  const upscaleBaslat = async () => {
    if (!sourceRel || !data) return;
    setMesgul('upscale');
    setHata(null);
    setBildirim(null);
    try {
      const resTag = cozunurlukEtiketi(resolvedSize);
      const uzanti = codec === 'prores' ? '.mov' : '.mp4';
      const outRel = `08_teslim/masters/${slug}_${resTag}_${engine}_${codec}_LOOK0${uzanti}`;
      const isGpu = engine !== 'optical';
      let confirmToken: string | undefined;

      if (isGpu) {
        const dry = await jsonIstek<{ confirm_token: string }>(
          `/api/projects/${enc}/master/upscale`,
          {
            method: 'POST',
            body: JSON.stringify({
              in_rel_path: sourceRel,
              out_rel_path: outRel,
              size: resolvedSize,
              engine,
              codec,
              loudnorm,
              dry_run: true,
            }),
          },
        );
        confirmToken = dry.confirm_token;
      }

      const started = await jsonIstek<{ ok: boolean; job_id: string }>(
        `/api/projects/${enc}/master/upscale`,
        {
          method: 'POST',
          body: JSON.stringify({
            in_rel_path: sourceRel,
            out_rel_path: outRel,
            size: resolvedSize,
            engine,
            codec,
            loudnorm,
            dry_run: false,
            confirm_token: confirmToken,
          }),
        },
      );
      setBildirim(`4K / Master upscale (${resolvedSize}, ${codec}, LOOK=0) başlatıldı.`);
      if (started.job_id) {
        iseAboneOl(started.job_id, 'Master upscale tamamlandı.');
      }
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Master upscale başarısız');
    } finally {
      setMesgul(null);
    }
  };

  const qcCalistir = async () => {
    if (!sourceRel) return;
    setMesgul('qc');
    setHata(null);
    setBildirim(null);
    try {
      const res = await jsonIstek<QcYaniti>(`/api/projects/${enc}/master/qc`, {
        method: 'POST',
        body: JSON.stringify({
          rel_path: sourceRel,
          target_lufs: data?.target_lufs ?? -14,
          master: true,
        }),
      });
      setQcSonuc(res);
      setBildirim(res.ok ? 'Master QC geçti.' : 'Master QC uyarı/hata bildirdi.');
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Master QC başarısız');
    } finally {
      setMesgul(null);
    }
  };

  const finderAc = async (relPath: string) => {
    try {
      await finderdaAc(slug, relPath);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Finder açılamadı');
    }
  };

  const kaynakSecenekleri = [
    ...(data?.masters ?? []).map((m) => ({ rel_path: m.rel_path, label: m.rel_path })),
    ...(data?.rough_cuts ?? []).map((r) => ({ rel_path: r.rel_path, label: `Kaba Kurgu · ${r.name}` })),
  ];

  const tumDosyalar = [
    ...(data?.masters ?? []).map((m) => ({ ...m, tur: 'Master' })),
    ...(data?.clips_4k ?? []).map((c) => ({ ...c, tur: '4K' })),
    ...(data?.rough_cuts ?? []).map((r) => ({ ...r, tur: 'Kaba Kurgu' })),
  ].filter((f, idx, arr) => arr.findIndex((x) => x.rel_path === f.rel_path) === idx);

  const aktifOnizleme =
    tumDosyalar.find((f) => f.rel_path === previewPath) ?? tumDosyalar[0] ?? null;

  if (yukleniyor && !data) {
    return (
      <section className="studyo-bolum" aria-label="Master ekranı">
        <div className="card">
          <p className="muted">Master verisi yükleniyor...</p>
        </div>
      </section>
    );
  }

  return (
    <>
    <section className="studyo-bolum" aria-label="Master ekranı">
      <div className="panel-baslik">
        <div>
          <h2>Master ve 4K Yükseltme</h2>
          <p className="sub">
            DaVinci Resolve için temiz LOOK=0 Rec.709 master, 10-bit HEVC / ProRes / H.264 çıkışı ve -14 LUFS QC metrikleri.
          </p>
        </div>
        <button
          type="button"
          className="btn small"
          disabled={yukleniyor || mesgul !== null}
          onClick={() => void yukle()}
        >
          Yenile
        </button>
      </div>

      {hata && (
        <div className="uyari-kutu bad-kutu" role="alert">
          {hata}
        </div>
      )}
      {bildirim && (
        <div className="uyari-kutu ok-kutu" role="status">
          {bildirim}
        </div>
      )}
      {data?.draft_takes_warning && (
        <div className="uyari-kutu" role="alert">
          {data.draft_takes_warning}
        </div>
      )}

      <div className="stats">
        <div className="stat">
          <span className="kucuk muted">En-Boy / Çözünürlük</span>
          <b>
            {data?.aspect || '16:9'} · {resolvedSize}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Renk ve Look Kilidi</span>
          <b>
            {data?.color_standard || 'Rec.709'} · LOOK={data?.look ?? 0}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Yayın Ses Hedefi</span>
          <b>{data?.target_lufs ?? -14} LUFS</b>
        </div>
      </div>

      <article className="card calisma-form" aria-label="Master parametreleri">
        <div className="panel-baslik">
          <strong>Master ve 4K Upscale Ayarları</strong>
          <div className="row">
            <button
              type="button"
              className="btn small"
              disabled={mesgul !== null || !sourceRel}
              onClick={() => void qcCalistir()}
            >
              {mesgul === 'qc' ? 'Ölçülüyor...' : 'QC Kontrol (-14 LUFS)'}
            </button>
            <button
              type="button"
              className="btn small"
              disabled={mesgul !== null || !sourceRel}
              onClick={() => void upscaleBaslat()}
            >
              {mesgul === 'upscale' ? 'Başlatılıyor...' : 'Seçili Videoyu Yükselt'}
            </button>
            <button
              type="button"
              className="btn main"
              disabled={mesgul !== null || !data}
              onClick={() => void camGibiMasterBaslat()}
            >
              {mesgul === 'conform' ? 'Başlatılıyor...' : '4K Master Üret (Take Bazlı)'}
            </button>
          </div>
        </div>

        <div className="grid2">
          <div>
            <label className="alan-etiket" htmlFor="master-kaynak">
              Kaynak Video
            </label>
            <select
              id="master-kaynak"
              className="giris mono"
              value={sourceRel}
              onChange={(e) => setSourceRel(e.target.value)}
            >
              {kaynakSecenekleri.length === 0 && <option value="">Kaynak video bulunamadı</option>}
              {kaynakSecenekleri.map((opt) => (
                <option key={opt.rel_path} value={opt.rel_path}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="alan-etiket" htmlFor="master-boyut">
              Hedef Çözünürlük
            </label>
            <select
              id="master-boyut"
              className="giris mono"
              value={resolvedSize}
              onChange={(e) => setTargetSize(e.target.value)}
            >
              {secenekler.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="alan-etiket" htmlFor="master-motor">
              Yükseltme Motoru
            </label>
            <select
              id="master-motor"
              className="giris"
              value={engine}
              onChange={(e) => setEngine(e.target.value as 'realesrgan' | 'optical' | 'hybrid')}
            >
              <option value="realesrgan">AI · Real-ESRGAN (Önerilen)</option>
              <option value="optical">Optik (Lanczos, AI yok)</option>
              <option value="hybrid">Hibrit (%55 optik)</option>
            </select>
          </div>

          <div>
            <label className="alan-etiket" htmlFor="master-codec">
              Codec
            </label>
            <select
              id="master-codec"
              className="giris"
              value={codec}
              onChange={(e) => setCodec(e.target.value as 'hevc10' | 'prores' | 'h264')}
            >
              <option value="hevc10">10-bit HEVC (hvc1)</option>
              <option value="prores">Apple ProRes 422 HQ</option>
              <option value="h264">H.264 8-bit Rec.709</option>
            </select>
          </div>
        </div>

        <label className="onay-satir">
          <input
            type="checkbox"
            checked={loudnorm}
            onChange={(e) => setLoudnorm(e.target.checked)}
          />
          <span>-14 LUFS ses normalizasyonu (loudnorm) uygula</span>
        </label>
      </article>

      {qcSonuc && (
        <article className="card calisma-form" aria-label="Master QC metrikleri">
          <div className="panel-baslik">
            <strong>Master QC Metrikleri</strong>
            <span className={`rozet ${qcSonuc.ok ? 'ok' : 'bad'}`}>
              {qcSonuc.ok ? 'Geçti' : `Uyarı / Hata (kod ${qcSonuc.exit_code})`}
            </span>
          </div>
          <pre className="gunluk-icerik">
            {qcSonuc.output || qcSonuc.stderr || 'QC çıktısı boş.'}
          </pre>
        </article>
      )}

      <article className="card calisma-form" aria-label="Master dosyaları ve önizleme">
        <div className="panel-baslik">
          <strong>Mevcut Master Dosyaları ({tumDosyalar.length})</strong>
          {aktifOnizleme && (
            <button
              type="button"
              className="btn small"
              onClick={() => void finderAc(aktifOnizleme.rel_path)}
            >
              Finder&apos;da Aç
            </button>
          )}
        </div>

        {aktifOnizleme ? (
          <div className="take">
            <video
              key={aktifOnizleme.rel_path}
              controls
              src={mediaUrl(slug, aktifOnizleme.rel_path)}
              aria-label={`Master önizleme: ${aktifOnizleme.name}`}
            />
            <span className="tag mono">{aktifOnizleme.name}</span>
          </div>
        ) : (
          <p className="kucuk muted">Henüz master veya 4K video dosyası bulunmuyor.</p>
        )}

        {tumDosyalar.length > 0 && (
          <div className="is-listesi">
            {tumDosyalar.map((f) => (
              <div key={f.rel_path} className="is-satir">
                <span className="rozet">{f.tur}</span>
                <span className="is-bilgi mono kucuk">
                  {f.rel_path}
                  {f.size_mb != null ? ` · ${f.size_mb} MB` : ''}
                </span>
                <button
                  type="button"
                  className={`btn small${aktifOnizleme?.rel_path === f.rel_path ? ' main' : ''}`}
                  onClick={() => setPreviewPath(f.rel_path)}
                >
                  Önizle
                </button>
                <button
                  type="button"
                  className="btn small"
                  onClick={() => void finderAc(f.rel_path)}
                >
                  Finder
                </button>
              </div>
            ))}
          </div>
        )}
      </article>
    </section>
    <MasterEskiGorunum slug={slug} onDegisti={onDegisti} />
    </>
  );
}
