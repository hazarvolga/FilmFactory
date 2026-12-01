import { createContext } from 'react';

/** Bir kaynağın son okuması: hangi tazelik anahtarıyla istendiği, sözü ve (bittiyse) sonucu. */
export interface OnbellekKaydi {
  tazelik: string;
  soz: Promise<unknown>;
  bitti: boolean;
  deger?: unknown;
  hata?: string;
}

export interface KolonOnbellegi {
  /** Aynı (slug, kaynak, tazelik) için bitmiş ya da süren kayıt; yoksa undefined. */
  al: (slug: string, kaynak: string, tazelik: string) => OnbellekKaydi | undefined;
  /** Kayıt yoksa `uret` ile başlatır, varsa aynı sözü döndürür (aynı anda iki istek gitmez). */
  getir: (slug: string, kaynak: string, tazelik: string, uret: () => Promise<unknown>) => Promise<unknown>;
}

const hataMetni = (e: unknown) => (e instanceof Error ? e.message : String(e));

/**
 * Sayfa düzeyi kolon verisi önbelleği: anahtar (slug, kaynak); yalnız en son tazelik tutulur. Adımlar arası
 * geçişte aynı kaynak yeniden çekilmez; çekmece ile kolonlar aynı okumayı paylaşır.
 */
export function onbellekOlustur(): KolonOnbellegi {
  const kayitlar = new Map<string, OnbellekKaydi>();
  const anahtar = (slug: string, kaynak: string) => `${slug}|${kaynak}`;
  return {
    al: (slug, kaynak, tazelik) => {
      const k = kayitlar.get(anahtar(slug, kaynak));
      return k && k.tazelik === tazelik ? k : undefined;
    },
    getir: (slug, kaynak, tazelik, uret) => {
      const a = anahtar(slug, kaynak);
      const var_ = kayitlar.get(a);
      if (var_ && var_.tazelik === tazelik) return var_.soz;
      const soz = uret();
      const kayit: OnbellekKaydi = { tazelik, soz, bitti: false };
      kayitlar.set(a, kayit);
      soz.then(
        (d) => { if (kayitlar.get(a) === kayit) kayitlar.set(a, { ...kayit, bitti: true, deger: d }); },
        (e: unknown) => { if (kayitlar.get(a) === kayit) kayitlar.set(a, { ...kayit, bitti: true, hata: hataMetni(e) }); },
      );
      return soz;
    },
  };
}

/** Sağlayıcı yoksa her kanca kendi önbelleğini kullanır (tek başına sınanan bileşenler bugünkü gibi çalışır). */
export const KolonOnbellegiBaglami = createContext<KolonOnbellegi | null>(null);
