import { useState, type JSX } from 'react';
import { mediaUrl } from '../api';
import { SecimKartlari } from './SecimKartlari';

export type SecimKararTuru = 'look_oneri' | 'keyframes' | 'cekim' | 'dailies';

interface KeyframeAday {
  shot?: string;
  yol: string;
  secili?: boolean;
  sorunlar?: string[];
}

interface TakeKaydi {
  take: string;
  yol?: string;
  shot?: string;
  kapi?: string;
  katman?: string;
  karar?: string;
}

const KATMAN_ADLARI: Record<string, string> = {
  orta: 'Orta (960×544)',
  kilit: 'Kilit (1344×768)',
};

const TAKE_DURUMLARI = ['SECILDI', 'YEDEK', 'RED'] as const;

function dnaSatirlari(nesne: Record<string, unknown>): [string, string][] {
  const satirlar: [string, string][] = [];
  for (const [k, v] of Object.entries(nesne)) {
    if (v === null || v === undefined || v === '') continue;
    if (Array.isArray(v)) {
      const metin = v
        .filter((x) => x !== null && x !== undefined && x !== '')
        .map((x) => String(x))
        .join(', ');
      if (metin) satirlar.push([k, metin]);
    } else if (typeof v === 'object') {
      for (const [altK, altV] of dnaSatirlari(v as Record<string, unknown>)) {
        satirlar.push([altK, altV]);
      }
    } else {
      satirlar.push([k, String(v)]);
    }
  }
  return satirlar;
}

function dosyaAdi(yol: string): string {
  const parcalar = yol.split('/');
  return parcalar[parcalar.length - 1] || yol;
}

