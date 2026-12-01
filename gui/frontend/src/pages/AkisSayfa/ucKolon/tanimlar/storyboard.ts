import { devamEylemi } from '../eylemler';
import type { KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import type { KolonVerisi } from '../useKolonVerisi';
import { dizi, sayimSatiri, sn } from './ortak';

function kimlikSatirlari(v: KolonVerisi): KolonSatiri[] {
  const k = v.storyboard?.continuity_options;
  if (!v.storyboard) return [];
  const bolum = 'Süreklilik kimlikleri';
  return [
    sayimSatiri('kimlik:karakter', 'Karakter', dizi(k?.characters).length, 'kimlik', 'kayıt yok', bolum),
    sayimSatiri('kimlik:mekan', 'Mekân', dizi(k?.locations).length, 'kimlik', 'kayıt yok', bolum),
    sayimSatiri('kimlik:nesne', 'Nesne', dizi(k?.objects).length, 'kimlik', 'kayıt yok', bolum),
  ];
}

function lookSatiri(v: KolonVerisi): KolonSatiri[] {
  const l = v.lookDna;
  if (!l) return [];
  const uyari = dizi(l.uyarilar).length;
  const ek = uyari ? ` · ${uyari} uyarı` : '';
  if (!l.var) return [{ id: 'look', etiket: 'Look DNA', deger: 'Look DNA yok', durum: 'eksik', bolum: 'Görünüm' }];
  return [{ id: 'look', etiket: 'Look DNA', deger: `${l.kilitli ? 'kilitli' : 'kilitli değil'}${ek}`, durum: l.kilitli && !uyari ? 'ok' : 'uyari', bolum: 'Görünüm' }];
}

function sagSatirlari(v: KolonVerisi): KolonSatiri[] {
  if (!v.storyboard) return [];
  const shots = dizi(v.storyboard.shots);
  const sure = shots.reduce((t, s) => t + (Number(s.duration_s) || 0), 0);
  const tahta = dizi(v.storyboard.boards).length;
  const bayat = dizi(v.intent?.shots).filter((s) => s.state === 'bayat');
  const satirlar: KolonSatiri[] = [
    { id: 'plan', etiket: 'Planlar', deger: `${shots.length} plan · ${sn(sure)}`, durum: shots.length ? 'ok' : 'eksik' },
    { id: 'tahta', etiket: 'Tahta', deger: tahta ? `${tahta} tahta` : 'Tahta yok', durum: tahta ? 'ok' : 'eksik' },
  ];
  return [...satirlar, ...bayat.map((s): KolonSatiri => ({
    id: `niyet:${s.id}`, etiket: s.id, planId: s.id, deger: 'niyet bayat: kart sonradan değişti', durum: 'uyari', bolum: 'Niyeti bayat planlar',
  }))];
}

/** 5 Storyboard: sol süreklilik kimlikleri ve Look DNA; sağ Animatik için plan, süre, tahta ve bayat niyet. */
export function storyboardKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  return {
    sol: { baslik: 'Süreklilik ve görünüm', satirlar: [...kimlikSatirlari(v), ...lookSatiri(v)], bos: 'Kimlik ve Look DNA bilgisi henüz okunmadı.' },
    sag: { baslik: 'Animatik için', satirlar: sagSatirlari(v), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: devamEylemi(b.ileri),
  };
}
