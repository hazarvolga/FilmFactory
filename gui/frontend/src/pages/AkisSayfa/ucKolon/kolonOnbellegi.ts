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
  /** Aynı (slug, kaynak, tazelik) için başarıyla bitmiş ya da süren kayıt; hatalı kayıt yok sayılır (sonraki okuma yeniden çeker). */
  al: (slug: string, kaynak: string, tazelik: string) => OnbellekKaydi | undefined;
  /** Kayıt yoksa (ya da hatalıysa) `uret` ile başlatır, süren varsa aynı sözü döndürür (aynı anda iki istek gitmez). */
  getir: (slug: string, kaynak: string, tazelik: string, uret: () => Promise<unknown>) => Promise<unknown>;
  /** Filmin tazelik nesli: yazım ya da elle yenileme artırır; okuyanlar tazelik anahtarına katar. */
  nesil: (slug: string) => number;
  /** Filmi bayat sayar (ortadaki ekranın yazımı, "Yeniden dene"): sonraki okuma her kaynağı yeniden çeker. */
  bayatla: (slug: string) => void;
  /** Film dışı paylaşılan kaynağın nesli (`/api/queue`): yalnız o kaynağın tazelik anahtarına katılır. */
  kaynakNesli: (kaynak: string) => number;
  /** Paylaşılan kaynağı bütün filmler için bayat sayar (kuyruk yazımı); diğer kaynaklar yeniden çekilmez. */
  kaynakBayatla: (kaynak: string) => void;
}

const hataMetni = (e: unknown) => (e instanceof Error ? e.message : String(e));

/**
 * Sayfa düzeyi kolon verisi önbelleği: anahtar (slug, kaynak); yalnız en son tazelik tutulur. Adımlar arası geçişte
 * aynı kaynak yeniden çekilmez; çekmece ile kolonlar aynı okumayı paylaşır. Film nesli (yazım/elle yenileme) tazelik
 * anahtarının parçasıdır: bir kolonda "Yeniden dene" ile yeni açılan çekmece aynı tazelikte buluşur.
 */
export function onbellekOlustur(): KolonOnbellegi {
  const kayitlar = new Map<string, OnbellekKaydi>();
  const nesiller = new Map<string, number>();
  const kaynakNesilleri = new Map<string, number>();
  const anahtar = (slug: string, kaynak: string) => `${slug}|${kaynak}`;
  const gecerli = (k: OnbellekKaydi | undefined, tazelik: string) => k !== undefined && k.tazelik === tazelik && k.hata === undefined;
  return {
    al: (slug, kaynak, tazelik) => {
      const k = kayitlar.get(anahtar(slug, kaynak));
      return gecerli(k, tazelik) ? k : undefined;
    },
    getir: (slug, kaynak, tazelik, uret) => {
      const a = anahtar(slug, kaynak);
      const var_ = kayitlar.get(a);
      if (var_ && gecerli(var_, tazelik)) return var_.soz;
      const soz = uret();
      const kayit: OnbellekKaydi = { tazelik, soz, bitti: false };
      kayitlar.set(a, kayit);
      soz.then(
        (d) => { if (kayitlar.get(a) === kayit) kayitlar.set(a, { ...kayit, bitti: true, deger: d }); },
        (e: unknown) => { if (kayitlar.get(a) === kayit) kayitlar.set(a, { ...kayit, bitti: true, hata: hataMetni(e) }); },
      );
      return soz;
    },
    nesil: (slug) => nesiller.get(slug) ?? 0,
    bayatla: (slug) => { nesiller.set(slug, (nesiller.get(slug) ?? 0) + 1); },
    kaynakNesli: (kaynak) => kaynakNesilleri.get(kaynak) ?? 0,
    kaynakBayatla: (kaynak) => { kaynakNesilleri.set(kaynak, (kaynakNesilleri.get(kaynak) ?? 0) + 1); },
  };
}

/** Sağlayıcı yoksa her kanca kendi önbelleğini kullanır (tek başına sınanan bileşenler bugünkü gibi çalışır). */
export const KolonOnbellegiBaglami = createContext<KolonOnbellegi | null>(null);
