import { pilotToggleLabel } from '../../lib/pilotPref';
import type { ProjectState } from '../../types';

/** "16:9 · 24 fps"; eksik alan atlanır, hiçbiri yoksa (ya da durum yoksa) null. */
export function filmBicimi(ps: Pick<ProjectState, 'aspect' | 'fps'> | null | undefined): string | null {
  if (!ps) return null;
  const parcalar = [ps.aspect ? String(ps.aspect) : null, ps.fps != null ? `${ps.fps} fps` : null].filter((p): p is string => p !== null);
  return parcalar.length ? parcalar.join(' · ') : null;
}

/** Gösterim bölgeleri "TR, AZ"; liste boşsa "YOK" (eski film şeridi gibi); alan yoksa ya da dizi değilse null. */
export function filmBolge(ps: Pick<ProjectState, 'territory'> | null | undefined): string | null {
  const liste: unknown = ps?.territory;
  if (!Array.isArray(liste)) return null;
  const bolgeler = liste.filter((b): b is string => typeof b === 'string' && b.trim() !== '');
  return bolgeler.length ? bolgeler.join(', ') : 'YOK';
}

/** Toplam GPU saati "1.25 sa"; sayı değilse null. */
export function filmGpu(ps: Pick<ProjectState, 'gpu_hours_total'> | null | undefined): string | null {
  const saat: unknown = ps?.gpu_hours_total;
  return typeof saat === 'number' && Number.isFinite(saat) ? `${saat.toFixed(2)} sa` : null;
}

interface Props {
  simdiAd: string | null;
  /** Film başlığı (`projectState.title`); yoksa slug. */
  baslik: string;
  /** "16:9 · 24 fps"; durum henüz yoksa null. */
  bicim: string | null;
  /** `filmBolge`; null ise gösterilmez. */
  bolge?: string | null;
  /** `filmGpu`; null ise gösterilmez (yalnız ayrıntılı görünümde). */
  gpu?: string | null;
  onDurumYenile?: () => void | Promise<void>;
  durumYenileniyor?: boolean;
  onFinderAc?: () => void;
  /** Pilot çubuğu açık mı; düğme yalnız `onPilotGosterDegis` verilince çıkar. */
  pilotGoster?: boolean;
  onPilotGosterDegis?: () => void;
}

/** Akış sayfasının üst çubuğu: film künyesi (biçim, bölge, GPU saati, teslim standardı), Yenile / Finder'da aç, pilot düğmesi. */
export function UstCubuk({ simdiAd, baslik, bicim, bolge = null, gpu = null, onDurumYenile, durumYenileniyor = false, onFinderAc, pilotGoster = false, onPilotGosterDegis }: Props) {
  return (
    <header className="akis-ust">
      <h1>Akış</h1>
      <span className="akis-ust-baslik">{baslik}</span>
      {bicim && <span className="akis-ust-bicim">{bicim}</span>}
      {bolge && <span className="akis-ust-bicim" data-testid="akis-ust-bolge">Bölge {bolge}</span>}
      {gpu && <span className="akis-ust-bicim detail-only" data-testid="akis-ust-gpu">GPU {gpu}</span>}
      <span className="akis-ust-film">{simdiAd ? `şimdiki adım: ${simdiAd}` : 'sizden beklenen adım yok'}</span>
      <span className="akis-bosluk" />
      <span className="akis-ust-bicim detail-only" data-testid="akis-ust-standart">Rec.709 (bt709 · tv) · LOOK=0 · -14 LUFS</span>
      {onDurumYenile && (
        <button type="button" className="akis-dugme akis-dugme-kucuk" disabled={durumYenileniyor} aria-busy={durumYenileniyor}
          title="Durum dosyasını (STATE.md) yeniden tara" onClick={() => { void onDurumYenile(); }}>Yenile</button>
      )}
      {onFinderAc && (
        <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={onFinderAc}>Finder&apos;da aç</button>
      )}
      {onPilotGosterDegis && (
        <button type="button" className="akis-dugme akis-dugme-kucuk" aria-expanded={pilotGoster} aria-label="Otomatik pilot çubuğu ve uyarılar"
          title={pilotGoster ? 'Otomatik pilot çubuğunu ve uyarıları gizle' : 'Otomatik pilot çubuğunu ve uyarıları göster'}
          onClick={onPilotGosterDegis}>{pilotToggleLabel(pilotGoster)}</button>
      )}
    </header>
  );
}
