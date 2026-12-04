// Host kaynak korumasi (I2): modul yuklenmeden once fetch, XMLHttpRequest.open ve Image.src sarilir.
// Yalniz beyaz liste gecer: ff/ ve three/ kokleri (onek), cfg varliklari ve bake_url (tam adres), data: ve blob:.
// Reddedilen istek "FF konsol hatasi" ile bildirilir; host bu bildirimi hatalara yazar ve kare yakalama durur.

const SERBEST_SEMALAR = new Set(['data:', 'blob:']);

function normalUrl(ham, taban) {
  try {
    return new URL(String(ham), taban);
  } catch {
    return null;
  }
}

/**
 * @param {string} ham istenen adres
 * @param {{onekler:string[], tamlar:string[]}} kokler
 * @param {string} [taban] goreli adres tabani
 */
export function izinliUrl(ham, kokler, taban = undefined) {
  const u = normalUrl(ham, taban);
  if (!u) return false;
  if (SERBEST_SEMALAR.has(u.protocol)) return true;
  const href = u.href;
  if (kokler.tamlar.includes(href)) return true;
  return kokler.onekler.some((onek) => href.startsWith(onek));
}

/**
 * @param {{ff:string, three:string}} temel cozulmus kok adresleri ('/' ile biter)
 * @param {{varliklar?:Array<{url:string}>, bake_url?:string|null}} cfg
 */
export function korumaKokleri(temel, cfg) {
  const tamlar = (cfg.varliklar ?? []).map((v) => v.url).filter(Boolean);
  if (cfg.bake_url) tamlar.push(cfg.bake_url);
  return { onekler: [temel.ff, temel.three].map((k) => normalUrl(k)?.href).filter(Boolean),
    tamlar: tamlar.map((t) => normalUrl(t)?.href).filter(Boolean) };
}

function istekAdresi(girdi) {
  if (typeof girdi === 'string') return girdi;
  if (girdi && typeof girdi.url === 'string') return girdi.url;
  return String(girdi);
}

/**
 * Ortamdaki fetch, XMLHttpRequest.open ve HTMLImageElement.src setter'ini sarar.
 * @param {object} ortam globalThis ya da sahte ortam
 * @param {{onekler:string[], tamlar:string[]}} kokler
 * @param {(mesaj:string)=>void} hataBildir
 */
export function korumaKur(ortam, kokler, hataBildir) {
  const taban = ortam.location?.href;
  const denetle = (adres) => {
    if (izinliUrl(adres, kokler, taban)) return null;
    const mesaj = `FF konsol hatasi: izinsiz kaynak ${adres}`;
    hataBildir(mesaj);
    return new Error(mesaj);
  };
  if (typeof ortam.fetch === 'function') {
    const asil = ortam.fetch;
    ortam.fetch = function korunanFetch(girdi, secenek) {
      const hata = denetle(istekAdresi(girdi));
      return hata ? Promise.reject(hata) : asil.call(this, girdi, secenek);
    };
  }
  const xhr = ortam.XMLHttpRequest?.prototype;
  if (xhr && typeof xhr.open === 'function') {
    const asilOpen = xhr.open;
    xhr.open = function korunanOpen(metot, adres, ...kalan) {
      const hata = denetle(adres);
      if (hata) throw hata;
      return asilOpen.call(this, metot, adres, ...kalan);
    };
  }
  const img = ortam.HTMLImageElement?.prototype;
  const tanim = img && Object.getOwnPropertyDescriptor(img, 'src');
  if (tanim?.set) {
    Object.defineProperty(img, 'src', { ...tanim, set(deger) {
      const hata = denetle(deger);
      if (hata) throw hata;
      tanim.set.call(this, deger);
    } });
  }
}
