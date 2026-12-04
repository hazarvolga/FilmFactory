// Gorsel kalite turu B: manga ekran tonu, derinlige gore incelen siluet kabugu ve hiz cizgisi fonu.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three/webgpu';
import * as stiller from '../stiller/index.js';
import { tonYaricapi, KABUK_M } from '../stiller/manga/malzeme.js';
import { parcaKur } from '../host/parcalar.js';
import { ARKA_PLAN_ISARETI } from '../host/bindirme.js';
import { sahteCtx } from './_ctx.mjs';

const post = { bloom() {}, ao() {}, dof() { return { odak() {} }; }, kontur() {} };

test('ekran tonu: isikta nokta yok, golgede buyur, 0.48 ile sinirli', () => {
  assert.equal(tonYaricapi(0.9), 0);
  assert.ok(tonYaricapi(0) > 0 && tonYaricapi(-0.5) > tonYaricapi(0));
  assert.ok(tonYaricapi(-1) <= 0.48);
});

test('manga: kabuk mesh basina bir kez, ornekli mesh matrisini paylasir; duz zemin kabuksuz; fon arka plan', async () => {
  const ctx = await sahteCtx({}, { parcaKur, post });
  const kup = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardNodeMaterial());
  const zemin = new THREE.Mesh(new THREE.PlaneGeometry(10, 10), new THREE.MeshStandardNodeMaterial());
  const orn = new THREE.InstancedMesh(new THREE.BoxGeometry(), new THREE.MeshStandardNodeMaterial(), 4);
  ctx.scene.add(kup, zemin, orn);
  const s = stiller.uygula(ctx, 'manga', {});
  assert.equal(s.kabuk, 2);
  assert.equal(zemin.children.length, 0);
  assert.equal(kup.children[0].material.side, THREE.BackSide);
  assert.equal(orn.children[0].instanceMatrix, orn.instanceMatrix);
  const fon = ctx.scene.getObjectByName('ff-manga-hiz-cizgisi');
  assert.ok(fon && fon.userData[ARKA_PLAN_ISARETI] === true);
  assert.ok(KABUK_M > 0.005 && KABUK_M < 0.03);
});

test('manga: secenekler kapatilabilir', async () => {
  const ctx = await sahteCtx({}, { parcaKur, post });
  const kup = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardNodeMaterial());
  ctx.scene.add(kup);
  const s = stiller.uygula(ctx, 'manga', { kabuk: false, hiz_cizgisi: false, ekran_tonu: false });
  assert.equal(s.kabuk, 0);
  assert.equal(ctx.scene.getObjectByName('ff-manga-hiz-cizgisi'), undefined);
  assert.ok(kup.material.isMeshToonNodeMaterial);
});
