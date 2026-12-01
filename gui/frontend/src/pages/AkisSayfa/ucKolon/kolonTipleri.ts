/** Üç kolon kabuğunun saf veri tipleri: yan kolonlar ve tek alt eylem bu tanımlardan çizilir. */
export type SatirDurumu = 'ok' | 'uyari' | 'eksik' | 'bilgi';

export interface KolonSatiri {
  id: string;
  etiket: string;
  deger?: string;
  durum?: SatirDurumu;
  /** Varsa satırda "Çekmecede aç" düğmesi çıkar. */
  planId?: string;
  /** Varsa satırda "Git" düğmesi çıkar (birleşik adım kimliği). */
  adimId?: string;
  /** Aynı kolondaki satır grubu; değiştiği yerde ara başlık çizilir. */
  bolum?: string;
}

export interface KolonIcerigi {
  baslik: string;
  satirlar: KolonSatiri[];
  /** Satır yokken gösterilen metin. */
  bos: string;
}

export interface AdimEylemTanimi {
  metin: string;
  tur: 'devam' | 'onay';
  hedefId: string | null;
  devreDisi: boolean;
  neden: string | null;
}

export interface KolonTanimi {
  sol: KolonIcerigi;
  sag: KolonIcerigi;
  eylem: AdimEylemTanimi;
}

/** Alt eylemdeki "Geri" ve "Şimdiki adıma dön" hedefi. */
export interface AdimBag {
  id: string;
  ad: string;
}
