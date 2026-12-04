// Faz 2 ve 3 gercek render dumanlari (FF_KOD_TESTS=1): her parca icin tmp klasorde --verify ve 0/orta/son kare.
import { test } from 'node:test';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { dumanAtla, modulDumani, duman } from './_duman.mjs';
import { modulUrl } from '../araclar/html_kur.mjs';
import { OZNE_KAMERA, ozneTarifi } from './sahneler/ozne_tarifleri.mjs';

const KOK = join(dirname(fileURLToPath(import.meta.url)), '..');
const atla = dumanAtla();

test('post: isik + bloom + DOF dumani', { skip: atla }, () => {
  modulDumani(join(KOK, 'test', 'sahneler', 'post_dumani.mjs'));
});

const ATMOSFERLER = ['sis', 'kar_firtinasi', 'orman_isigi', 'sualti', 'gece_okyanus', 'bulut_ustu', 'col_tozu', 'gece_sehir', 'uzay'];
for (const ad of ATMOSFERLER) {
  test(`atmosfer ${ad} dumani`, { skip: atla }, () => {
    duman({ mod: 'serbest', modul_url: modulUrl(join(KOK, 'test', 'sahneler', 'atmosfer_dumani.mjs')), set: { atmosfer: ad } });
  });
}

const KAMERALAR = {
  orbit: { hareket: 'orbit', lens_mm: 35, baslangic_mesafe: 6, bitis_mesafe: 6, yukselme_derece: 12 },
  rack_focus: { hareket: 'rack_focus', lens_mm: 85, baslangic_mesafe: 5, bitis_mesafe: 5, yukselme_derece: 4,
    dof: { acik: true, f_stop: 1.8, odak_m: 3 }, rack_focus: { odak_baslangic_m: 2.2, odak_bitis_m: 9 } },
};
for (const [ad, kamera] of Object.entries(KAMERALAR)) {
  test(`kamera ${ad} dumani (host plan kamerasi)`, { skip: atla }, () => {
    duman({ mod: 'serbest', modul_url: modulUrl(join(KOK, 'test', 'sahneler', 'kamera_dumani.mjs')), kamera });
  });
}

for (const ad of Object.keys(OZNE_KAMERA)) {
  test(`ozne ${ad} dumani (tarif kipi)`, { skip: atla }, () => {
    duman({ mod: 'tarif', tarif: ozneTarifi(ad) });
  });
}

for (const ad of ['karahindiba', 'kar_vadisi', 'patlayan_kupler']) {
  test(`ornek ${ad}.mjs dumani`, { skip: atla }, () => {
    modulDumani(join(KOK, 'ornekler', `${ad}.mjs`), { frames: 48 });
  });
}

const DONUSUMLER = ['akan_malzeme', 'parcaciga_dagilma', 'patlama_toplanma', 'nokta_bulutu'];
for (const ad of DONUSUMLER) {
  test(`donusum ${ad} dumani`, { skip: atla }, () => {
    duman({ mod: 'serbest', modul_url: modulUrl(join(KOK, 'test', 'sahneler', 'donusum_dumani.mjs')), set: { donusum: ad } });
  });
}
