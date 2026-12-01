import { yazGorunum } from '../../lib/akisGorunum';
import { UretimGecisi, type UretimEkrani } from './UretimGecisi';

interface Props { slug: string; simdiAd: string | null; ekranlar: UretimEkrani[] }

/** Akış sayfasının üst çubuğu: başlık, şimdiki adım, üretim ekranları menüsü, eski görünüme dönüş. */
export function UstCubuk({ slug, simdiAd, ekranlar }: Props) {
  return (
    <header className="akis-ust">
      <h1>Akış</h1>
      <span className="akis-ust-film">{slug}{simdiAd ? ` · şimdiki adım: ${simdiAd}` : ' · tüm adımlar tamam'}</span>
      <span className="akis-bosluk" />
      <UretimGecisi slug={slug} ekranlar={ekranlar} />
      <a className="akis-dugme akis-dugme-kucuk" href={`#/film/${encodeURIComponent(slug)}/akis`} onClick={() => yazGorunum('eski')}>Eski görünüm</a>
    </header>
  );
}
