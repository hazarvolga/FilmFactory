import { useCallback, useEffect, useState, type JSX } from 'react';
import { isGunluguneAboneOl, mediaUrl } from '../api';

export interface EkranBilesenProps {
  slug: string;
  onDegisti?: () => void;
}

interface KeyframeAday {
  rel_path: string;
  name: string;
  active: boolean;
}

interface PlanGates {
  bakis_yonu: boolean;
  anatomi: boolean;
  fizik: boolean;
}

interface StoryboardPlan {
  id: string;
  scene: number | null;
  priority: string;
  engine: string;
  size: string;
  angle: string;
  move: string;
  duration_s: number;
  purpose: string;
  emotion: string;
  start_state: string;
  action: string;
  location?: string;
  keyframe: string | null;
  keyframe_size?: string | null;
  keyframe_layer?: string | null;
  candidates: KeyframeAday[];
  gates: PlanGates;
  approval_status?: 'ok' | 'eksik' | 'bayat' | null;
}

interface KapiSorun {
  ad: string;
  sorun: string;
}

interface OnayVerisi {
  zorunlu?: boolean;
  kapilar?: KapiSorun[];
  closed_gates?: KapiSorun[];
  warnings?: KapiSorun[];
  kaynak?: { storyboard?: string };
  kilit_uyarisi?: string;
}

interface StoryboardVerisi {
  slug: string;
  aspect: string;
  fps: number;
  shots: StoryboardPlan[];
  boards: { name: string; rel_path: string }[];
  animatics: { name: string; rel_path: string; mtime?: number }[];
  approvals?: OnayVerisi;
}

interface NiyetKart {
  soz?: string;
  plan_turu?: string;
  asil_an?: string;
  baslangic?: string;
  bitis?: string;
  ses_olayi?: string;
  kesilemez?: boolean;
}

interface NiyetPlan {
  id: string;
  card: NiyetKart | null;
  question: string;
  state: string;
}

interface NiyetOzeti {
  zorunlu: boolean;
  shots: NiyetPlan[];
  niyet_gate?: KapiSorun | null;
}

interface KeyframeDryRun {
  shot_id: string;
  katman: 'taslak' | 'orta' | 'kilit';
  confirm_token: string;
  seed: number;
  stdout: string;
}

const NIYET_DURUM: Record<string, { etiket: string; sinif: string }> = {
  ok: { etiket: 'Niyet onaylı', sinif: 'ok' },
  eksik: { etiket: 'Soru bekliyor', sinif: 'vurgu' },
  onaysiz: { etiket: 'Onay bekliyor', sinif: 'vurgu' },
  bayat: { etiket: 'Yeniden onay', sinif: 'bad' },
  yok: { etiket: 'Kart yok', sinif: '' },
};

async function istekJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  const text = await resp.text();
  let veri: Record<string, unknown> = {};
  try {
    veri = text ? (JSON.parse(text) as Record<string, unknown>) : {};
  } catch {
    veri = { detail: text };
  }
  if (!resp.ok) {
    throw new Error(typeof veri.detail === 'string' && veri.detail.trim() ? veri.detail.trim() : `HTTP ${resp.status}`);
  }
  return veri as T;
}

