export const duration = 2.0;
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
export async function yukle(buf) { return new GLTFLoader().parseAsync(buf, ''); }
export async function init(ctx) {}
export function renderAt(t) {}
