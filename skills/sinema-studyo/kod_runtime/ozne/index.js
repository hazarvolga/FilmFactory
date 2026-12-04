// Ozne kaydi: kur(ctx, tarif) -> {nesne, ekler, hedef}. tarif S4 ozne: {tur: prosedurel|glb|yok, ad, glb_id, olcek, konum}.
import * as heykel from './heykel.js';
import * as kup_izgara from './kup_izgara.js';
import * as karahindiba from './karahindiba.js';
import * as arazi from './arazi.js';
import * as kedi_siluet from './kedi_siluet.js';
import { ayarCoz, hedefNoktasi, yerlestir } from './ortak.js';

export const KAYIT = Object.freeze({ heykel, kup_izgara, karahindiba, arazi, kedi_siluet });
export const ADLAR = Object.freeze(Object.keys(KAYIT));
export const TURLER = Object.freeze(['prosedurel', 'glb', 'yok']);

async function glbKur(ctx, t) {
  if (!ctx.varlik) throw new Error('GLB oznesi icin ctx.varlik yok');
  const sahne = await ctx.varlik.glb(t.glb_id);
  const nesne = sahne.scene ?? sahne;
  nesne.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  yerlestir(nesne, ayarCoz(t));
  return { nesne, ekler: [], hedef: hedefNoktasi(ctx, nesne, 0.5) };
}

/**
 * Ozneyi kurar ve sahneye ekler. "yok" icin nesne null.
 * @param {object} ctx @param {object} [tarif]
 */
export async function kur(ctx, tarif = {}) {
  const tur = tarif.tur ?? 'prosedurel';
  if (!TURLER.includes(tur)) throw new Error(`bilinmeyen ozne turu: ${tur}`);
  if (tur === 'yok') return { nesne: null, ekler: [], hedef: [0, 0.9, 0] };
  let sonuc;
  if (tur === 'glb') {
    sonuc = await glbKur(ctx, tarif);
  } else {
    const m = KAYIT[tarif.ad ?? 'heykel'];
    if (!m) throw new Error(`bilinmeyen ozne: ${tarif.ad} (gecerli: ${ADLAR.join(', ')})`);
    sonuc = m.kur(ctx, tarif);
  }
  ctx.scene.add(sonuc.nesne, ...sonuc.ekler);
  return sonuc;
}
