// S3 onizleme kare kuyrugu (H2): cizim surerken gelen istekler dusmez. Bekleyenler birlestirilir, yalniz en son
// istenen kare cizilir; ama her istek kendi `i` degeriyle tam bir yanit alir (kare-tamam ya da hata).

/**
 * @param {(i:number) => Promise<void>} kareCiz
 * @param {(mesaj:object) => void} gonder
 * @returns {{iste:(i:number)=>Promise<boolean>, mesgulMu:()=>boolean}}
 */
export function kareKuyrugu(kareCiz, gonder) {
  let bekleyen = [];
  let calisiyor = false;

  async function pompa() {
    calisiyor = true;
    try {
      while (bekleyen.length) {
        const grup = bekleyen;
        bekleyen = [];
        let hata = null;
        try {
          await kareCiz(grup[grup.length - 1].i);
        } catch (h) {
          hata = h;
        }
        for (const istek of grup) {
          gonder(hata ? { tur: 'hata', i: istek.i, mesaj: String(hata?.message ?? hata) } : { tur: 'kare-tamam', i: istek.i });
          istek.bitti(!hata);
        }
      }
    } finally {
      calisiyor = false;
    }
  }

  return {
    iste(i) {
      return new Promise((bitti) => {
        bekleyen = [...bekleyen, { i, bitti }];
        if (!calisiyor) pompa();
      });
    },
    mesgulMu: () => calisiyor,
  };
}
