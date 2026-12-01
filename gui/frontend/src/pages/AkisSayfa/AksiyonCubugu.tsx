interface AdimRef { id: string; ad: string }

interface Props {
  /** Birleşik (hazırlık + üretim) listede bir önceki ve sonraki adım. */
  onceki: AdimRef | null;
  sonraki: AdimRef | null;
  /** Geri dönülecek adım: hazırlıkta `simdi`, rehber bitmişse ilk "sıradaki" üretim adımı; seçiliyse ya da yoksa null. */
  donus: (AdimRef & { sirada: boolean }) | null;
  onSec: (id: string) => void;
  /** Rehber bitince ana eylem: hedef üretim adımı listede varsa o adımı seçen düğme (hash değişmez). */
  ana?: AdimRef & { etiket: string } | null;
  /** Ana eylem yalnız hazırlık adımı seçiliyken çıkar; üretim adımlarında İleri birleşik listeyi yürür. */
  hazirlikSecili?: boolean;
}

/** Yapışkan alt eylem çubuğu: solda geri, sağda adıma dön ve ileri (ya da rehber bitince ana eylem). */
export function AksiyonCubugu({ onceki, sonraki, donus, onSec, ana = null, hazirlikSecili = true }: Props) {
  const anaGoster = ana !== null && hazirlikSecili;
  return (
    <footer className="akis-aksiyon" data-testid="akis-aksiyon">
      {onceki && (
        <button type="button" className="akis-dugme" onClick={() => onSec(onceki.id)}>← Geri: {onceki.ad}</button>
      )}
      <span className="akis-bosluk" />
      {donus && (
        <button type="button" className="akis-dugme" onClick={() => onSec(donus.id)}>
          {donus.sirada ? 'Sıradaki' : 'Şimdiki'} adıma dön: {donus.ad}
        </button>
      )}
      {anaGoster && ana && (
        <button type="button" className="akis-dugme akis-dugme-ana" onClick={() => onSec(ana.id)}>{ana.etiket} →</button>
      )}
      {!anaGoster && sonraki && (
        <button type="button" className="akis-dugme akis-dugme-ana" onClick={() => onSec(sonraki.id)}>İleri: {sonraki.ad} →</button>
      )}
    </footer>
  );
}
