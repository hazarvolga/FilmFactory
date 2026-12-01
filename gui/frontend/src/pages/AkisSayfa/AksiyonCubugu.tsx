import type { SayfaAdim } from '../../lib/akisSayfa';

interface Props {
  onceki: SayfaAdim | null;
  sonraki: SayfaAdim | null;
  simdi: SayfaAdim | null;
  simdiSecili: boolean;
  onSec: (id: string) => void;
}

/** Yapışkan alt eylem çubuğu: solda geri, sağda şimdiki adıma dön ve ileri. */
export function AksiyonCubugu({ onceki, sonraki, simdi, simdiSecili, onSec }: Props) {
  return (
    <footer className="akis-aksiyon" data-testid="akis-aksiyon">
      {onceki && (
        <button type="button" className="akis-dugme" onClick={() => onSec(onceki.id)}>← Geri: {onceki.ad}</button>
      )}
      <span className="akis-bosluk" />
      {simdi && !simdiSecili && (
        <button type="button" className="akis-dugme" onClick={() => onSec(simdi.id)}>Şimdiki adıma dön: {simdi.ad}</button>
      )}
      {sonraki && (
        <button type="button" className="akis-dugme akis-dugme-ana" onClick={() => onSec(sonraki.id)}>İleri: {sonraki.ad} →</button>
      )}
    </footer>
  );
}
