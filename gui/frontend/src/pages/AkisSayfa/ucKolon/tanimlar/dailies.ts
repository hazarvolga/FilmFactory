import type { DailiesGroup } from '../../../../types';
import { devamEylemi, sayimEngeli } from '../eylemler';
import type { KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import { seciliVar } from '../planHesaplari';
import type { KolonVerisi } from '../useKolonVerisi';

function gruplar(v: KolonVerisi): DailiesGroup[] {
  return Array.isArray(v.dailies?.groups) ? v.dailies.groups : [];
}

function seciliTake(g: DailiesGroup): string | null {
  const takeler = Array.isArray(g.takes) ? g.takes : [];
  return g.selected_take ?? takeler.find((t) => t.karar === 'SECILDI')?.take ?? null;
}

function solSatirlari(v: KolonVerisi): KolonSatiri[] {
  const planlar: KolonSatiri[] = gruplar(v).map((g) => {
    const n = Array.isArray(g.takes) ? g.takes.length : 0;
    return { id: `take:${g.shot_id}`, etiket: g.shot_id, planId: g.shot_id, deger: n ? `${n} take` : 'take yok', durum: n ? 'ok' : 'eksik', bolum: 'Plan başına take' };
  });
  if (!v.queue) return planlar;
  const bekleyen = (Array.isArray(v.queue.items) ? v.queue.items : []).filter((i) => i.durum === 'bekliyor').length;
  return [...planlar, { id: 'kuyruk', etiket: 'Gece GPU kuyruğu (tüm filmler)', deger: `${bekleyen} iş bekliyor`, durum: 'bilgi', bolum: 'Kuyruk' }];
}

function sagSatirlari(v: KolonVerisi): KolonSatiri[] {
  return gruplar(v).filter((g) => Array.isArray(g.takes) && g.takes.length > 0).map((g) => {
    const secili = seciliTake(g);
    return secili && seciliVar(g)
      ? { id: `secili:${g.shot_id}`, etiket: g.shot_id, planId: g.shot_id, deger: secili, durum: 'ok', bolum: 'Seçili take' }
      : { id: `secimsiz:${g.shot_id}`, etiket: g.shot_id, planId: g.shot_id, deger: 'seçili take yok: yeniden çek ya da ek çekim için çekmecede açın', durum: 'uyari', bolum: 'Seçimsiz plan' };
  });
}

/** 8 Dailies: sol Çekim'den gelen take'ler ve kuyruk; sağ Kurgu için seçili take'ler; seçili yoksa eylem kapanır. */
export function dailiesKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  const secili = gruplar(v).filter(seciliVar).length;
  return {
    sol: { baslik: 'Çekimden gelen take\'ler', satirlar: solSatirlari(v), bos: 'Henüz take yok.', bosHedef: { id: 'uretim:cekim', ad: 'Çekim' } },
    sag: { baslik: 'Kurgu için', satirlar: sagSatirlari(v), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: devamEylemi(b.ileri, sayimEngeli(v.dailies !== undefined, b.hatalar.dailies, secili, 'Kurgu için seçili take yok', 'Seçim durumu okunamadı')),
  };
}
