import type { AdimEylemTanimi, KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import { devamEylemi } from '../eylemler';
import type { KolonVerisi } from '../useKolonVerisi';
import { dizi, izlenmiyor } from './ortak';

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
    izlenmiyor('yol', 'Rapor yolu', 'master verisi yolu bildirmiyor'),
  ];
}

/** Son adım: hedef yok; rapor varsa "Film teslime hazır", yoksa (biliniyorsa) devre dışı. */
function sonEylem(v: KolonVerisi, b: KolonBaglami): AdimEylemTanimi {
  if (b.hatalar.master) return { metin: 'Son adım', tur: 'devam', hedefId: null, devreDisi: false, neden: 'Lisans durumu okunamadı' };
  if (!v.master) return { metin: 'Son adım', tur: 'devam', hedefId: null, devreDisi: false, neden: null };
  return v.master.license_report_exists
    ? { metin: 'Film teslime hazır', tur: 'devam', hedefId: null, devreDisi: false, neden: null }
    : { metin: 'Film teslime hazır', tur: 'devam', hedefId: null, devreDisi: true, neden: 'Lisans raporu yok' };
}

/** 13 Teslim: sol masterlar ve lisans raporu; sağ bölge; son adımsa teslim durumu. */
export function teslimKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  return {
    sol: { baslik: 'Masterlar ve lisans', satirlar: solSatirlari(v), bos: 'Bu adımın girdisi henüz okunmadı.', bosHedef: { id: 'uretim:master', ad: '4K Master' } },
    sag: { baslik: 'Teslim', satirlar: sagSatirlari(v, b), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: b.ileri ? devamEylemi(b.ileri) : sonEylem(v, b),
  };
}
