import { useState } from 'react';
import type { SayfaAdim } from '../../lib/akisSayfa';

interface Props {
  adim: SayfaAdim;
  onKapat: () => Promise<void>;
}

/** Açılmış yumuşak kilidi geri kapatır; sert kapı adımında ve sıralı kilitte görünmez. */
export function KilitKapat({ adim, onKapat }: Props) {
  const [hata, setHata] = useState<string | null>(null);
  const [calisiyor, setCalisiyor] = useState(false);

  if (adim.kilit !== 'acik' || adim.sert_kapi) return null;

  const kapat = async () => {
    setCalisiyor(true);
    setHata(null);
    try {
      await onKapat();
    } catch (e: unknown) {
      setHata(e instanceof Error ? e.message : 'Kilit geri kapatılamadı.');
    } finally {
      setCalisiyor(false);
    }
  };

  return (
    <>
      <button type="button" className="akis-dugme" disabled={calisiyor} onClick={() => { void kapat(); }}>Kilidi geri kapat</button>
      {hata && <p className="akis-hata" role="alert">{hata}</p>}
    </>
  );
}
