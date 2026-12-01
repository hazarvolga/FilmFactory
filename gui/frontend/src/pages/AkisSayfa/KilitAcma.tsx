import { useState, type FormEvent } from 'react';
import type { SayfaAdim } from '../../lib/akisSayfa';

interface Props {
  adim: SayfaAdim;
  onAc: (neden: string) => Promise<void>;
}

const hataMetni = (e: unknown) => (e instanceof Error ? e.message : 'Kilit açılamadı.');

/** Sırada adımın yumuşak kilidi: gerekçe zorunlu; sert kapı adımı bu yolla açılamaz. */
export function KilitAcma({ adim, onAc }: Props) {
  const [acik, setAcik] = useState(false);
  const [neden, setNeden] = useState('');
  const [hata, setHata] = useState<string | null>(null);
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
    return <button type="button" className="akis-dugme" onClick={() => setAcik(true)}>Kilidi aç</button>;
  }

  const gonder = async (e: FormEvent) => {
    e.preventDefault();
    const temiz = neden.trim();
    if (!temiz) { setHata('Kilidi açmak için bir gerekçe yazın.'); return; }
    setGonderiliyor(true);
    setHata(null);
    try {
      await onAc(temiz);
    } catch (err: unknown) {
      setHata(hataMetni(err));
    } finally {
      setGonderiliyor(false);
    }
  };

  return (
    <form className="akis-kilit-form" onSubmit={gonder} noValidate>
      <label htmlFor={`kilit-neden-${adim.id}`}>Kilidi açma gerekçesi</label>
      <input id={`kilit-neden-${adim.id}`} type="text" value={neden} autoFocus
        onChange={(e) => setNeden(e.target.value)} placeholder="Örn. sahneleri önceden görmek istiyorum" />
      <button type="submit" className="akis-dugme akis-dugme-ana" disabled={gonderiliyor}>Gerekçeyle aç</button>
      <button type="button" className="akis-dugme" onClick={() => { setAcik(false); setHata(null); }}>Vazgeç</button>
      {hata && <p className="akis-hata" role="alert">{hata}</p>}
    </form>
  );
}
