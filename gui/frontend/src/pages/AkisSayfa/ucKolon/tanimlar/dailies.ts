import type { DailiesGroup } from '../../../../types';
import { devamEylemi, sayimUyarisi } from '../eylemler';
import type { KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import { seciliVar } from '../planHesaplari';
import type { KolonVerisi } from '../useKolonVerisi';

function gruplar(v: KolonVerisi): DailiesGroup[] {
  return Array.isArray(v.dailies?.groups) ? v.dailies.groups : [];
}

function seciliTake(g: DailiesGroup): string | null {
  const takeler = Array.isArray(g.takes) ? g.takes : [];
  return g.selected_take ?? takeler.find((t) => (t.karar ?? '').toUpperCase() === 'SECILDI')?.take ?? null;
}

/** Komut parçası bu filmin klasörünü (ya da içini) gösteriyor mu: göreli/mutlak `…/Filmler/<slug>[/…]`, `--film=…`. */
export function filmYolu(parca: unknown, slug: string): boolean {
  if (typeof parca !== 'string') return false;
  const son = `Filmler/${slug}`;
  let i = parca.indexOf(son);
  while (i >= 0) {
    const once = i === 0 ? '' : parca.charAt(i - 1);
    const sonra = parca.charAt(i + son.length);
    if ((once === '' || once === '/' || once === '=') && (sonra === '' || sonra === '/')) return true;
    i = parca.indexOf(son, i + 1);
  }
  return false;
}

function solSatirlari(v: KolonVerisi, slug?: string): KolonSatiri[] {
  const planlar: KolonSatiri[] = gruplar(v).map((g) => {
    const n = Array.isArray(g.takes) ? g.takes.length : 0;
    return { id: `take:${g.shot_id}`, etiket: g.shot_id, planId: g.shot_id, deger: n ? `${n} take` : 'take yok', durum: n ? 'ok' : 'eksik', bolum: 'Plan başına take' };
  });
  if (!v.queue || !slug) return planlar;
  // Kuyruk tüm filmlerindir: yalnız bu filmin işleri sayılır (`komut`ta göreli ya da mutlak `…/Filmler/<slug>` yolu).
  const bizim = (Array.isArray(v.queue.items) ? v.queue.items : [])
    .filter((i) => i.durum === 'bekliyor' && Array.isArray(i.komut) && i.komut.some((p) => filmYolu(p, slug))).length;
  return [...planlar, { id: 'kuyruk', etiket: 'Gece GPU kuyruğu', deger: `${bizim} iş bekliyor`, durum: 'bilgi', bolum: 'Kuyruk' }];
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
    sol: { baslik: 'Çekimden gelen take\'ler', satirlar: solSatirlari(v, b.slug), bos: 'Henüz take yok.', bosHedef: { id: 'cekim', ad: '7 Çekim' } },
    sag: { baslik: 'Kurgu için', satirlar: sagSatirlari(v), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: devamEylemi(b.ileri, sayimUyarisi(v.dailies !== undefined, b.hatalar.dailies, secili, 'Kurgu için seçili take yok', 'Seçim durumu okunamadı', b.asama)),
  };
}
