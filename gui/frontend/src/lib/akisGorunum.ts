/** Akış görünümü tercihi: yeni tek sayfa (akis2) ya da eski yönlendirici (akis). Yalnız bu tarayıcıda saklanır. */
export type AkisGorunum = 'yeni' | 'eski';

export const AKIS_GORUNUM_ANAHTARI = 'filmfactory.akisGorunum';

const varsayilanDepo = (): Storage | undefined => {
  try { return window.localStorage; } catch { return undefined; }
};

/** Yalnız saklı değer 'eski' ise eski; diğer her durum ve her depo hatası yeni. */
export function okuGorunum(depo?: Pick<Storage, 'getItem'>): AkisGorunum {
  try {
    const d = depo ?? varsayilanDepo();
    return d?.getItem(AKIS_GORUNUM_ANAHTARI) === 'eski' ? 'eski' : 'yeni';
  } catch {
    return 'yeni';
  }
}

export function yazGorunum(g: AkisGorunum, depo?: Pick<Storage, 'setItem'>): void {
  try {
    (depo ?? varsayilanDepo())?.setItem(AKIS_GORUNUM_ANAHTARI, g);
  } catch {
    /* depo kapalı/dolu: tercih kaydedilemez, görünüm yine de çalışır */
  }
}

export function varsayilanAkisAsamasi(depo?: Pick<Storage, 'getItem'>): 'akis2' | 'akis' {
  return okuGorunum(depo) === 'eski' ? 'akis' : 'akis2';
}