export function StoryboardEkrani({ slug, onDegisti, ilkPlan, onPlanSec }: EkranBilesenProps & {
  ilkPlan?: string;
  onPlanSec?: (id: string) => void;
}): JSX.Element {
  const [storyboard, setStoryboard] = useState<StoryboardVerisi | null>(null);
  const [niyet, setNiyet] = useState<NiyetOzeti | null>(null);
  const [onaylar, setOnaylar] = useState<OnayVerisi | null>(null);
  const [seciliPlanId, setSeciliPlanId] = useState(ilkPlan ?? '');
  const [yukleniyor, setYukleniyor] = useState(true);
  const [islem, setIslem] = useState<string | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [bildirim, setBildirim] = useState<string | null>(null);

  const [kilitNot, setKilitNot] = useState('');
  const [niyetSoz, setNiyetSoz] = useState('');
  const [niyetYanit, setNiyetYanit] = useState('');
  const [niyetOnayNot, setNiyetOnayNot] = useState('');
  const [kfKatman, setKfKatman] = useState<'taslak' | 'orta' | 'kilit'>('taslak');
  const [kfOnizleme, setKfOnizleme] = useState<KeyframeDryRun | null>(null);
  const [gunluk, setGunluk] = useState<string[]>([]);

  const base = `/api/projects/${encodeURIComponent(slug)}`;

  const yukle = useCallback(async () => {
    setYukleniyor(true);
    setHata(null);
    try {
      const [sb, nt, ap] = await Promise.all([
        istekJson<StoryboardVerisi>(`${base}/storyboard`),
        istekJson<NiyetOzeti>(`${base}/intent`).catch(() => null),
        istekJson<OnayVerisi>(`${base}/approvals`).catch(() => null),
      ]);
      setStoryboard(sb);
      setNiyet(nt);
      setOnaylar(ap ?? sb.approvals ?? null);
      setSeciliPlanId((onceki) => {
        if (onceki && sb.shots.some((s) => s.id === onceki)) return onceki;
        return sb.shots[0]?.id ?? '';
      });
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Storyboard verisi okunamadı.');
    } finally {
      setYukleniyor(false);
    }
  }, [base]);

  useEffect(() => {
    void yukle();
  }, [yukle]);

  const seciliPlan = storyboard?.shots.find((s) => s.id === seciliPlanId) ?? storyboard?.shots[0] ?? null;
  const seciliNiyet = niyet?.shots.find((s) => s.id === seciliPlan?.id) ?? null;

  const sbKapi = (onaylar?.kapilar ?? []).find((k) => k.ad === 'storyboard');
  const kilitAcik = Boolean(sbKapi) && !sbKapi?.sorun;

  const adaySec = async (shotId: string, relPath: string) => {
    setIslem('aday');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ storyboard?: StoryboardVerisi }>(
        `${base}/shots/${encodeURIComponent(shotId)}/gate`,
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ keyframe: relPath }),
        },
      );
      if (res.storyboard) {
        setStoryboard(res.storyboard);
        if (res.storyboard.approvals) setOnaylar(res.storyboard.approvals);
      }
      setBildirim(`${shotId} için aktif keyframe güncellendi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Keyframe adayı seçilemedi.');
    } finally {
      setIslem(null);
    }
  };

  const kapiIsaretle = async (shot: StoryboardPlan, alan: keyof PlanGates, deger: boolean) => {
    setIslem('kapi');
    setHata(null);
    setBildirim(null);
    const yeniGates: PlanGates = { ...shot.gates, [alan]: deger };
    try {
      const res = await istekJson<{ storyboard?: StoryboardVerisi }>(
        `${base}/shots/${encodeURIComponent(shot.id)}/gate`,
        {
          method: 'PATCH',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ gates: yeniGates }),
        },
      );
      if (res.storyboard) {
        setStoryboard(res.storyboard);
        if (res.storyboard.approvals) setOnaylar(res.storyboard.approvals);
      }
      setBildirim(`${shot.id} göz denetimi güncellendi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Göz denetimi kaydedilemedi.');
    } finally {
      setIslem(null);
    }
  };

  const keyframeOnizle = async (shotId: string) => {
    setIslem('kf-dry');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ confirm_token: string; seed: number; stdout?: string }>(
        `${base}/keyframes/generate`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ shot_id: shotId, katman: kfKatman, dry_run: true }),
        },
      );
      setKfOnizleme({
        shot_id: shotId,
        katman: kfKatman,
        confirm_token: res.confirm_token,
        seed: res.seed,
        stdout: res.stdout ?? '',
      });
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Keyframe önizlemesi alınamadı.');
    } finally {
      setIslem(null);
    }
  };

  const keyframeBaslat = async () => {
    if (!kfOnizleme) return;
    setIslem('kf-run');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ job_id: string }>(`${base}/keyframes/generate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          shot_id: kfOnizleme.shot_id,
          katman: kfOnizleme.katman,
          seed: kfOnizleme.seed,
          dry_run: false,
          confirm_token: kfOnizleme.confirm_token,
        }),
      });
      setKfOnizleme(null);
      setBildirim(`Keyframe üretimi başlatıldı (İş: ${res.job_id}).`);
      setGunluk([`İş başlatıldı: ${res.job_id}`]);
      if (typeof EventSource !== 'undefined') {
        isGunluguneAboneOl(res.job_id, (ev) => {
          if (ev.line) setGunluk((onceki) => [...onceki.slice(-30), ev.line!]);
          if (ev.type === 'done') {
            void yukle();
            onDegisti?.();
          }
        });
      }
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Keyframe üretimi başlatılamadı.');
    } finally {
      setIslem(null);
    }
  };

  const paftaOlustur = async () => {
    setIslem('pafta');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ job_id: string }>(`${base}/storyboard/board`, {
        method: 'POST',
      });
      setBildirim(`Storyboard paftası oluşturuluyor (İş: ${res.job_id}).`);
      setGunluk([`Pafta işi başlatıldı: ${res.job_id}`]);
      if (typeof EventSource !== 'undefined') {
        isGunluguneAboneOl(res.job_id, (ev) => {
          if (ev.line) setGunluk((onceki) => [...onceki.slice(-30), ev.line!]);
          if (ev.type === 'done') {
            void yukle();
            onDegisti?.();
          }
        });
      }
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Pafta oluşturulamadı.');
    } finally {
      setIslem(null);
    }
  };

  const niyetYaz = async (shotId: string, yeniden: boolean) => {
    if (!niyetSoz.trim()) return;
    setIslem('niyet-yaz');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ intent?: NiyetOzeti }>(
        `${base}/shots/${encodeURIComponent(shotId)}/intent`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ soz: niyetSoz.trim(), yeniden }),
        },
      );
      if (res.intent) setNiyet(res.intent);
      setNiyetSoz('');
      setBildirim(`${shotId} plan niyeti kaydedildi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Plan niyeti yazılamadı.');
    } finally {
      setIslem(null);
    }
  };

  const niyetYanitla = async (shotId: string) => {
    if (!niyetYanit.trim()) return;
    setIslem('niyet-duzelt');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<{ intent?: NiyetOzeti }>(
        `${base}/shots/${encodeURIComponent(shotId)}/intent/correct`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ soz: niyetYanit.trim() }),
        },
      );
      if (res.intent) setNiyet(res.intent);
      setNiyetYanit('');
      setBildirim(`${shotId} plan niyeti güncellendi.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Plan niyeti güncellenemedi.');
    } finally {
      setIslem(null);
    }
  };

  const niyetOnayla = async (shotId: string) => {
    if (!niyetOnayNot.trim()) return;
    setIslem('niyet-onay');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<NiyetOzeti>(`${base}/approvals/niyet`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ shot_id: shotId, note: niyetOnayNot.trim() }),
      });
      setNiyet(res);
      setNiyetOnayNot('');
      setBildirim(`${shotId} plan niyeti onaylandı.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Plan niyeti onaylanamadı.');
    } finally {
      setIslem(null);
    }
  };

  const niyetGeriAl = async (shotId: string) => {
    setIslem('niyet-geri');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<NiyetOzeti>(
        `${base}/approvals/niyet/${encodeURIComponent(shotId)}`,
        { method: 'DELETE' },
      );
      setNiyet(res);
      setBildirim(`${shotId} niyet onayı geri alındı.`);
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Niyet onayı geri alınamadı.');
    } finally {
      setIslem(null);
    }
  };

  const storyboardOnayla = async () => {
    if (!kilitNot.trim()) return;
    setIslem('kilit1-onay');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<OnayVerisi>(`${base}/approvals/storyboard`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ note: kilitNot.trim() }),
      });
      setOnaylar(res);
      setKilitNot('');
      setBildirim(
        res.kilit_uyarisi
          ? `Kilit 1 onaylandı. Uyarı: ${res.kilit_uyarisi}`
          : 'Kilit 1 (Storyboard) yönetmen onayı kaydedildi.',
      );
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kilit 1 onayı kaydedilemedi.');
    } finally {
      setIslem(null);
    }
  };

  const storyboardGeriAl = async () => {
    setIslem('kilit1-geri');
    setHata(null);
    setBildirim(null);
    try {
      const res = await istekJson<OnayVerisi>(`${base}/approvals/storyboard`, {
        method: 'DELETE',
      });
      setOnaylar(res);
      setBildirim('Kilit 1 (Storyboard) onayı geri alındı.');
      onDegisti?.();
    } catch (err: unknown) {
      setHata(err instanceof Error ? err.message : 'Kilit 1 onayı geri alınamadı.');
    } finally {
      setIslem(null);
    }
  };

  if (yukleniyor && !storyboard) {
    return (
      <div className="card">
        <p className="muted">Storyboard yükleniyor...</p>
      </div>
    );
  }

  const planlar = storyboard?.shots ?? [];
  const kfHazir = planlar.filter((p) => Boolean(p.keyframe)).length;
  const niyetOnayli = (niyet?.shots ?? []).filter((s) => s.state === 'ok').length;

  return (
    <section className="studyo-bolum calisma-alani" aria-label="Storyboard çalışma alanı">
      <div className="panel-baslik">
        <div>
          <strong>Storyboard ve Plan Niyetleri</strong>
          <div className="kucuk mono muted">
            {storyboard?.aspect ?? '16:9'} · {storyboard?.fps ?? 24} fps · {planlar.length} plan
          </div>
        </div>
        <div className="row">
          <button
            type="button"
            className="btn small"
            disabled={islem !== null}
            onClick={() => void paftaOlustur()}
          >
            {islem === 'pafta' ? 'Pafta hazırlanıyor...' : 'Pafta oluştur'}
          </button>
          <button
            type="button"
            className="btn small"
            disabled={yukleniyor || islem !== null}
            onClick={() => void yukle()}
          >
            Yenile
          </button>
        </div>
      </div>

      {hata && <div className="uyari-kutu bad-kutu">{hata}</div>}
      {bildirim && <div className="uyari-kutu ok-kutu">{bildirim}</div>}

      <div className="stats stats4">
        <div className="stat">
          <span className="kucuk muted">Plan sayısı</span>
          <b>{planlar.length}</b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Keyframe hazır</span>
          <b>
            {kfHazir} / {planlar.length}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Niyet onaylı</span>
          <b>
            {niyetOnayli} / {planlar.length}
          </b>
        </div>
        <div className="stat">
          <span className="kucuk muted">Kilit 1 (Storyboard)</span>
          <b className={kilitAcik ? 'ok' : ''}>{kilitAcik ? 'Onaylı' : 'Bekliyor'}</b>
        </div>
      </div>

      <div className="card calisma-form">
        <div className="panel-baslik">
          <div>
            <strong>Kilit 1 · Storyboard Yönetmen Onayı</strong>
            <div className="kucuk muted">
              {kilitAcik
                ? 'Storyboard kapısı açık. Çekime geçilebilir.'
                : sbKapi?.sorun || 'Storyboard paftası ve plan kareleri gözden geçirildikten sonra onaylayın.'}
            </div>
          </div>
          <span className={`rozet ${kilitAcik ? 'ok' : 'vurgu'}`}>
            {kilitAcik ? 'Onaylı' : 'Onay bekliyor'}
          </span>
        </div>

        {kilitAcik ? (
          <div className="row">
            <button
              type="button"
              className="btn small tehlike"
              disabled={islem !== null}
              onClick={() => void storyboardGeriAl()}
            >
              Kilit 1 onayını geri al
            </button>
          </div>
        ) : (
          <div className="row">
            <input
              className="giris"
              style={{ flex: 1, minWidth: 220 }}
              aria-label="Storyboard onay notu"
              placeholder="Yönetmen onay notu (ör. Kareler ve akış tutarlı, çekime geçilsin)"
              value={kilitNot}
              onChange={(e) => setKilitNot(e.target.value)}
            />
            <button
              type="button"
              className="btn main"
              disabled={!kilitNot.trim() || islem !== null}
              onClick={() => void storyboardOnayla()}
            >
              Storyboard&apos;u onayla (Kilit 1)
            </button>
          </div>
        )}
      </div>

      {(storyboard?.boards ?? []).length > 0 && (
        <div className="card calisma-form">
          <div className="panel-baslik">
            <strong>Storyboard Tahtası Önizlemesi</strong>
            <span className="kucuk muted">{storyboard?.boards.length} sayfa</span>
          </div>
          <div className="grid2">
            {(storyboard?.boards ?? []).map((b) => (
              <div className="sonuc" key={b.rel_path}>
                <img src={mediaUrl(slug, b.rel_path)} alt={b.name} />
                <div className="kucuk mono muted ust-bosluk">{b.name}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {planlar.length === 0 ? (
        <div className="card">
          <p className="muted">Henüz shotlist.json içinde plan bulunmuyor.</p>
        </div>
      ) : (
        <div className="pano-izgara">
          <div className="card calisma-form">
            <strong>Plan Listesi (Shotlist)</strong>
            <div className="proje-listesi">
              {planlar.map((plan) => {
                const aktif = plan.id === seciliPlan?.id;
                const ntPlan = niyet?.shots.find((n) => n.id === plan.id);
                const ntEtiket = ntPlan ? NIYET_DURUM[ntPlan.state] : null;
                const kapiTamam = plan.gates.bakis_yonu && plan.gates.anatomi && plan.gates.fizik;
                return (
                  <button
                    key={plan.id}
                    type="button"
                    className="pick"
                    aria-checked={aktif}
                    onClick={() => {
                      setSeciliPlanId(plan.id);
                      setKfOnizleme(null);
                    }}
                  >
                    <div className="cap">
                      <div className="panel-baslik">
                        <span className="name mono">{plan.id}</span>
                        <span className="row">
                          <span className="rozet">{plan.engine}</span>
                          <span className={`rozet ${kapiTamam ? 'ok' : ''}`}>
                            {plan.keyframe ? (kapiTamam ? 'Kare tamam' : 'Kare var') : 'Kare yok'}
                          </span>
                          {ntEtiket && (
                            <span className={`rozet ${ntEtiket.sinif}`}>{ntEtiket.etiket}</span>
                          )}
                        </span>
                      </div>
                      <div className="kucuk muted ust-bosluk">
                        {plan.purpose || plan.start_state || 'Plan açıklaması yok'} ·{' '}
                        <span className="mono">{plan.duration_s} sn</span>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {seciliPlan && (
            <div className="card calisma-form">
              <div className="panel-baslik">
                <div>
                  <strong className="mono">{seciliPlan.id}</strong>
                  <div className="kucuk muted">
                    {seciliPlan.size || 'Kadraj yok'} · {seciliPlan.angle || 'Açı yok'} ·{' '}
                    {seciliPlan.move || 'Hareket yok'} · {seciliPlan.duration_s} sn
                  </div>
                </div>
                <span className="rozet vurgu">{seciliPlan.priority}</span>
              </div>

              {seciliPlan.keyframe ? (
                <div className="take">
                  <img
                    src={mediaUrl(slug, seciliPlan.keyframe)}
                    alt={`${seciliPlan.id} aktif keyframe`}
                  />
                  <span className="tag mono">
                    {seciliPlan.keyframe_layer ?? 'kare'}
                    {seciliPlan.keyframe_size ? ` · ${seciliPlan.keyframe_size}` : ''}
                  </span>
                </div>
              ) : (
                <div className="uyari-kutu">Bu plan için henüz keyframe görseli üretilmemiş.</div>
              )}

              <div className="alt-kart card">
                <strong>3 Maddelik Göz Denetimi</strong>
                <div className="row">
                  <label className="onay-satir">
                    <input
                      type="checkbox"
                      checked={seciliPlan.gates.bakis_yonu}
                      disabled={islem !== null}
                      onChange={(e) => void kapiIsaretle(seciliPlan, 'bakis_yonu', e.target.checked)}
                    />
                    <span>Bakış yönü</span>
                  </label>
                  <label className="onay-satir">
                    <input
                      type="checkbox"
                      checked={seciliPlan.gates.anatomi}
                      disabled={islem !== null}
                      onChange={(e) => void kapiIsaretle(seciliPlan, 'anatomi', e.target.checked)}
                    />
                    <span>Anatomi</span>
                  </label>
                  <label className="onay-satir">
                    <input
                      type="checkbox"
                      checked={seciliPlan.gates.fizik}
                      disabled={islem !== null}
                      onChange={(e) => void kapiIsaretle(seciliPlan, 'fizik', e.target.checked)}
                    />
                    <span>Fizik / ışık</span>
                  </label>
                </div>
              </div>

              {seciliPlan.candidates.length > 0 && (
                <div>
                  <span className="alan-etiket">
                    Keyframe Adayları ({seciliPlan.candidates.length})
                  </span>
                  <div className="grid2">
                    {seciliPlan.candidates.map((aday) => (
                      <button
                        key={aday.rel_path}
                        type="button"
                        className="pick"
                        aria-checked={aday.active}
                        disabled={islem !== null}
                        onClick={() => void adaySec(seciliPlan.id, aday.rel_path)}
                      >
                        <img src={mediaUrl(slug, aday.rel_path)} alt={aday.name} />
                        <div className="cap">
                          <div className="name mono kucuk">{aday.name}</div>
                          <div className="kucuk muted">
                            {aday.active ? 'Aktif kare' : 'Seçmek için tıklayın'}
                          </div>
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <div className="alt-kart card">
                <div className="panel-baslik">
                  <strong>Keyframe Üret</strong>
                  <div className="row">
                    <select
                      className="giris"
                      style={{ width: 'auto' }}
                      aria-label="Keyframe katmanı"
                      value={kfKatman}
                      onChange={(e) => setKfKatman(e.target.value as 'taslak' | 'orta' | 'kilit')}
                    >
                      <option value="taslak">Taslak</option>
                      <option value="orta">Orta</option>
                      <option value="kilit">Kilit</option>
                    </select>
                    <button
                      type="button"
                      className="btn small"
                      disabled={islem !== null}
                      onClick={() => void keyframeOnizle(seciliPlan.id)}
                    >
                      Önizle (Dry-Run)
                    </button>
                  </div>
                </div>
                {kfOnizleme && kfOnizleme.shot_id === seciliPlan.id && (
                  <div className="calisma-form">
                    <div className="kucuk mono muted">
                      Katman: {kfOnizleme.katman} · Seed: {kfOnizleme.seed}
                    </div>
                    {kfOnizleme.stdout && (
                      <pre className="gunluk-icerik">{kfOnizleme.stdout}</pre>
                    )}
                    <div className="row">
                      <button
                        type="button"
                        className="btn main small"
                        disabled={islem !== null}
                        onClick={() => void keyframeBaslat()}
                      >
                        Keyframe üretimini başlat
                      </button>
                      <button
                        type="button"
                        className="btn ghost small"
                        onClick={() => setKfOnizleme(null)}
                      >
                        Vazgeç
                      </button>
                    </div>
                  </div>
                )}
              </div>

              <div className="alt-kart card">
                <div className="panel-baslik">
                  <strong>Plan Niyeti</strong>
                  {seciliNiyet && NIYET_DURUM[seciliNiyet.state] && (
                    <span className={`rozet ${NIYET_DURUM[seciliNiyet.state].sinif}`}>
                      {NIYET_DURUM[seciliNiyet.state].etiket}
                    </span>
                  )}
                </div>

                {seciliNiyet?.card ? (
                  <>
                    <p className="kucuk">&ldquo;{seciliNiyet.card.soz}&rdquo;</p>
                    <dl className="dna">
                      <dt>Plan türü</dt>
                      <dd>{seciliNiyet.card.plan_turu || '-'}</dd>
                      <dt>Asıl an</dt>
                      <dd>{seciliNiyet.card.asil_an || '-'}</dd>
                      <dt>İlk kare</dt>
                      <dd>{seciliNiyet.card.baslangic || '-'}</dd>
                      <dt>Son kare</dt>
                      <dd>{seciliNiyet.card.bitis || '-'}</dd>
                      <dt>Ses olayı</dt>
                      <dd>{seciliNiyet.card.ses_olayi || '-'}</dd>
                    </dl>

                    {seciliNiyet.question && (
                      <div className="uyari-kutu">
                        <div>{seciliNiyet.question}</div>
                        <div className="row ust-bosluk">
                          <input
                            className="giris"
                            style={{ flex: 1 }}
                            aria-label="Niyet sorusu yanıtı"
                            placeholder="Yanıtınızı yazın"
                            value={niyetYanit}
                            onChange={(e) => setNiyetYanit(e.target.value)}
                          />
                          <button
                            type="button"
                            className="btn small"
                            disabled={!niyetYanit.trim() || islem !== null}
                            onClick={() => void niyetYanitla(seciliPlan.id)}
                          >
                            Yanıtla
                          </button>
                        </div>
                      </div>
                    )}

                    {!seciliNiyet.question && seciliNiyet.state !== 'ok' && (
                      <div className="row">
                        <input
                          className="giris"
                          style={{ flex: 1 }}
                          aria-label="Niyet onay notu"
                          placeholder="Niyet onay notu"
                          value={niyetOnayNot}
                          onChange={(e) => setNiyetOnayNot(e.target.value)}
                        />
                        <button
                          type="button"
                          className="btn main small"
                          disabled={!niyetOnayNot.trim() || islem !== null}
                          onClick={() => void niyetOnayla(seciliPlan.id)}
                        >
                          Niyeti onayla
                        </button>
                      </div>
                    )}

                    {(seciliNiyet.state === 'ok' || seciliNiyet.state === 'bayat') && (
                      <div className="row">
                        <button
                          type="button"
                          className="btn small ghost"
                          disabled={islem !== null}
                          onClick={() => void niyetGeriAl(seciliPlan.id)}
                        >
                          Niyet onayını geri al
                        </button>
                      </div>
                    )}
                  </>
                ) : (
                  <div className="calisma-form">
                    <label className="alan-etiket" htmlFor={`niyet-soz-${seciliPlan.id}`}>
                      Planı kendi cümlenizle tarif edin
                    </label>
                    <textarea
                      id={`niyet-soz-${seciliPlan.id}`}
                      className="calisma-metin"
                      rows={3}
                      placeholder="Örn. Kamera yağmur altında istasyona yaklaşır; trenin farı sisin içinden belirir."
                      value={niyetSoz}
                      onChange={(e) => setNiyetSoz(e.target.value)}
                    />
                    <div className="row">
                      <button
                        type="button"
                        className="btn main small"
                        disabled={!niyetSoz.trim() || islem !== null}
                        onClick={() => void niyetYaz(seciliPlan.id, false)}
                      >
                        Niyet kartı yaz
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {gunluk.length > 0 && (
        <div className="gunluk-kutu">
          <span className="kucuk muted">İş günlüğü</span>
          <pre className="gunluk-icerik">{gunluk.join('\n')}</pre>
        </div>
      )}
    </section>
  );
}