function LookSecimi({
  veri,
  gonderiliyor,
  onKarar,
}: {
  veri: Record<string, unknown>;
  gonderiliyor: boolean;
  onKarar: (v: Record<string, unknown>) => void;
}): JSX.Element {
  const [not, setNot] = useState('');
  const hamDna =
    veri.look_dna && typeof veri.look_dna === 'object' && !Array.isArray(veri.look_dna)
      ? (veri.look_dna as Record<string, unknown>)
      : null;
  const satirlar = hamDna ? dnaSatirlari(hamDna) : [];
  const temizNot = not.trim();
  const kapali = gonderiliyor || temizNot.length === 0;

  return (
    <section>
      <h2>Look DNA</h2>
      <p className="sub">
        Görsel anlatı profilini inceleyin. Kilitlerseniz sonraki kareler bu
        profile uyar.
      </p>
      <div className="card">
        {satirlar.length > 0 ? (
          <dl className="dna">
            {satirlar.map(([k, v], i) => (
              <div key={`${k}-${i}`} style={{ display: 'contents' }}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="muted" style={{ margin: 0 }}>
            Look DNA verisi bulunamadı.
          </p>
        )}
      </div>
      <input
        className="not"
        aria-label="Kilit notu"
        placeholder="Kilit notu zorunlu"
        value={not}
        onChange={(e) => setNot(e.target.value)}
      />
      <div className="row">
        <button
          className="btn main"
          type="button"
          disabled={kapali}
          onClick={() => {
            if (!kapali) onKarar({ karar: 'look_oneri', kilit_notu: temizNot });
          }}
        >
          Kilitle
        </button>
      </div>
    </section>
  );
}

function KeyframeSecimi({
  slug,
  veri,
  gonderiliyor,
  onKarar,
}: {
  slug: string;
  veri: Record<string, unknown>;
  gonderiliyor: boolean;
  onKarar: (v: Record<string, unknown>) => void;
}): JSX.Element {
  const adaylar = Array.isArray(veri.adaylar)
    ? (veri.adaylar as KeyframeAday[]).filter(
        (a) => a && typeof a.yol === 'string' && a.yol.length > 0,
      )
    : [];

  const ilkSecili = adaylar.find((a) => a.secili)?.yol ?? adaylar[0]?.yol ?? '';
  const [seciliYol, setSeciliYol] = useState(ilkSecili);
  const seciliAday = adaylar.find((a) => a.yol === seciliYol) ?? adaylar[0];
  const kapali = gonderiliyor || !seciliAday;

  return (
    <section>
      <h2>Keyframe Önerileri</h2>
      <p className="sub">
        Seçtiğiniz kare çekimin ilk karesi olarak kaydedilir.
      </p>
      {adaylar.length === 0 ? (
        <div className="card" style={{ marginBottom: 18 }}>
          <p className="bad" style={{ margin: 0 }}>
            Keyframe adayı bulunamadı.
          </p>
        </div>
      ) : (
        <div
          className="grid2 kf"
          role="radiogroup"
          aria-label="Keyframe seçimi"
          style={{ marginBottom: 18 }}
        >
          {adaylar.map((a) => {
            const ad = dosyaAdi(a.yol);
            const secili = seciliAday?.yol === a.yol;
            const sorunlar = Array.isArray(a.sorunlar) ? a.sorunlar : [];
            return (
              <button
                key={a.yol}
                type="button"
                className="pick"
                role="radio"
                aria-checked={secili}
                disabled={gonderiliyor}
                onClick={() => setSeciliYol(a.yol)}
              >
                <img src={mediaUrl(slug, a.yol)} alt={ad} />
                <div className="cap">
                  <div className="name">{a.shot ? `${a.shot}: ${ad}` : ad}</div>
                  {sorunlar.length > 0 && (
                    <div className="bad">{sorunlar.join('; ')}</div>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      )}
      <div className="row">
        <button
          className="btn main"
          type="button"
          disabled={kapali}
          onClick={() => {
            if (!seciliAday || gonderiliyor) return;
            onKarar({
              karar: 'keyframes',
              aday: seciliAday.yol,
              ...(seciliAday.shot ? { shot: seciliAday.shot } : {}),
            });
          }}
        >
          Seçili kareyle devam et
        </button>
      </div>
    </section>
  );
}

function CekimSecimi({
  veri,
  gonderiliyor,
  onKarar,
}: {
  veri: Record<string, unknown>;
  gonderiliyor: boolean;
  onKarar: (v: Record<string, unknown>) => void;
}): JSX.Element {
  const katmanlar =
    Array.isArray(veri.katmanlar) && veri.katmanlar.length > 0
      ? (veri.katmanlar as string[])
      : ['orta', 'kilit'];
  const [katman, setKatman] = useState(katmanlar[0] ?? 'orta');

  const butceDk =
    typeof veri.gpu_butcesi_dk === 'number' ? veri.gpu_butcesi_dk : null;
  const tahminHaritasi =
    veri.gpu_tahmin_dk && typeof veri.gpu_tahmin_dk === 'object'
      ? (veri.gpu_tahmin_dk as Record<string, unknown>)
      : null;
  const seciliTahmin =
    tahminHaritasi && typeof tahminHaritasi[katman] === 'number'
      ? (tahminHaritasi[katman] as number)
      : null;

  const secenekler = katmanlar.map((k) => ({
    deger: k,
    ad: KATMAN_ADLARI[k] ?? k,
  }));

  return (
    <section>
      <h2>Çekim</h2>
      <p className="sub">
        GPU kullanır. Başka bir çekim çalışıyorsa sıra bekler.
      </p>
      <div className="stats">
        <div className="stat">
          <span className="muted">Seçili katman</span>
          <b>{KATMAN_ADLARI[katman] ?? katman}</b>
        </div>
        <div className="stat">
          <span className="muted">Tahmini GPU süresi</span>
          <b>{seciliTahmin !== null ? `${seciliTahmin} dk` : 'Bilinmiyor'}</b>
        </div>
        <div className="stat">
          <span className="muted">GPU bütçesi</span>
          <b>{butceDk !== null ? `${butceDk} dk` : 'Belirtilmedi'}</b>
        </div>
      </div>
      <div className="grid2 kat" style={{ marginBottom: 18 }}>
        <SecimKartlari
          etiket="Katman"
          secenekler={secenekler}
          secili={katman}
          kapali={gonderiliyor}
          onSec={setKatman}
        />
      </div>
      <div className="row">
        <button
          className="btn main"
          type="button"
          disabled={gonderiliyor}
          onClick={() => {
            if (!gonderiliyor) onKarar({ karar: 'cekim', katman });
          }}
        >
          Çekimi başlat
        </button>
      </div>
    </section>
  );
}

function DailiesSecimi({
  slug,
  veri,
  gonderiliyor,
  onKarar,
}: {
  slug: string;
  veri: Record<string, unknown>;
  gonderiliyor: boolean;
  onKarar: (v: Record<string, unknown>) => void;
}): JSX.Element {
  const takeler = Array.isArray(veri.takeler)
    ? (veri.takeler as TakeKaydi[]).filter(
        (t) => t && typeof t.take === 'string' && t.take.length > 0,
      )
    : [];

  const [seciliTakeAdi, setSeciliTakeAdi] = useState(takeler[0]?.take ?? '');
  const [izlendi, setIzlendi] = useState(false);

  const seciliTake =
    takeler.find((t) => t.take === seciliTakeAdi) ?? takeler[0];
  const kararKapali = gonderiliyor || !seciliTake || !izlendi;

  return (
    <section>
      <h2>Dailies ve take seçimi</h2>
      <p className="sub">
        Take önizlemesini izleyin ve kararınızı seçin.
      </p>

      {takeler.length === 0 ? (
        <div className="card" style={{ marginBottom: 18 }}>
          <p className="bad" style={{ margin: 0 }}>
            Take bulunamadı.
          </p>
        </div>
      ) : (
        <>
          {takeler.length > 1 && (
            <div style={{ marginBottom: 14 }}>
              <SecimKartlari
                etiket="Take listesi"
                secenekler={takeler.map((t) => ({
                  deger: t.take,
                  ad: t.shot ? `${t.shot} (${t.take})` : t.take,
                }))}
                secili={seciliTake.take}
                kapali={gonderiliyor}
                onSec={(yeni) => {
                  setSeciliTakeAdi(yeni);
                  setIzlendi(false);
                }}
              />
            </div>
          )}

          <div className="izle" style={{ marginBottom: 14 }}>
            {seciliTake.yol ? (
              <div className="take">
                <video
                  controls
                  src={mediaUrl(slug, seciliTake.yol)}
                  onEnded={() => setIzlendi(true)}
                />
                <span className="tag">{seciliTake.take}</span>
              </div>
            ) : (
              <div className="card">
                <p className="muted" style={{ margin: 0 }}>
                  Take videosu bulunamadı: {seciliTake.take}
                </p>
              </div>
            )}
          </div>

          <div className="row" style={{ marginBottom: 14 }}>
            <button
              className="btn"
              type="button"
              disabled={gonderiliyor || izlendi}
              onClick={() => setIzlendi(true)}
            >
              İzledim
            </button>
            <span className={izlendi ? 'ok' : 'muted'} style={{ fontSize: 14 }}>
              {izlendi
                ? 'İzlendi ✓'
                : 'Karar butonları izledikten sonra açılır.'}
            </span>
          </div>
        </>
      )}

      <div className="row">
        {TAKE_DURUMLARI.map((durum, idx) => (
          <button
            key={durum}
            type="button"
            className={idx === 0 ? 'btn main' : 'btn'}
            disabled={kararKapali}
            onClick={() => {
              if (!kararKapali && seciliTake) {
                onKarar({ karar: 'dailies', take: seciliTake.take, durum });
              }
            }}
          >
            {durum}
          </button>
        ))}
      </div>
    </section>
  );
}

export function SecimKarari({
  slug,
  karar,
  veri,
  gonderiliyor,
  onKarar,
}: {
  slug: string;
  karar: SecimKararTuru;
  veri: Record<string, unknown>;
  gonderiliyor: boolean;
  onKarar: (v: Record<string, unknown>) => void;
}): JSX.Element {
  if (karar === 'look_oneri') {
    return (
      <LookSecimi veri={veri} gonderiliyor={gonderiliyor} onKarar={onKarar} />
    );
  }
  if (karar === 'keyframes') {
    return (
      <KeyframeSecimi
        slug={slug}
        veri={veri}
        gonderiliyor={gonderiliyor}
        onKarar={onKarar}
      />
    );
  }
  if (karar === 'cekim') {
    return (
      <CekimSecimi veri={veri} gonderiliyor={gonderiliyor} onKarar={onKarar} />
    );
  }
  return (
    <DailiesSecimi
      slug={slug}
      veri={veri}
      gonderiliyor={gonderiliyor}
      onKarar={onKarar}
    />
  );
}
