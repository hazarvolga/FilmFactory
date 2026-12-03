import { useState, type JSX } from 'react';
import { mediaUrl } from '../api';
import { SecimKartlari } from './SecimKartlari';

const CODEC_ADLARI: Record<string, string> = {
  hevc10: '10-bit HEVC (hvc1, yuv420p10le)',
  prores: 'Apple ProRes 422 HQ',
  h264: 'H.264 8-bit Rec.709',
};

const BOYUT_ADLARI: Record<string, string> = {
  '1920x1080': '1080p (1920×1080)',
  '2560x1440': '1440p / 2K (2560×1440)',
  '3840x2160': '4K (3840×2160)',
  '1920x804': '1080p (1920×804)',
  '3840x1608': '4K (3840×1608)',
};

function boyutAlani(boyut: string): number {
  const eslesme = /^(\d+)[x×](\d+)$/i.exec(boyut.trim());
  if (!eslesme) return 0;
  return Number(eslesme[1]) * Number(eslesme[2]);
}

function varsayilanBoyut(boyutlar: string[]): string {
  if (boyutlar.length === 0) return '3840x2160';
  return boyutlar.reduce((enBuyuk, aday) =>
    boyutAlani(aday) >= boyutAlani(enBuyuk) ? aday : enBuyuk,
  );
}

function varsayilanCodec(codecler: string[]): string {
  if (codecler.includes('hevc10')) return 'hevc10';
  return codecler[0] ?? 'hevc10';
}

function olcumSatirlari(nesne: Record<string, unknown>): [string, string][] {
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
      for (const [altK, altV] of olcumSatirlari(v as Record<string, unknown>)) {
        satirlar.push([altK, altV]);
      }
    } else {
      satirlar.push([k, String(v)]);
    }
  }
  return satirlar;
}

export function MasterKarari({
  slug,
  veri,
  gonderiliyor,
  onKarar,
  onKurguyaDon,
}: {
  slug: string;
  veri: {
    master?: string;
    olcum?: Record<string, unknown>;
    codecler: string[];
    boyutlar: string[];
  };
  gonderiliyor: boolean;
  onKarar: (v: { karar: 'master_teslim'; codec: string; boyut: string }) => void;
  onKurguyaDon: () => void;
}): JSX.Element {
  const codecler = Array.isArray(veri.codecler) ? veri.codecler : [];
  const boyutlar = Array.isArray(veri.boyutlar) ? veri.boyutlar : [];

  const [izlendi, setIzlendi] = useState(false);
  const [codec, setCodec] = useState(() => varsayilanCodec(codecler));
  const [boyut, setBoyut] = useState(() => varsayilanBoyut(boyutlar));

  const masterVar = typeof veri.master === 'string' && veri.master.trim().length > 0;
  const secimKapali = !masterVar || !izlendi || gonderiliyor;
  const olcumGirdileri = veri.olcum ? olcumSatirlari(veri.olcum) : [];

  const codecSecenekleri = codecler.map((c) => ({
    deger: c,
    ad: CODEC_ADLARI[c] ?? c,
  }));

  const boyutSecenekleri = boyutlar.map((b) => ({
    deger: b,
    ad: BOYUT_ADLARI[b] ?? b,
  }));

  const teslimEt = () => {
    if (secimKapali) return;
    onKarar({ karar: 'master_teslim', codec, boyut });
  };

  return (
    <section>
      <h2>Master ve teslim formatı</h2>
      <p className="sub">
        Temiz önizleme masterını izleyin, ardından teslim formatını seçin.
      </p>

      <div className="izle" style={{ marginBottom: 16 }}>
        {masterVar ? (
          <div className="take">
            <video
              controls
              src={mediaUrl(slug, veri.master!)}
              onEnded={() => setIzlendi(true)}
            />
          </div>
        ) : (
          <div className="card">
            <p className="bad" style={{ margin: 0 }}>
              Master önizlemesi bulunamadı
            </p>
          </div>
        )}
      </div>

      {olcumGirdileri.length > 0 && (
        <div className="card" style={{ marginBottom: 16 }}>
          <dl className="dna">
            {olcumGirdileri.map(([k, v], i) => (
              <div key={`${k}-${i}`} style={{ display: 'contents' }}>
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      <div className="format" style={{ marginBottom: 20 }}>
        <div>
          <p className="muted" style={{ margin: '0 0 8px', fontSize: 14 }}>
            Codec
          </p>
          <SecimKartlari
            etiket="Codec"
            secenekler={codecSecenekleri}
            secili={codec}
            kapali={secimKapali}
            onSec={setCodec}
          />
        </div>
        <div>
          <p className="muted" style={{ margin: '0 0 8px', fontSize: 14 }}>
            Hedef çözünürlük
          </p>
          <SecimKartlari
            etiket="Hedef çözünürlük"
            secenekler={boyutSecenekleri}
            secili={boyut}
            kapali={secimKapali}
            onSec={setBoyut}
          />
        </div>
      </div>

      <div className="row">
        <button
          className="btn main"
          type="button"
          disabled={secimKapali}
          onClick={teslimEt}
        >
          Bu formatta teslim et
        </button>
        <button
          className="btn"
          type="button"
          disabled={gonderiliyor}
          onClick={onKurguyaDon}
        >
          Kurguya dön
        </button>
        {masterVar && (
          <span className={izlendi ? 'ok' : 'muted'} style={{ fontSize: 14 }}>
            {izlendi ? 'İzlendi ✓' : 'Format seçimi izledikten sonra açılır.'}
          </span>
        )}
      </div>
    </section>
  );
}
