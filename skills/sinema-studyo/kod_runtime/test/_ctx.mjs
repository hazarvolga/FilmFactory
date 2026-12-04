// Node testleri icin tarayicisiz ctx: gercek three nesneleri, renderer yok.
import * as THREE from 'three/webgpu';
import * as TSL from 'three/tsl';
import { ctxKur } from '../cekirdek/ctx.js';
import { cfgYap } from '../araclar/html_kur.mjs';

export async function sahteCtx(ek = {}, ekler = {}) {
  const cfg = { ...cfgYap({ mod: 'serbest', modul_url: 'x.mjs' }), ...ek };
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(40, 16 / 9, 0.1, 1000);
  return ctxKur(cfg, null, scene, camera, { THREE, TSL, ...ekler });
}
