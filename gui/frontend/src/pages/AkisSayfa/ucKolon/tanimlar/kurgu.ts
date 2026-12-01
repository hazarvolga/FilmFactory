import { devamEylemi, sayimUyarisi } from '../eylemler';
import type { KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import { bekleyenPickuplar, seciliVar } from '../planHesaplari';
import type { KolonVerisi } from '../useKolonVerisi';
import { ciktiSatiri, dizi, kesimMetni, kesimOzeti } from './ortak';

function solSatirlari(v: KolonVerisi): KolonSatiri[] {
  return dizi(v.dailies?.groups).filter((g) => dizi(g.takes).length > 0).map((g): KolonSatiri => {
    const secili = g.selected_take ?? dizi(g.takes).find((t) => (t.karar ?? '').toUpperCase() === 'SECILDI')?.take ?? null;
    return secili && seciliVar(g)
      ? { id: `secili:${g.shot_id}`, etiket: g.shot_id, planId: g.shot_id, deger: secili, durum: 'ok' }
      : { id: `secimsiz:${g.shot_id}`, etiket: g.shot_id, planId: g.shot_id, deger: 'seçili take yok', durum: 'uyari' };
  });
}

function sagSatirlari(v: KolonVerisi): KolonSatiri[] {
  const satirlar: KolonSatiri[] = [];
  if (v.edit) {
    const k = kesimOzeti(v.edit);
    satirlar.push({ id: 'klip', etiket: 'Kesim', deger: kesimMetni(v.edit), durum: k.klip ? 'ok' : 'eksik' });
    satirlar.push(ciktiSatiri(v.edit));
  }
  const pickup = bekleyenPickuplar(v.pickup).length;
  if (v.pickup) satirlar.push({ id: 'pickup', etiket: 'Bekleyen pickup', deger: `${pickup} kayıt`, durum: pickup ? 'uyari' : 'ok' });
  return satirlar;
}

/** 9 Kurgu: sol seçili take'ler; sağ KİLİT 2 için klip, süre, son çıktı ve miks; klip yoksa eylem kapanır. */
export function kurguKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  const klip = kesimOzeti(v.edit).klip;
  return {
    sol: { baslik: 'Seçili take\'ler', satirlar: solSatirlari(v), bos: 'Seçili take yok.', bosHedef: { id: 'uretim:dailies', ad: 'Dailies' } },
    sag: { baslik: 'Kilitlenecek kesim', satirlar: sagSatirlari(v), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: devamEylemi(b.ileri, sayimUyarisi(v.edit !== undefined, b.hatalar.edit, klip, 'Kurguda klip yok', 'Kurgu okunamadı', b.asama)),
  };
}
