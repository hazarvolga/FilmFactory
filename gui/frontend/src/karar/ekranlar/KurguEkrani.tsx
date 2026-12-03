import { useCallback, useEffect, useRef, useState, type FormEvent, type JSX } from 'react';
import { KurguEskiGorunum } from './KurguEskiGorunum';
import { finderdaAc, isGunluguneAboneOl, mediaUrl } from '../api';
import type { Approvals, EditOverview, PickupListesi } from '../../types';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

interface ApprovalsYaniti extends Approvals {
  kilit_uyarisi?: string;
}

const VARSAYILAN_STILLER = [
  { id: 'menke', ad: 'Sally Menke' },
  { id: 'murch', ad: 'Walter Murch' },
  { id: 'schoonmaker', ad: 'Thelma Schoonmaker' },
  { id: 'walker', ad: 'Joe Walker' },
  { id: 'eisenstein', ad: 'Eisenstein' },
];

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

function resimKilidiAcikMi(approvals: Approvals | null): boolean {
  if (!approvals) return false;
  if (approvals.kaynak && 'picture_lock' in approvals.kaynak) {
    return Boolean((approvals.kaynak as { picture_lock?: string }).picture_lock);
  }
  const kapi = approvals.kapilar?.find(
    (k) => k.ad === 'picture_lock' || k.ad === 'picture-lock' || k.ad === 'kilit_2',
  );
  return Boolean(kapi && !kapi.sorun);
}

