import { aralik } from 'ff/cekirdek/zaman.js';
import { MeshSurfaceSampler } from 'three/addons/math/MeshSurfaceSampler.js';
export const duration = 2.0;
export async function init(ctx) {
  const r = ctx.prng('a'); ctx.post.bloom({ esik: 0.9 }); globalThis.x = r();
}
export function renderAt(t) {
  const p = aralik(t, 0, 1); return p;
}
