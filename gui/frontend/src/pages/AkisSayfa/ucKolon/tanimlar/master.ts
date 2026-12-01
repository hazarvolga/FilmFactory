import { devamEylemi } from '../eylemler';
import type { KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import type { KolonVerisi } from '../useKolonVerisi';
import { ciktiSatiri, dizi, sayimSatiri } from './ortak';

function solSatirlari(v: KolonVerisi): KolonSatiri[] {
  const satirlar: KolonSatiri[] = [];
  if (v.edit) satirlar.push(ciktiSatiri(v.edit));
  if (v.master) satirlar.push({ id: 'lufs', etiket: 'Ses hedefi', deger: `${v.master.target_lufs} LUFS`, durum: 'bilgi' });
  return satirlar;
}

function sagSatirlari(v: KolonVerisi): KolonSatiri[] {
  if (!v.master) return [];
  const masterlar = dizi(v.master.masters);
  return [
    masterlar.length
      ? { id: 'master', etiket: 'Master', deger: masterlar.map((m) => m.name).join(', '), durum: 'ok' }
      : { id: 'master', etiket: 'Master', deger: 'Master yok', durum: 'eksik' },
    sayimSatiri('klip4k', '4K klipler', dizi(v.master.clips_4k).length, 'klip', '4K klip yok'),
  ];
}

/** 12 Master: sol son miks ve kurgu çıktısı; sağ Teslim için master listesi ve 4K klipler. */
export function masterKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  return {
    sol: { baslik: 'Son miks ve çıktı', satirlar: solSatirlari(v), bos: 'Bu adımın girdisi henüz okunmadı.' },
    sag: { baslik: 'Teslim için', satirlar: sagSatirlari(v), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: devamEylemi(b.ileri),
  };
}