export function KurguEkrani({ slug, onDegisti }: EkranBilesenProps): JSX.Element {
  const enc = encodeURIComponent(slug);
  const [edit, setEdit] = useState<EditOverview | null>(null);
  const [pickupVerisi, setPickupVerisi] = useState<PickupListesi | null>(null);
  const [approvals, setApprovals] = useState<ApprovalsYaniti | null>(null);

  const [yukleniyor, setYukleniyor] = useState(true);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);
  const [kilitUyarisi, setKilitUyarisi] = useState<string | null>(null);

  const [previewPath, setPreviewPath] = useState('');
  const [stil, setStil] = useState('menke');
  const [katmanBindir, setKatmanBindir] = useState(false);
  const [muteClipAudio, setMuteClipAudio] = useState(true);

  const [kilitNotu, setKilitNotu] = useState('');
  const [mesgul, setMesgul] = useState<string | null>(null);

  const [pickupShot, setPickupShot] = useState('');
  const [pickupTur, setPickupTur] = useState('');
  const [pickupOncelik, setPickupOncelik] = useState('onemli');
  const [pickupSure, setPickupSure] = useState('3');
  const [pickupGerekce, setPickupGerekce] = useState('');

  const aboneKapatRef = useRef<(() => void)[]>([]);
  const ilkYuklendiRef = useRef(false);

  const abonelikleriKapat = useCallback(() => {
    for (const kapat of aboneKapatRef.current) {
      kapat();
    }
    aboneKapatRef.current = [];
  }, []);

  useEffect(() => {
    ilkYuklendiRef.current = false;
    setPreviewPath('');
    return () => abonelikleriKapat();
  }, [slug, abonelikleriKapat]);

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const [editRes, pickupRes, appRes] = await Promise.all([
        jsonIstek<EditOverview>(`/api/projects/${enc}/edit`),
        jsonIstek<PickupListesi>(`/api/projects/${enc}/pickup`).catch(() => null),
        jsonIstek<ApprovalsYaniti>(`/api/projects/${enc}/approvals`).catch(() => null),
      ]);
      setEdit(editRes);
      if (pickupRes) {
        setPickupVerisi(pickupRes);
        setPickupTur((onceki) => onceki || pickupRes.gecerli_coverage_turleri[0] || '');
        setPickupOncelik((onceki) => onceki || pickupRes.gecerli_oncelikler[0] || 'onemli');
      }
      if (appRes) setApprovals(appRes);

      if (!ilkYuklendiRef.current) {
        ilkYuklendiRef.current = true;
        setKatmanBindir((editRes.overlay_shots?.length ?? 0) > 0);
        const sesVar = (editRes.edit_json?.ses?.length ?? 0) > 0;
        const explicitMute = editRes.edit_json?.klip_sesi_db === null;
        setMuteClipAudio(explicitMute || sesVar);
        if (editRes.oneriler?.stil) {
          setStil(editRes.oneriler.stil);
        }
      }
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kurgu verisi yüklenemedi');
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
          setHata(ev.line || 'Kurgu işi hata ile sonlandı.');
        }
      });
      aboneKapatRef.current.push(kapat);
    },
    [yukle, onDegisti],
  );

  const secilileriAktar = async () => {
    setMesgul('sync');
    setHata(null);
    setBildirim(null);
    try {
      const res = await jsonIstek<{ synced: boolean; clip_count: number; edit: EditOverview }>(
        `/api/projects/${enc}/edit/sync-selected`,
        { method: 'POST' },
      );
      setEdit(res.edit);
      setBildirim(
        res.synced
          ? `${res.clip_count} seçili take zaman çizelgesine aktarıldı.`
          : 'Seçili take bulunamadı.',
      );
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Seçili take aktarılamadı');
    } finally {
      setMesgul(null);
    }
  };

  const kabaKurguCikar = async () => {
    setMesgul('rough');
    setHata(null);
    setBildirim(null);
    try {
      const res = await jsonIstek<{ ok: boolean; job_id: string }>(
        `/api/projects/${enc}/edit/rough`,
        {
          method: 'POST',
          body: JSON.stringify({
            render_yok: false,
            katman_bindir: katmanBindir,
            mute_clip_audio: muteClipAudio,
          }),
        },
      );
      setBildirim('Kaba kurgu + EDL/FCPXML üretimi başlatıldı.');
      if (res.job_id) {
        iseAboneOl(res.job_id, 'Kaba kurgu ve EDL/FCPXML hazır.');
      }
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kaba kurgu başlatılamadı');
    } finally {
      setMesgul(null);
    }
  };

  const kinetikKurguCalistir = async (mode: 'hareket' | 'anlar' | 'fragman' | 'ritim') => {
    setMesgul(`kinetic-${mode}`);
    setHata(null);
    setBildirim(null);
    try {
      const res = await jsonIstek<{ ok: boolean; job_id: string }>(
        `/api/projects/${enc}/edit/kinetic`,
        {
          method: 'POST',
          body: JSON.stringify({ mode, stil }),
        },
      );
      setBildirim(`Kinetik kurgu (${mode}) başlatıldı.`);
      if (res.job_id) {
        iseAboneOl(res.job_id, `Kinetik kurgu (${mode}) tamamlandı.`);
      }
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kinetik kurgu başlatılamadı');
    } finally {
      setMesgul(null);
    }
  };

  const resimKilidiOnayla = async (e: FormEvent) => {
    e.preventDefault();
    if (!kilitNotu.trim()) return;
    setMesgul('lock');
    setHata(null);
    setBildirim(null);
    setKilitUyarisi(null);
    try {
      const res = await jsonIstek<ApprovalsYaniti>(
        `/api/projects/${enc}/approvals/picture-lock`,
        {
          method: 'POST',
          body: JSON.stringify({ note: kilitNotu.trim() }),
        },
      );
      setApprovals(res);
      setKilitNotu('');
      if (res.kilit_uyarisi) setKilitUyarisi(res.kilit_uyarisi);
      setBildirim('Kilit 2 (Resim Kilidi) onaylandı.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Resim kilidi onaylanamadı');
    } finally {
      setMesgul(null);
    }
  };

  const resimKilidiGeriAl = async () => {
    setMesgul('unlock');
    setHata(null);
    setBildirim(null);
    setKilitUyarisi(null);
    try {
      const res = await jsonIstek<ApprovalsYaniti>(
        `/api/projects/${enc}/approvals/picture-lock`,
        { method: 'DELETE' },
      );
      setApprovals(res);
      if (res.kilit_uyarisi) setKilitUyarisi(res.kilit_uyarisi);
      setBildirim('Kilit 2 (Resim Kilidi) geri alındı.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Resim kilidi geri alınamadı');
    } finally {
      setMesgul(null);
    }
  };

  const pickupEkle = async (e: FormEvent) => {
    e.preventDefault();
    if (!pickupShot.trim() || !pickupGerekce.trim()) return;
    setMesgul('pickup-add');
    setHata(null);
    setBildirim(null);
    try {
      await jsonIstek(`/api/projects/${enc}/pickup`, {
        method: 'POST',
        body: JSON.stringify({
          kaynak_shot: pickupShot.trim(),
          coverage_turu: pickupTur || pickupVerisi?.gecerli_coverage_turleri[0] || '',
          gerekce: pickupGerekce.trim(),
          oncelik: pickupOncelik || 'onemli',
          hedef_sure_s: Number(pickupSure) || 3,
        }),
      });
      setPickupShot('');
      setPickupGerekce('');
      setBildirim('Pickup kaydı eklendi.');
      const guncel = await jsonIstek<PickupListesi>(`/api/projects/${enc}/pickup`);
      setPickupVerisi(guncel);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Pickup eklenemedi');
    } finally {
      setMesgul(null);
    }
  };

  const pickupDurumDegistir = async (pickupId: string, durum: string) => {
    setHata(null);
    try {
      await jsonIstek(`/api/projects/${enc}/pickup/${encodeURIComponent(pickupId)}`, {
        method: 'PUT',
        body: JSON.stringify({ durum }),
      });
      const guncel = await jsonIstek<PickupListesi>(`/api/projects/${enc}/pickup`);
      setPickupVerisi(guncel);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Pickup durumu güncellenemedi');
    }
  };

  const finderAc = async (relPath: string) => {
    try {
      await finderdaAc(slug, relPath);
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Finder açılamadı');
    }
  };

  const mp4ler = (edit?.exports ?? []).filter((ex) => ex.ext === 'mp4');
  const aktifVideo = mp4ler.find((m) => m.rel_path === previewPath) ?? mp4ler[0] ?? null;
  const klipler = edit?.edit_json?.klipler ?? [];
  const overlaySayisi = edit?.overlay_shots?.length ?? 0;
  const kilitli = resimKilidiAcikMi(approvals);
  const stilSecenekleri = edit?.oneriler?.stil_secenekleri ?? VARSAYILAN_STILLER;
  const pickups = pickupVerisi?.pickups ?? [];

  if (yukleniyor && !edit) {
    return (
      <section className="studyo-bolum" aria-label="Kurgu ekranı">
        <div className="card">
          <p className="muted">Kurgu verisi yükleniyor...</p>
        </div>
      </section>
    );
  }

  return (
    <>
    <section className="studyo-bolum" aria-label="Kurgu ekranı">
      <div className="panel-baslik">
        <div>
          <h2>Kurgu ve Resim Kilidi</h2>
          <p className="sub">
            Kaba ve kinetik kurgu çıktıları, ek çekim (pickup) kuyruğu ve Kilit 2 yönetmen onayı.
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
      {kilitUyarisi && (
        <div className="uyari-kutu" role="status">
          {kilitUyarisi}
        </div>
      )}

      <div className="stats">
        <div className="stat">
          <span className="kucuk muted">Zaman Çizelgesi</span>
          <b>{klipler.length} klip</b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Kurgu Çıktıları</span>
          <b>{edit?.exports?.length ?? 0} dosya</b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Kilit 2 (Resim Kilidi)</span>
          <b className={kilitli ? 'ok' : ''}>{kilitli ? 'Kilitli' : 'Açık'}</b>
        </div>
      </div>

      <article className="card calisma-form">
        <div className="panel-baslik">
          <strong>Kurgu Çıkarma</strong>
          <div className="row">
            <button
              type="button"
              className="btn small"
              disabled={mesgul !== null}
              onClick={() => void secilileriAktar()}
            >
              {mesgul === 'sync' ? 'Aktarılıyor...' : "Seçili take'lerden doldur"}
            </button>
            <button
              type="button"
              className="btn main"
              disabled={mesgul !== null}
              onClick={() => void kabaKurguCikar()}
            >
              {mesgul === 'rough' ? 'Başlatılıyor...' : 'Kaba Kurgu + EDL/FCPXML'}
            </button>
          </div>
        </div>

        <div className="row">
          <label className="onay-satir">
            <input
              type="checkbox"
              checked={katmanBindir}
              onChange={(e) => setKatmanBindir(e.target.checked)}
            />
            <span>
              Tipografi / katmanları bindir ({overlaySayisi} plan)
            </span>
          </label>
          <label className="onay-satir">
            <input
              type="checkbox"
              checked={muteClipAudio}
              onChange={(e) => setMuteClipAudio(e.target.checked)}
            />
            <span>AI klip sesini sustur</span>
          </label>
        </div>

        <div className="row">
          <div>
            <label className="alan-etiket" htmlFor="kurgu-stil">
              Kinetik ritim stili
            </label>
            <select
              id="kurgu-stil"
              className="giris"
              value={stil}
              onChange={(e) => setStil(e.target.value)}
            >
              {stilSecenekleri.map((st) => (
                <option key={st.id} value={st.id}>
                  {st.ad}
                </option>
              ))}
            </select>
          </div>
          <button
            type="button"
            className="btn small"
            disabled={mesgul !== null}
            onClick={() => void kinetikKurguCalistir('hareket')}
          >
            Hareket Analizi
          </button>
          <button
            type="button"
            className="btn small"
            disabled={mesgul !== null}
            onClick={() => void kinetikKurguCalistir('anlar')}
          >
            An Havuzu
          </button>
          <button
            type="button"
            className="btn small"
            disabled={mesgul !== null}
            onClick={() => void kinetikKurguCalistir('fragman')}
          >
            Kinetik Fragman
          </button>
        </div>
      </article>

      <article className="card calisma-form">
        <div className="panel-baslik">
          <strong>Kaba / Son Kurgu Önizlemesi</strong>
          {aktifVideo && (
            <button
              type="button"
              className="btn small"
              onClick={() => void finderAc(aktifVideo.rel_path)}
            >
              Finder&apos;da Aç
            </button>
          )}
        </div>

        {aktifVideo ? (
          <>
            <div className="take">
              <video
                key={aktifVideo.rel_path}
                controls
                src={mediaUrl(slug, aktifVideo.rel_path)}
                aria-label={`Kurgu önizleme: ${aktifVideo.name}`}
              />
              <span className="tag mono">{aktifVideo.name}</span>
            </div>
            {mp4ler.length > 1 && (
              <div className="sekme-seridi">
                {mp4ler.map((m) => (
                  <button
                    key={m.rel_path}
                    type="button"
                    className={`btn small${m.rel_path === aktifVideo.rel_path ? ' main' : ''}`}
                    onClick={() => setPreviewPath(m.rel_path)}
                  >
                    {m.name}
                  </button>
                ))}
              </div>
            )}
          </>
        ) : (
          <p className="muted">Henüz kurgu videosu üretilmedi. Yukarıdan kaba kurgu çıkarabilirsiniz.</p>
        )}

        {(edit?.exports?.length ?? 0) > 0 && (
          <div className="is-listesi">
            {edit?.exports.map((ex) => (
              <div key={ex.rel_path} className="is-satir">
                <span className="rozet mono">{ex.ext.toUpperCase()}</span>
                <span className="is-bilgi mono kucuk">{ex.rel_path}</span>
                {ex.miks_durum === 'bayat' && (
                  <span className="rozet bad">Miks bayat</span>
                )}
                <button
                  type="button"
                  className="btn small"
                  onClick={() => void finderAc(ex.rel_path)}
                >
                  Finder
                </button>
              </div>
            ))}
          </div>
        )}
      </article>

      <article className="card calisma-form" aria-label="Kilit 2 Resim Kilidi">
        <div className="panel-baslik">
          <strong>Kilit 2 — Resim Kilidi (Picture Lock)</strong>
          <span className={`rozet ${kilitli ? 'ok' : 'vurgu'}`}>
            {kilitli ? 'Kilitli' : 'Onay bekliyor'}
          </span>
        </div>
        <p className="kucuk muted adim-neden">
          Kurgu kesimleri ve plan sıralaması son hâline geldiğinde kendi sözünüzle kilitleyin; skor ve son miks bu kesime oturur.
        </p>

        {kilitli ? (
          <div className="row">
            <button
              type="button"
              className="btn tehlike"
              disabled={mesgul !== null}
              onClick={() => void resimKilidiGeriAl()}
            >
              {mesgul === 'unlock' ? 'Geri alınıyor...' : 'Resim Kilidini Geri Al'}
            </button>
          </div>
        ) : (
          <form className="row" onSubmit={(e) => void resimKilidiOnayla(e)}>
            <input
              className="giris"
              style={{ flex: 1, minWidth: 220 }}
              aria-label="Resim kilidi onay notu"
              placeholder="Yönetmen notunuz (örn. Kesim ve ritim tamam)"
              value={kilitNotu}
              onChange={(e) => setKilitNotu(e.target.value)}
            />
            <button
              type="submit"
              className="btn main"
              disabled={mesgul !== null || !kilitNotu.trim()}
            >
              {mesgul === 'lock' ? 'Onaylanıyor...' : 'Resim Kilidini Onayla'}
            </button>
          </form>
        )}
      </article>

      <article className="card calisma-form" aria-label="Pickup kuyruğu">
        <div className="panel-baslik">
          <strong>Pickup (Ek Çekim) Kuyruğu ({pickups.length})</strong>
        </div>

        <form className="row" onSubmit={(e) => void pickupEkle(e)}>
          <input
            className="giris mono"
            style={{ width: 130 }}
            aria-label="Kaynak plan"
            placeholder="Kaynak plan"
            value={pickupShot}
            onChange={(e) => setPickupShot(e.target.value)}
          />
          <select
            className="giris"
            style={{ width: 'auto' }}
            aria-label="Kapsama türü"
            value={pickupTur}
            onChange={(e) => setPickupTur(e.target.value)}
          >
            {(pickupVerisi?.gecerli_coverage_turleri ?? ['detay', 'reaksiyon', 'gecis']).map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <select
            className="giris"
            style={{ width: 'auto' }}
            aria-label="Öncelik"
            value={pickupOncelik}
            onChange={(e) => setPickupOncelik(e.target.value)}
          >
            {(pickupVerisi?.gecerli_oncelikler ?? ['kritik', 'onemli', 'opsiyonel']).map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
          <input
            className="giris mono"
            style={{ width: 76 }}
            type="number"
            min="0.5"
            step="0.5"
            aria-label="Hedef süre (sn)"
            value={pickupSure}
            onChange={(e) => setPickupSure(e.target.value)}
          />
          <input
            className="giris"
            style={{ flex: 1, minWidth: 180 }}
            aria-label="Pickup gerekçesi"
            placeholder="Neden gerekli?"
            value={pickupGerekce}
            onChange={(e) => setPickupGerekce(e.target.value)}
          />
          <button
            type="submit"
            className="btn main small"
            disabled={mesgul !== null || !pickupShot.trim() || !pickupGerekce.trim()}
          >
            Pickup Ekle
          </button>
        </form>

        {pickups.length === 0 ? (
          <p className="kucuk muted">Kuyrukta ek çekim (pickup) kaydı yok.</p>
        ) : (
          <div className="is-listesi">
            {pickups.map((p) => (
              <div key={p.pickup_id} className="is-satir">
                <span className="mono kucuk">{p.pickup_id}</span>
                <span className="is-bilgi kucuk muted">
                  {p.kaynak_shot} · {p.coverage_turu} · {p.oncelik} · {p.hedef_sure_s}s · {p.gerekce}
                </span>
                <select
                  className="giris"
                  style={{ width: 'auto' }}
                  aria-label={`${p.pickup_id} durumu`}
                  value={p.durum}
                  onChange={(e) => void pickupDurumDegistir(p.pickup_id, e.target.value)}
                >
                  {(pickupVerisi?.gecerli_durumlar ?? ['bekliyor', 'cekildi', 'kurguda', 'iptal']).map((d) => (
                    <option key={d} value={d}>
                      {d}
                    </option>
                  ))}
                </select>
              </div>
            ))}
          </div>
        )}
      </article>
    </section>
    <KurguEskiGorunum slug={slug} onDegisti={onDegisti} />
    </>
  );
}
