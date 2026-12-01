import { yazGorunum } from '../../lib/akisGorunum';
import { pilotToggleLabel } from '../../lib/pilotPref';
import type { ProjectState } from '../../types';

/** "16:9 · 24 fps"; eksik alan atlanır, hiçbiri yoksa (ya da durum yoksa) null. */
export function filmBicimi(ps: Pick<ProjectState, 'aspect' | 'fps'> | null | undefined): string | null {
  if (!ps) return null;
  const parcalar = [ps.aspect ? String(ps.aspect) : null, ps.fps != null ? `${ps.fps} fps` : null].filter((p): p is string => p !== null);
  return parcalar.length ? parcalar.join(' · ') : null;
}

interface Props {
  slug: string;
  simdiAd: string | null;
  /** Film başlığı (`projectState.title`); yoksa slug. */
  baslik: string;
  /** "16:9 · 24 fps"; durum henüz yoksa null. */
  bicim: string | null;
  onDurumYenile?: () => void | Promise<void>;
  durumYenileniyor?: boolean;
  onFinderAc?: () => void;
  /** Pilot çubuğu açık mı; düğme yalnız `onPilotGosterDegis` verilince çıkar. */
  pilotGoster?: boolean;
  onPilotGosterDegis?: () => void;
}

/** Akış sayfasının üst çubuğu: film bilgisi, Yenile / Finder'da aç, şimdiki adım, eski görünüme dönüş. */
export function UstCubuk({ slug, simdiAd, baslik, bicim, onDurumYenile, durumYenileniyor = false, onFinderAc, pilotGoster = false, onPilotGosterDegis }: Props) {
  return (
    <header className="akis-ust">
      <h1>Akış</h1>
      <span className="akis-ust-baslik">{baslik}</span>
      {bicim && <span className="akis-ust-bicim">{bicim}</span>}
      <span className="akis-ust-film">{simdiAd ? `şimdiki adım: ${simdiAd}` : 'tüm adımlar tamam'}</span>
      <span className="akis-bosluk" />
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
      <a className="akis-dugme akis-dugme-kucuk" href={`#/film/${encodeURIComponent(slug)}/akis`} onClick={() => yazGorunum('eski')}>Eski görünüm</a>
    </header>
  );
}
