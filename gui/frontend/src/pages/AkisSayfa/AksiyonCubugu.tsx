interface AdimRef { id: string; ad: string }

interface Props {
  /** Birleşik (hazırlık + üretim) listede bir önceki ve sonraki adım. */
  onceki: AdimRef | null;
  sonraki: AdimRef | null;
  simdi: AdimRef | null;
  simdiSecili: boolean;
  onSec: (id: string) => void;
  /** Rehber bitince ana eylem: ilgili üretim adımını seçen düğme (`bitti` iken; hash değişmez). */
  sonrakiEkran?: { sekme: string; ad: string };
  bitti?: boolean;
  /** Ana eylem yalnız hazırlık adımı seçiliyken çıkar; üretim adımlarında İleri birleşik listeyi yürür. */
  hazirlikSecili?: boolean;
}

/** Yapışkan alt eylem çubuğu: solda geri, sağda şimdiki adıma dön ve ileri (ya da rehber bitince ana eylem). */
export function AksiyonCubugu({ onceki, sonraki, simdi, simdiSecili, onSec, sonrakiEkran, bitti = false, hazirlikSecili = true }: Props) {
  const anaId = bitti && sonrakiEkran ? `uretim:${sonrakiEkran.sekme}` : null;
  const anaGoster = anaId !== null && hazirlikSecili;
  return (
    <footer className="akis-aksiyon" data-testid="akis-aksiyon">
      {onceki && (
        <button type="button" className="akis-dugme" onClick={() => onSec(onceki.id)}>← Geri: {onceki.ad}</button>
      )}
      <span className="akis-bosluk" />
      {simdi && !simdiSecili && (
        <button type="button" className="akis-dugme" onClick={() => onSec(simdi.id)}>Şimdiki adıma dön: {simdi.ad}</button>
      )}
      {anaGoster && sonrakiEkran && (
        <button type="button" className="akis-dugme akis-dugme-ana" onClick={() => onSec(anaId)}>{sonrakiEkran.ad} →</button>
      )}
      {!anaGoster && sonraki && (
        <button type="button" className="akis-dugme akis-dugme-ana" onClick={() => onSec(sonraki.id)}>İleri: {sonraki.ad} →</button>
      )}
    </footer>
  );
}
