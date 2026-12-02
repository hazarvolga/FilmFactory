import type { UretimDurum } from '../../../lib/uretimDurum';

/** Üç kolon kabuğunun saf veri tipleri: yan kolonlar ve tek alt eylem bu tanımlardan çizilir. */
export type SatirDurumu = 'ok' | 'uyari' | 'eksik' | 'bilgi';

export interface KolonSatiri {
  id: string;
  etiket: string;
  deger?: string;
  ozet?: string;
  durum?: SatirDurumu;
  /** Varsa satırda "Çekmecede aç" düğmesi çıkar. */
  planId?: string;
  /** Varsa satırda "Git" düğmesi çıkar (seçim anahtarı: 13 adım kimliği ya da adres). */
  adimId?: string;
  /** Aynı kolondaki satır grubu; değiştiği yerde ara başlık çizilir. */
  bolum?: string;
}

export interface KolonIcerigi {
  baslik: string;
  satirlar: KolonSatiri[];
  /** Satır yokken gösterilen metin. */
  bos: string;
  /** Satır yokken "<ad>'a git" düğmesinin hedefi (spec §14). */
  bosHedef?: AdimBag;
}

export interface AdimEylemTanimi {
  metin: string;
  tur: 'devam' | 'onay';
  /** null: son adım, düğme yerine durum metni çizilir. */
  hedefId: string | null;
  devreDisi: boolean;
  /** Düğmenin yanındaki uyarı ya da (hedef yoksa) durumun nedeni. */
  neden: string | null;
}

export interface KolonTanimi {
  sol: KolonIcerigi;
  sag: KolonIcerigi;
  eylem: AdimEylemTanimi;
  /** Sol kolonun altında Çekim'in plan seçimine yazan düğme (iş başlatmaz). */
  secim?: { metin: string; planlar: string[] };
}

/** Alt eylemdeki "Geri" ve "Şimdiki adıma dön" hedefi. */
export interface AdimBag {
  id: string;
  ad: string;
  /** Dönüş hedefi hazırlık `simdi`si değil, ilk "sıradaki" üretim adımıysa (metin "Sıradaki adıma dön"). */
  sirada?: boolean;
}

/** Kolon tanımı işlevlerinin veri dışı girdisi: sayfanın sonraki adımı ve kaynak okuma hataları. */
export interface KolonBaglami {
  /** Sayfanın birleşik listesinde bir sonraki adım; yoksa son adım. */
  ileri: AdimBag | null;
  /** Kaynak kimliği → okuma hatası (kaynak okunamadıysa veri "bilinmiyor"dur, engel sayılmaz). */
  hatalar: Partial<Record<string, string>>;
  /** Filmin gösterim bölgesi (`projectState.territory`). */
  bolge?: string[];
  /** Bu adımın `gui_stages` durumu (`tamam`, `atlandi`, `siradaki`…); tamam/atlandı iken alt eylem uyarı göstermez. */
  asama?: string;
  /** Film kimliği (kuyruk satırını bu filme süzmek için). */
  slug?: string;
  /** `GET /uretim-durum` (doğrulanmış); alınamadıysa null: yeni sinyaller "bilinmiyor". */
  ud?: UretimDurum | null;
}
