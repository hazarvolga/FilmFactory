/** Arayüz teması tercihi: yeni tasarım dili (tema-yeni sınıfı) ya da eski görünüm. Yalnız bu tarayıcıda saklanır. */
export type Tema = 'yeni' | 'eski';

export const TEMA_ANAHTARI = 'filmfactory.tema';

const varsayilanDepo = (): Storage | undefined => {
  try { return window.localStorage; } catch { return undefined; }
};

/** Yalnız saklı değer 'eski' ise eski; diğer her durum ve her depo hatası yeni. */
export function okuTema(depo?: Pick<Storage, 'getItem'>): Tema {
  try {
    const d = depo ?? varsayilanDepo();
    return d?.getItem(TEMA_ANAHTARI) === 'eski' ? 'eski' : 'yeni';
  } catch {
    return 'yeni';
  }
}

export function yazTema(t: Tema, depo?: Pick<Storage, 'setItem'>): void {
  try {
    (depo ?? varsayilanDepo())?.setItem(TEMA_ANAHTARI, t);
  } catch {
    /* depo kapalı/dolu: tercih kaydedilemez, tema bu ziyaret için yine de çalışır */
  }
}
