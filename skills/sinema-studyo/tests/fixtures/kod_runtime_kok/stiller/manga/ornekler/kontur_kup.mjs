// Manga stil ornegi (sahte kok).
export const duration = 2.0;
let kup;
export async function init(ctx) {
  kup = ctx.parca.ozne.kur("kup_izgara", { olcek: 1.0 });
  ctx.scene.add(kup);
}
export function renderAt(t) {
  kup.rotation.x = t * 0.5;
}
