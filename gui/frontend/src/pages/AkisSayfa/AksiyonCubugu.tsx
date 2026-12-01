import type { SayfaAdim } from '../../lib/akisSayfa';

interface Props {
  onceki: SayfaAdim | null;
  sonraki: SayfaAdim | null;
  simdi: SayfaAdim | null;
  simdiSecili: boolean;
  onSec: (id: string) => void;
  /** Rehber bitince ana eylem: üretim ekranına bağlantı (`bitti` iken). */
  sonrakiEkran?: { sekme: string; ad: string };
  bitti?: boolean;
  slug?: string;
}

/** Yapışkan alt eylem çubuğu: solda geri, sağda şimdiki adıma dön ve ileri. */
export function AksiyonCubugu({ onceki, sonraki, simdi, simdiSecili, onSec, sonrakiEkran, bitti = false, slug = '' }: Props) {
  return (
    <footer className="akis-aksiyon" data-testid="akis-aksiyon">
      {onceki && (
        <button type="button" className="akis-dugme" onClick={() => onSec(onceki.id)}>← Geri: {onceki.ad}</button>
      )}
      <span className="akis-bosluk" />
      {simdi && !simdiSecili && (
        <button type="button" className="akis-dugme" onClick={() => onSec(simdi.id)}>Şimdiki adıma dön: {simdi.ad}</button>
      )}
      {bitti && sonrakiEkran && (
        <a className="akis-dugme akis-dugme-ana" href={`#/film/${encodeURIComponent(slug)}/${sonrakiEkran.sekme}`}>{sonrakiEkran.ad} →</a>
      )}
      {!bitti && sonraki && (
        <button type="button" className="akis-dugme akis-dugme-ana" onClick={() => onSec(sonraki.id)}>İleri: {sonraki.ad} →</button>
      )}
    </footer>
  );
}
