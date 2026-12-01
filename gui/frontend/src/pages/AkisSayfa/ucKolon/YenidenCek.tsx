import { useState } from 'react';
import type { DailiesData } from '../../../types';
import { redYapilacaklar, yenidenCekIste, type YenidenCekSonucu } from './eksikIstemcisi';
import type { CekmeceBildir } from './bildirim';
import { seciliVar } from './planHesaplari';

interface Props {
  slug: string;
  planId: string;
  dailies: DailiesData;
  notify: CekmeceBildir;
  onBitti: () => void;
}

const KARAR_ADI: Record<string, string> = { SECILDI: 'SEÇİLDİ', YEDEK: 'YEDEK', RED: 'RED', '': 'oysuz' };

function takeleri(dailies: DailiesData, planId: string) {
  const grup = (Array.isArray(dailies?.groups) ? dailies.groups : []).find((g) => g.shot_id === planId);
  return { grup, takeler: Array.isArray(grup?.takes) ? grup.takes : [] };
}

function engeli(dailies: DailiesData, planId: string, adet: number): string | null {
  const { grup, takeler } = takeleri(dailies, planId);
  if (!grup || takeler.length === 0) return 'Bu planın take\'i yok.';
  if (seciliVar(grup)) return 'Planın seçili take\'i var: Çekim\'e dönmesi için önce Dailies\'te seçimi kaldırın.';
  if (adet === 0) return 'Bütün take\'ler zaten RED: plan Çekim\'e dönenler listesinde.';
  return null;
}

function sonucMetni(r: YenidenCekSonucu, toplam: number, planId: string): string {
  const yazilan = `${r.yapilan.length}/${toplam} take RED işaretlendi`;
  if (r.hatalar.length === 0) return `${yazilan}; ${planId} Çekim'e dönenler listesinde.`;
  return `${yazilan}; yazılamayan: ${r.hatalar.map((h) => `${h.take} (${h.mesaj})`).join(', ')}.`;
}

/** "Yeniden çek": onay kutusu her take'i ve şimdiki oyunu gösterir; yalnız RED oyları yazılır, çekim başlamaz. */
export function YenidenCek({ slug, planId, dailies, notify, onBitti }: Props) {
  const [soruluyor, setSoruluyor] = useState(false);
  const [ilerleme, setIlerleme] = useState<string | null>(null);
  const hedefler = redYapilacaklar(dailies, planId);
  const engel = engeli(dailies, planId, hedefler.length);
  const kararlar = new Map(takeleri(dailies, planId).takeler.map((t) => [t.take, (t.karar ?? '').toUpperCase()]));
  const onayla = async () => {
    notify(null);
    let r: YenidenCekSonucu = { yapilan: [], hatalar: [], dailies: null };
    try {
      r = await yenidenCekIste(slug, hedefler, (n, toplam) => setIlerleme(`İşaretleniyor ${n}/${toplam}…`));
      notify(sonucMetni(r, hedefler.length, planId), r.hatalar.length ? 'hata' : undefined);
      setSoruluyor(false);
    } finally {
      setIlerleme(null);
      if (r.yapilan.length > 0) onBitti();
    }
  };
  return (
    <div className="akis-eksik-satir">
      <button type="button" className="akis-dugme akis-dugme-kucuk" disabled={engel !== null || ilerleme !== null} onClick={() => { notify(null); setSoruluyor(true); }}>Yeniden çek</button>
      {engel && <span className="akis-not">{engel}</span>}
      {ilerleme && <span className="akis-not" role="status">{ilerleme}</span>}
      {soruluyor && !engel && (
        <div className="akis-eksik-onay" role="group" aria-label="Yeniden çek onayı">
          <p>{hedefler.length} take RED olarak işaretlenecek. Çekim başlamaz.</p>
          <ul>{hedefler.map((t) => <li key={t}>{t} ({KARAR_ADI[kararlar.get(t) ?? ''] ?? kararlar.get(t)}) → RED</li>)}</ul>
          <button type="button" className="akis-dugme akis-dugme-kucuk akis-dugme-ana" disabled={ilerleme !== null} onClick={() => { void onayla(); }}>Onayla</button>
          <button type="button" className="akis-dugme akis-dugme-kucuk" onClick={() => { notify(null); setSoruluyor(false); }}>Vazgeç</button>
        </div>
      )}
    </div>
  );
}
