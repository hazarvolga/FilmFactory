import { saturation } from 'three/tsl';
export const duration = 2.0;
export async function init(ctx) {
  const n = saturation(ctx.TSL.color(1, 0, 0), 2);
}
export function renderAt(t) {

}
