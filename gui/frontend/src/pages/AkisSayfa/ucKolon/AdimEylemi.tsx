import { useId, useState } from 'react';
import type { DevamOncesi } from '../devamKaydi';
import type { AdimBag, AdimEylemTanimi } from './kolonTipleri';

interface Props {
  tanim: AdimEylemTanimi;
  geri: AdimBag | null;
  donus: AdimBag | null;
  onSec: (id: string) => void;
  /** `tur: 'onay'`: düğme onayı yazmaz, odağı ortadaki onay kutusunun not alanına taşır. */
  onOnayOdak?: () => void;
  /** Rehber bitince sunucunun önerdiği ekran (eski alt çubuğun ana eylemi); Devam'dan farklıysa ek düğme. */
  ana?: { id: string; etiket: string } | null;
  /** "Devam →" geçmeden önce: görünen formun kaydedilmemiş değişikliğini yazar; false dönerse geçilmez. */
  onDevamOncesi?: DevamOncesi | null;
}

/** Tek alt eylem: solda "← Geri", gerekirse "Şimdiki/Sıradaki adıma dön" ve rehber bitince ana eylem, sağda tek ana düğme. */
export function AdimEylemi({ tanim, geri, donus, onSec, onOnayOdak, ana = null, onDevamOncesi = null }: Props) {
  const nedenId = useId();
  const [kaydediliyor, setKaydediliyor] = useState(false);
  const tikla = async () => {
    if (tanim.tur === 'onay') { onOnayOdak?.(); return; }
    const hedef = tanim.hedefId;
    if (!hedef) return;
    const kayit = onDevamOncesi?.() ?? null;
    if (kayit) {
      setKaydediliyor(true);
      const tamam = await kayit().finally(() => setKaydediliyor(false));
      if (!tamam) return; // kayıt hatası bildirildi; değişiklik ekranda kalır, adım değişmez
    }
    onSec(hedef);
  };
  const nedenGoster = Boolean(tanim.neden);
  return (
    <footer className="akis-aksiyon akis-uk-alt" data-testid="akis-adim-eylemi">
      {geri && <button type="button" className="akis-dugme" onClick={() => onSec(geri.id)}>← Geri: {geri.ad}</button>}
      <span className="akis-bosluk" />
      {donus && (
        <button type="button" className="akis-dugme" onClick={() => onSec(donus.id)}>
          {donus.sirada ? 'Sıradaki' : 'Şimdiki'} adıma dön: {donus.ad}
        </button>
      )}
      {/* Tek birincil düğme sağdaki ana eylemdir; sunucunun önerdiği ekran ikincildir. */}
      {ana && <button type="button" className="akis-dugme" onClick={() => onSec(ana.id)}>{ana.etiket} →</button>}
      {tanim.hedefId === null && tanim.tur === 'devam' ? (
        <p className="akis-uk-son" role="status">{tanim.metin}{tanim.neden ? ` · ${tanim.neden}` : ''}</p>
      ) : (
        <>
          {nedenGoster && <span id={nedenId} className="akis-uk-neden" role="note">{tanim.neden}</span>}
          <button type="button" className="akis-dugme akis-dugme-ana" disabled={tanim.devreDisi || kaydediliyor}
            aria-describedby={nedenGoster ? nedenId : undefined} onClick={() => { void tikla(); }}>{kaydediliyor ? 'Kaydediliyor…' : tanim.metin}</button>
        </>
      )}
    </footer>
  );
}
