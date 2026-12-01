import type { AdimEylemTanimi, KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import { devamEylemi } from '../eylemler';
import type { KolonVerisi } from '../useKolonVerisi';
import { dizi } from './ortak';

/** Rapor satırı: varlık `GET /master`'dan, güncellik `uretim-durum.lisans`'tan (rapor kurgudan eskiyse uyarı). */
function raporSatiri(var_: boolean, b: KolonBaglami): KolonSatiri {
  if (!var_) return { id: 'rapor', etiket: 'Lisans raporu', deger: 'yok', durum: 'eksik' };
  if (b.ud?.lisans === 'eski') return { id: 'rapor', etiket: 'Lisans raporu', deger: 'var · kurgudan eski', durum: 'uyari' };
  const guncel = b.ud?.lisans === 'guncel';
  return { id: 'rapor', etiket: 'Lisans raporu', deger: guncel ? 'var · güncel' : 'var · güncelliği bilinmiyor', durum: guncel ? 'ok' : 'uyari' };
}

function solSatirlari(v: KolonVerisi, b: KolonBaglami): KolonSatiri[] {
  if (!v.master) return [];
  const masterlar = dizi(v.master.masters);
  return [
    { id: 'master', etiket: 'Master', deger: masterlar.length ? `${masterlar.length} dosya` : 'Master yok', durum: masterlar.length ? 'ok' : 'eksik' },
    raporSatiri(Boolean(v.master.license_report_exists), b),
  ];
}

function sagSatirlari(v: KolonVerisi, b: KolonBaglami): KolonSatiri[] {
  const bolge = dizi(b.bolge);
  return [
    { id: 'bolge', etiket: 'Gösterim bölgesi', deger: bolge.length ? bolge.join(', ') : 'bölge yok', durum: bolge.length ? 'ok' : 'eksik' },
  ];
}

/** Teslim özeti master dosyası ve güncel rapor gerektirir. */
function sonEylem(v: KolonVerisi, b: KolonBaglami): AdimEylemTanimi {
  const durum = (metin: string): AdimEylemTanimi => ({ metin, tur: 'devam', hedefId: null, devreDisi: false, neden: null });
  if (b.hatalar.master) return durum('Lisans durumu okunamadı');
  if (!v.master) return durum('Son adım');
  if (!v.master.license_report_exists) return durum('Lisans raporu yok');
  if (b.ud?.lisans === 'eski') return durum('Lisans raporu kurgudan eski');
  if (!dizi(v.master.masters).length) return durum('Master yok');
  if (b.ud?.lisans !== 'guncel') return durum('Lisans raporunun güncelliği bilinmiyor');
  return durum('Film teslime hazır');
}

/** 13 Teslim: sol masterlar ve lisans raporu (var/eski); sağ bölge; son adımsa teslim durumu. Yazan yol yok. */
export function teslimKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  return {
    sol: { baslik: 'Masterlar ve lisans', satirlar: solSatirlari(v, b), bos: 'Bu adımın girdisi henüz okunmadı.', bosHedef: { id: 'master', ad: '12 Master' } },
    sag: { baslik: 'Teslim', satirlar: sagSatirlari(v, b), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: b.ileri ? devamEylemi(b.ileri) : sonEylem(v, b),
  };
}
