import { useState, type FormEvent } from 'react';
import { busyAyrintisi } from '../../api';
import { BusyBandi } from './BusyBandi';
import type { SayfaAdim } from '../../lib/akisSayfa';

interface Props {
  adim: SayfaAdim;
  onAc: (neden: string) => Promise<void>;
  onYenile?: () => void;
  /** Kapı adımında: kilidin kapının değil `Kapılar` adımının sırası olduğunu söyleyen metinler. */
  etiketler?: { ac: string; gonder: string };
}

/** Kapı adımında sıra kilidi kapının değil `Kapılar` adımının sırasıdır: metin bunu söyler ("KİLİT 1'i aç" gibi okunmaz). */
export const KAPI_ACMA = { ac: 'Kapılar adımının sırasını aç', gonder: 'Gerekçeyle sırasını aç' };

const hataMetni = (e: unknown) => (e instanceof Error ? e.message : 'Kilit açılamadı.');

/** Sırada adımın yumuşak kilidi: gerekçe zorunlu; sert kapı adımı bu yolla açılamaz. */
export function KilitAcma({ adim, onAc, onYenile, etiketler = { ac: 'Kilidi aç', gonder: 'Gerekçeyle aç' } }: Props) {
  const [acik, setAcik] = useState(false);
  const [neden, setNeden] = useState('');
  const [hata, setHata] = useState<string | null>(null);
  const [mesgul, setMesgul] = useState<{ etiket: string; sn: number } | null>(null);
  const [gonderiliyor, setGonderiliyor] = useState(false);

  if (adim.sert_kapi) {
    return (
      <p className="akis-not">
        Bu adım sert kapıdır; sıra kilidiyle açılamaz. Yönetmenin bu adımı kendisinin açıkça geçmesi gerekir.
      </p>
    );
  }
  if (adim.kilit === 'acik') return <p className="akis-not">Bu adımın kilidi açık; adımı sırası gelmeden düzenleyebilirsiniz.</p>;
  if (!acik) {
    return <button type="button" className="akis-dugme" onClick={() => setAcik(true)}>{etiketler.ac}</button>;
  }

  const gonder = async (e: FormEvent) => {
    e.preventDefault();
    const temiz = neden.trim();
    if (!temiz) { setHata('Kilidi açmak için bir gerekçe yazın.'); return; }
    setGonderiliyor(true);
    setHata(null);
    setMesgul(null);
    try {
      await onAc(temiz);
    } catch (err: unknown) {
      const b = busyAyrintisi(err);
      if (b) setMesgul(b); else setHata(hataMetni(err));
    } finally {
      setGonderiliyor(false);
    }
  };

  return (
    <form className="akis-kilit-form" onSubmit={gonder} noValidate>
      <label htmlFor={`kilit-neden-${adim.id}`}>Kilidi açma gerekçesi</label>
      <input id={`kilit-neden-${adim.id}`} type="text" value={neden} autoFocus
        onChange={(e) => setNeden(e.target.value)} placeholder="Örn. sahneleri önceden görmek istiyorum" />
      <button type="submit" className="akis-dugme akis-dugme-ana" disabled={gonderiliyor}>{etiketler.gonder}</button>
      <button type="button" className="akis-dugme" onClick={() => { setAcik(false); setHata(null); }}>Vazgeç</button>
      {mesgul && <BusyBandi {...mesgul} onYenile={() => onYenile?.()} />}
      {hata && <p className="akis-hata" role="alert">{hata}</p>}
    </form>
  );
}
