import type { AdimEylemTanimi, KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import { devamEylemi } from '../eylemler';
import type { KolonVerisi } from '../useKolonVerisi';
import { dizi } from './ortak';

function solSatirlari(v: KolonVerisi): KolonSatiri[] {
  if (!v.master) return [];
  const masterlar = dizi(v.master.masters);
  return [
    { id: 'master', etiket: 'Master', deger: masterlar.length ? `${masterlar.length} dosya` : 'Master yok', durum: masterlar.length ? 'ok' : 'eksik' },
    { id: 'rapor', etiket: 'Lisans raporu', deger: v.master.license_report_exists ? 'var' : 'yok', durum: v.master.license_report_exists ? 'ok' : 'eksik' },
  ];
}

function sagSatirlari(v: KolonVerisi, b: KolonBaglami): KolonSatiri[] {
  const bolge = dizi(b.bolge);
  return [
    { id: 'bolge', etiket: 'Gösterim bölgesi', deger: bolge.length ? bolge.join(', ') : 'bölge yok', durum: bolge.length ? 'ok' : 'eksik' },
  ];
}

/** Son adım: hedef yok, düğme yerine durum metni (rapor varsa "Film teslime hazır", yoksa "Lisans raporu yok"). */
function sonEylem(v: KolonVerisi, b: KolonBaglami): AdimEylemTanimi {
  const durum = (metin: string): AdimEylemTanimi => ({ metin, tur: 'devam', hedefId: null, devreDisi: false, neden: null });
  if (b.hatalar.master) return durum('Lisans durumu okunamadı');
  if (!v.master) return durum('Son adım');
  return durum(v.master.license_report_exists ? 'Film teslime hazır' : 'Lisans raporu yok');
}

/** 13 Teslim: sol masterlar ve lisans raporu; sağ bölge; son adımsa teslim durumu. */
export function teslimKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  return {
    sol: { baslik: 'Masterlar ve lisans', satirlar: solSatirlari(v), bos: 'Bu adımın girdisi henüz okunmadı.', bosHedef: { id: 'uretim:master', ad: '4K Master' } },
    sag: { baslik: 'Teslim', satirlar: sagSatirlari(v, b), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: b.ileri ? devamEylemi(b.ileri) : sonEylem(v, b),
  };
}
