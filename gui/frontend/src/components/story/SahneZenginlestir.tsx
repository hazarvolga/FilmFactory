import { useState } from 'react';
import { apiFetch } from '../../api';
import type { Story } from '../../lib/story';

interface SahneOneri { mekan: string; saat: string; karakterler: string[]; nesneler: string[]; ses: { ortam: string; muzik: string; efekt: string } }
interface Onerim { sahneler: Record<string, SahneOneri>; uyarilar: string[]; yazildi: boolean; guncellenen: string[] }

interface Props {
  slug: string;
  /** Kaydedilmemiş yerel düzenleme varsa yazma, onları ezerdi: önce Kaydet. */
  kirli: boolean;
  onYazildi: (s: Story) => void;
  notify: (msg: string) => void;
}

const say = (o: Onerim, f: (s: SahneOneri) => boolean) => Object.values(o.sahneler).filter(f).length;

/** Plan listesi sahneleri: kimlikler kabul edildikten sonra boş alanları (mekân, saat, kişi, nesne, ses) önerir; önizleme, sonra onayla yaz. */
export function SahneZenginlestir({ slug, kirli, onYazildi, notify }: Props) {
  const [oneri, setOneri] = useState<Onerim | null>(null);
  const [busy, setBusy] = useState<'oner' | 'yaz' | null>(null);
  const [hata, setHata] = useState('');
  const url = `/api/projects/${slug}/story/sahne-zenginlestir`;

  const calistir = async (yaz: boolean) => {
    setBusy(yaz ? 'yaz' : 'oner');
    setHata('');
    try {
      const r = await apiFetch<Onerim>(url, { method: 'POST', body: JSON.stringify({ yaz }) });
      if (!yaz) { setOneri(r); return; }
      setOneri(null);
      notify(`${r.guncellenen.length} sahnenin boş alanları dolduruldu (yedek alındı). Okuyup gerekirse düzeltin, sonra senaryoyu onaylayın.`);
      onYazildi(await apiFetch<Story>(`/api/projects/${slug}/story`));
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Sahne ayrıntıları yazılamadı';
      setHata(msg);
      notify(msg);
    } finally { setBusy(null); }
  };

  return (
    <div className="sahne-zengin">
      <div className="actions-row">
        <button type="button" className="btn btn-sm" disabled={!!busy || kirli} onClick={() => { void calistir(false); }}
          title={kirli ? 'Önce Kaydet deyin' : 'Kayıtlı kimliklerle mekân, saat, kişi, nesne ve ses önerir'}>
          Sahne ayrıntılarını yaz
        </button>
        {busy === 'oner' && <span className="hint working-line">Öneri hazırlanıyor… yerel model çalışıyor, bir dakika kadar sürebilir.</span>}
      </div>
      {hata && <p className="hint warn-text" role="alert">{hata}</p>}
      {oneri && (
        <div className="banner-warn col" role="status">
          <b>{Object.keys(oneri.sahneler).length} sahne için öneri hazır</b>
          <span>
            mekân {say(oneri, (s) => !!s.mekan)} · saat {say(oneri, (s) => !!s.saat)} · karakter {say(oneri, (s) => s.karakterler.length > 0)} ·
            nesne {say(oneri, (s) => s.nesneler.length > 0)} · ses {say(oneri, (s) => Object.values(s.ses).some(Boolean))}
          </span>
          <span className="hint">Dolu alanlara ve cümlenize dokunulmaz; yazmadan önce yedek alınır.</span>
          {oneri.uyarilar.length > 0 && <span className="hint warn-text">{oneri.uyarilar.join(' · ')}</span>}
          <span className="actions-row">
            <button type="button" className="btn btn-primary btn-sm" disabled={!!busy} onClick={() => { void calistir(true); }}>
              {busy === 'yaz' ? 'Yazılıyor...' : 'Onayla ve yaz'}
            </button>
            <button type="button" className="btn btn-ghost btn-sm" disabled={!!busy} onClick={() => setOneri(null)}>Vazgeç</button>
          </span>
        </div>
      )}
    </div>
  );
}
