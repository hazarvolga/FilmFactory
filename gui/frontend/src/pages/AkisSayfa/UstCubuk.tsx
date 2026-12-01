import { yazGorunum } from '../../lib/akisGorunum';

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
}

/** Akış sayfasının üst çubuğu: film bilgisi, Yenile / Finder'da aç, şimdiki adım, eski görünüme dönüş. */
export function UstCubuk({ slug, simdiAd, baslik, bicim, onDurumYenile, durumYenileniyor = false, onFinderAc }: Props) {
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
      <a className="akis-dugme akis-dugme-kucuk" href={`#/film/${encodeURIComponent(slug)}/akis`} onClick={() => yazGorunum('eski')}>Eski görünüm</a>
    </header>
  );
}
