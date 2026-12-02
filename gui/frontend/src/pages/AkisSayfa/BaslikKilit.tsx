import type { SayfaAdim } from '../../lib/akisSayfa';
import { KAPI_ACMA, KilitAcma } from './KilitAcma';

interface Props {
  adim: SayfaAdim;
  simdi: SayfaAdim | null;
  kapida: boolean;
  onKilitAc: (neden: string) => Promise<void>;
  onYenile: () => void;
}

/** Sırada bekleyen adımın bilgisi ve "Kilidi aç" düğmesi: başlık satırında, durum etiketinin solunda. */
export function BaslikKilit({ adim, simdi, kapida, onKilitAc, onYenile }: Props) {
  // "Sırada" durum etiketi aynı satırda yazılıdır: burada yalnız neyin önce geldiği; tam cümle ipucunda.
  const metin = simdi ? `Önce: ${simdi.ad}` : 'Sırada bekliyor';
  const ipucu = `Bu adım sırada bekliyor.${simdi ? ` Önce: ${simdi.ad}.` : ''} İçeriği görebilirsiniz.`;
  return (
    <div className="akis-baslik-kilit">
      <span className="akis-baslik-kilit-metin" title={ipucu}>{metin}</span>
      <KilitAcma adim={adim} onAc={onKilitAc} onYenile={onYenile} etiketler={kapida ? KAPI_ACMA : undefined} />
    </div>
  );
}
