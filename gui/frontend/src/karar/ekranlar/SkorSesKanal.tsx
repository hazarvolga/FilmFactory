import { useEffect, useState, type JSX, type ReactNode } from 'react';
import type { BusDurum, SesKanali } from './SkorSesHub';

const SEVIYE_EN_AZ = -60;
const SEVIYE_EN_COK = 12;
const DALGA_NOKTA = 120;
const EN_DAR_BLOK_YUZDE = 1.5;

function dbYaz(db: number): string {
  return `${db > 0 ? '+' : ''}${db} dB`;
}

/** Zarfı ortadan simetrik kapalı bir yola çevirir (0..1 değerler, 0..100 x 0..100 tuval). */
function dalgaYolu(egri: number[]): string {
  if (egri.length === 0) return '';
  const adim = 100 / egri.length;
  const ust = egri.map((v, i) => `${(i * adim).toFixed(2)},${(50 - Math.max(v, 0.02) * 48).toFixed(2)}`);
  const alt = egri.map((v, i) => `${(i * adim).toFixed(2)},${(50 + Math.max(v, 0.02) * 48).toFixed(2)}`).reverse();
  return `M${ust.join(' L')} L${alt.join(' L')} Z`;
}

/** Tek ses dosyasının dalga formu; süre bilgisi gelince üst bileşene bildirilir. */
export function DalgaFormu({
  slug,
  dosya,
  onSure,
}: {
  slug: string;
  dosya: string;
  onSure: (dosya: string, sn: number) => void;
}): JSX.Element | null {
  const [egri, setEgri] = useState<number[] | null>(null);

  useEffect(() => {
    let iptal = false;
    fetch(`/api/projects/${encodeURIComponent(slug)}/audio/waveform?rel_path=${encodeURIComponent(dosya)}&points=${DALGA_NOKTA}`)
      .then((r) => (r.ok ? (r.json() as Promise<{ energy_curve?: number[]; duration_s?: number }>) : null))
      .then((veri) => {
        if (iptal || !veri) return;
        setEgri(Array.isArray(veri.energy_curve) ? veri.energy_curve : []);
        if (typeof veri.duration_s === 'number') onSure(dosya, veri.duration_s);
      })
      .catch(() => {
        if (!iptal) setEgri(null);
      });
    return () => {
      iptal = true;
    };
  }, [slug, dosya, onSure]);

  if (!egri || egri.length === 0) return null;
  return (
    <svg role="img" aria-label={`${dosya.split('/').pop() ?? dosya} dalga formu`} viewBox="0 0 100 100" preserveAspectRatio="none" className="hub-ses-dalga">
      <path d={dalgaYolu(egri)} />
    </svg>
  );
}

/** Kanal satırları: her katman başlangıç ve süresine göre yerleşir. */
export function KanalSeridi({
  kanallar,
  toplamSn,
  sureler,
  durumlar,
  dalga,
}: {
  kanallar: SesKanali[];
  toplamSn: number;
  sureler: Record<string, number>;
  durumlar: Record<string, BusDurum>;
  dalga: (dosya: string) => ReactNode;
}): JSX.Element {
  const soloVar = Object.values(durumlar).some((d) => d.solo);
  return (
    <section className="hub-ses-serit" aria-label="Ses zaman çizelgesi">
      {kanallar.map((k) => {
        const d = durumlar[k.bus];
        const susuk = Boolean(d?.mute) || (soloVar && !d?.solo);
        return (
          <div key={k.bus} className={`hub-ses-satir hub-ses-satir--${k.bus}${susuk ? ' susuk' : ''}`}>
            <span className="hub-ses-satir__ad">{k.ad}</span>
            <div className="hub-ses-satir__iz">
              {k.katmanlar.length === 0 ? <small className="hub-ses-bos">Boş</small> : null}
              {k.katmanlar.map((katman, i) => {
                const sure = katman.sureSn ?? (katman.dosya ? sureler[katman.dosya] : undefined) ?? 0;
                return (
                  <span
                    key={`${katman.dosya ?? katman.ad}-${i}`}
                    className="hub-ses-blok"
                    title={katman.ad}
                    style={{
                      left: `${(katman.at / toplamSn) * 100}%`,
                      width: `${Math.max((sure / toplamSn) * 100, EN_DAR_BLOK_YUZDE)}%`,
                    }}
                  >
                    {katman.dosya ? dalga(katman.dosya) : <small>{katman.ad}</small>}
                  </span>
                );
              })}
            </div>
          </div>
        );
      })}
    </section>
  );
}

/** Mikserde tek kanal: dikey seviye sürgüsü, sessiz (M) ve solo (S). */
export function MikserKanali({
  ad,
  durum,
  devreDisi,
  onSeviye,
  onSessiz,
  onSolo,
}: {
  ad: string;
  durum: BusDurum;
  devreDisi: boolean;
  onSeviye: (db: number) => void;
  onSessiz: (acik: boolean) => void;
  onSolo: (acik: boolean) => void;
}): JSX.Element {
  return (
    <div className="hub-ses-kanal" role="group" aria-label={`${ad} kanalı`}>
      <span className="hub-ses-kanal__ad">{ad}</span>
      <input
        type="range"
        className="hub-ses-fader"
        min={SEVIYE_EN_AZ}
        max={SEVIYE_EN_COK}
        step={0.5}
        value={durum.gain_db}
        disabled={devreDisi}
        aria-label={`${ad} seviyesi`}
        onChange={(e) => onSeviye(Number(e.target.value))}
      />
      <output className="hub-ses-kanal__db">{dbYaz(durum.gain_db)}</output>
      <div className="hub-ses-kanal__ms">
        <button type="button" aria-pressed={durum.mute} aria-label={`${ad} sessiz`} className={durum.mute ? 'on' : ''} disabled={devreDisi} onClick={() => onSessiz(!durum.mute)}>
          M
        </button>
        <button type="button" aria-pressed={durum.solo} aria-label={`${ad} solo`} className={durum.solo ? 'on solo' : ''} disabled={devreDisi} onClick={() => onSolo(!durum.solo)}>
          S
        </button>
      </div>
    </div>
  );
}
