import { devamEylemi } from '../eylemler';
import type { KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import type { KolonVerisi } from '../useKolonVerisi';
import { ciktiSatiri, dizi, sayimSatiri } from './ortak';

function solSatirlari(v: KolonVerisi): KolonSatiri[] {
  const satirlar: KolonSatiri[] = [];
  if (v.music) satirlar.push({ id: 'mx', etiket: 'MX_tam', deger: v.music.mx_tam_rel ? 'hazır' : 'MX_tam yok', durum: v.music.mx_tam_rel ? 'ok' : 'eksik', bolum: 'Müzik' });
  if (v.audio) {
    satirlar.push(sayimSatiri('vo', 'VO dosyaları', dizi(v.audio.vo_files).length, 'dosya', 'VO yok', 'Ses'));
    satirlar.push(sayimSatiri('sfx', 'SFX', dizi(v.audio.sfx_items).length, 'öğe', 'SFX yok', 'Ses'));
  }
  return satirlar;
}

function sagSatirlari(v: KolonVerisi): KolonSatiri[] {
  const satirlar: KolonSatiri[] = [];
  if (v.audio) {
    const miks = v.audio.latest_mix_rel;
    satirlar.push({ id: 'miks', etiket: 'Son miks', deger: miks ? miks.split('/').pop() ?? miks : 'Miks yok', durum: miks ? 'ok' : 'eksik' });
  }
  if (v.edit) satirlar.push(ciktiSatiri(v.edit));
  return satirlar;
}

/** 11 Ses & miks: sol MX_tam, VO ve SFX; sağ Master için son miks ve kurgu çıktısının miks durumu. */
export function sesKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  return {
    sol: { baslik: 'Müzik ve ses girdileri', satirlar: solSatirlari(v), bos: 'Bu adımın girdisi henüz okunmadı.' },
    sag: { baslik: 'Master için', satirlar: sagSatirlari(v), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: devamEylemi(b.ileri),
  };
}
