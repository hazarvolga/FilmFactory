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
  const metin = `Bu adım sırada bekliyor.${simdi ? ` Önce: ${simdi.ad}.` : ''}`;
  return (
    <div className="akis-baslik-kilit">
      <span className="akis-baslik-kilit-metin" title={`${metin} İçeriği görebilirsiniz.`}>{metin}</span>
      <KilitAcma adim={adim} onAc={onKilitAc} onYenile={onYenile} etiketler={kapida ? KAPI_ACMA : undefined} />
    </div>
  );
}
