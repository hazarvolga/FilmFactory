import { useRef, useState } from 'react';
import {
  pictureLockKaldir, pictureLockVer, storyboardOnayiKaldir, storyboardOnayiVer, type KilitYaniti,
} from '../../../lib/uretimDurum';
import { BOS_NOT, type KilitTuru } from './kilitTanimlari';

export interface KilitYazimi {
  not: string;
  setNot: (n: string) => void;
  gonderiliyor: boolean;
  /** Sunucunun 422/409 metni ya da istemci nedeni (kutuda görünür). */
  hata: string | null;
  /** Sunucunun `kilit_uyarisi`. */
  uyari: string | null;
  bilgi: string | null;
  soruAcik: boolean;
  setSoruAcik: (a: boolean) => void;
  ver: () => Promise<void>;
  kaldir: () => Promise<void>;
}

const hataMetni = (e: unknown) => (e instanceof Error && e.message.trim() ? e.message : 'Kilit kaydı yazılamadı.');

/**
 * Kapının yazımları; yalnız yönetmenin düğme tıklamasıyla çağrılır. Not boşsa istek gitmez. İstek sürerken ikinci
 * gönderim yok. Her yazımdan sonra (başarılı ya da değil) `onDegisti` `uretim-durum`u yeniden okur: yanıt gövdesine
 * güvenilmez (`DELETE approvals/storyboard` kısa `{geri_alindi}` dönebilir).
 */
interface Kancalar {
  /** Her yazımdan sonra: `uretim-durum`u hemen okur. */
  onDegisti: () => void;
  /** Yalnız başarılı yazımdan sonra: proje durumunu (`gui_stages`) salt okunur GET ile okur (yazım yok, uretim-durum dinleyicisini oynatmaz). */
  onBasari?: () => void;
}

export function useKilitYazimi(tur: KilitTuru, slug: string, { onDegisti, onBasari }: Kancalar, notify: (m: string) => void): KilitYazimi {
  const [not, setNot] = useState('');
  const [gonderiliyor, setGonderiliyor] = useState(false);
  const [hata, setHata] = useState<string | null>(null);
  const [uyari, setUyari] = useState<string | null>(null);
  const [bilgi, setBilgi] = useState<string | null>(null);
  const [soruAcik, setSoruAcik] = useState(false);
  const surer = useRef(false);

  const calistir = async (is: () => Promise<KilitYaniti>, basari: string) => {
    if (surer.current) return;
    surer.current = true;
    setGonderiliyor(true);
    setHata(null);
    setUyari(null);
    setBilgi(null);
    try {
      const y = await is();
      setUyari(y.kilitUyarisi);
      setBilgi(basari);
      setNot('');
      setSoruAcik(false);
      onBasari?.();
    } catch (e) {
      setHata(hataMetni(e));
      notify(hataMetni(e));
    } finally {
      surer.current = false;
      setGonderiliyor(false);
      onDegisti();
    }
  };

  const ver = async () => {
    const metin = not.trim();
    if (!metin) { setHata(BOS_NOT); return; }
    await calistir(() => (tur === 1 ? storyboardOnayiVer(slug, metin) : pictureLockVer(slug, metin)), 'Kayıt yazıldı.');
  };
  const kaldir = () => calistir(
    () => (tur === 1 ? storyboardOnayiKaldir(slug).then(() => ({ kilitUyarisi: null })) : pictureLockKaldir(slug)),
    'Kayıt kaldırıldı; alttaki adımlar eskimiş görünür.',
  );
  return { not, setNot, gonderiliyor, hata, uyari, bilgi, soruAcik, setSoruAcik, ver, kaldir };
}
