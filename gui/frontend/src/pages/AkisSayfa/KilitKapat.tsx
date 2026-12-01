import { useState } from 'react';
import { busyAyrintisi } from '../../api';
import { BusyBandi } from './BusyBandi';
import type { SayfaAdim } from '../../lib/akisSayfa';

interface Props {
  adim: SayfaAdim;
  onKapat: () => Promise<void>;
  onYenile?: () => void;
  /** Kapı adımında `Kapılar` adımının sırasını geri kapattığını söyleyen metin. */
  etiket?: string;
}

/** Açılmış yumuşak kilidi geri kapatır; sert kapı adımında ve sıralı kilitte görünmez. */
export function KilitKapat({ adim, onKapat, onYenile, etiket = 'Kilidi geri kapat' }: Props) {
  const [hata, setHata] = useState<string | null>(null);
  const [mesgul, setMesgul] = useState<{ etiket: string; sn: number } | null>(null);
  const [calisiyor, setCalisiyor] = useState(false);

  if (adim.kilit !== 'acik' || adim.sert_kapi) return null;

  const kapat = async () => {
    setCalisiyor(true);
    setHata(null);
    setMesgul(null);
    try {
      await onKapat();
    } catch (e: unknown) {
      const b = busyAyrintisi(e);
      if (b) setMesgul(b); else setHata(e instanceof Error ? e.message : 'Kilit geri kapatılamadı.');
    } finally {
      setCalisiyor(false);
    }
  };

  return (
    <>
      <button type="button" className="akis-dugme" disabled={calisiyor} onClick={() => { void kapat(); }}>{etiket}</button>
      {mesgul && <BusyBandi {...mesgul} onYenile={() => onYenile?.()} />}
      {hata && <p className="akis-hata" role="alert">{hata}</p>}
    </>
  );
}
