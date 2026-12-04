// Patlama ve geri toplanma: ornekli parcalar (kup izgarasi) ya da yuzeyden kesilmis kucuk kupler.
// konum = ev + yon * mesafe * a(p); "disari": patlar ve geri toplanir, "iceri": dagilmis halden toplanir.
import { aralik, egri } from '../cekirdek/zaman.js';
import { ayarCoz, meshler, sinirKutusu, yuzeyOrnekle } from './ortak.js';

export const VARSAYILAN = { baslangic_s: 0.5, bitis_s: 3.5, yon: 'disari', mesafe: 1.4, parca_sayisi: 1500 };

/** Dagilma miktari a(p) in [0,1]. */
export function dagilim(yon, p) {
  if (yon === 'iceri') return 1 - egri.girisCikis(p);
  if (p < 0.45) return egri.cikis(p / 0.45);
  if (p < 0.55) return 1;
  return 1 - egri.girisCikis((p - 0.55) / 0.45);
}

/** Saf cekirdek parlakligi: parcalar dagildikca merkezdeki isik guclenir (0.35 .. 1). */
export function cekirdekParlakligi(miktar) {
  const m = Math.min(1, Math.max(0, miktar));
  return 0.35 + 0.65 * Math.sqrt(m);
}

/** Saf durum. */
export function durum(ayar, t) {
  const a = ayarCoz(ayar, VARSAYILAN);
  const p = aralik(t, a.baslangic_s, a.bitis_s);
  return { p, a: dagilim(a.yon, p) };
}

function tabloKur(ctx, evler, merkez, a) {
  const n = evler.length / 3;
  const r = ctx.prng('donusum:patlama:yon');
  const yon = new Float32Array(n * 3), mesafe = new Float32Array(n), eksen = new Float32Array(n * 3), aci = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    let dx = evler[i * 3] - merkez[0], dy = evler[i * 3 + 1] - merkez[1], dz = evler[i * 3 + 2] - merkez[2];
    dx += (r() - 0.5) * 0.4; dy += (r() - 0.5) * 0.4 + 0.15; dz += (r() - 0.5) * 0.4;
    const l = Math.hypot(dx, dy, dz) || 1;
    yon.set([dx / l, dy / l, dz / l], i * 3);
    mesafe[i] = a.mesafe * (0.45 + r() * 0.75);
    const ex = r() - 0.5, ey = r() - 0.5, ez = r() - 0.5, el = Math.hypot(ex, ey, ez) || 1;
    eksen.set([ex / el, ey / el, ez / el], i * 3);
    aci[i] = (r() - 0.5) * 8;
  }
  return { yon, mesafe, eksen, aci };
}

/** Saf ofsetler: i. parcanin dunya kaymasi ve donus acisi. */
export function ofsetler(tablo, miktar, cikti) {
  const n = tablo.mesafe.length;
  const o = cikti ?? new Float32Array(n * 4);
  for (let i = 0; i < n; i++) {
    const m = tablo.mesafe[i] * miktar;
    o[i * 4] = tablo.yon[i * 3] * m;
    o[i * 4 + 1] = tablo.yon[i * 3 + 1] * m - 0.6 * miktar * miktar * (tablo.mesafe[i] / 3);
    o[i * 4 + 2] = tablo.yon[i * 3 + 2] * m;
    o[i * 4 + 3] = tablo.aci[i] * miktar;
  }
  return o;
}

function orneklileriSur(ctx, mesh, a, merkez) {
  const { THREE } = ctx;
  const n = mesh.count;
  const tabanlar = [], evler = new Float32Array(n * 3);
  const mx = new THREE.Matrix4(), p = new THREE.Vector3();
  mesh.updateMatrixWorld(true);
  for (let i = 0; i < n; i++) {
    mesh.getMatrixAt(i, mx);
    tabanlar.push(mx.clone());
    p.setFromMatrixPosition(mx).applyMatrix4(mesh.matrixWorld);
    evler.set([p.x, p.y, p.z], i * 3);
  }
  const tablo = tabloKur(ctx, evler, merkez, a);
  const ters = new THREE.Matrix3().getNormalMatrix(new THREE.Matrix4().copy(mesh.matrixWorld).invert());
  const olcek = 1 / mesh.matrixWorld.getMaxScaleOnAxis();
  const o = new Float32Array(n * 4), q = new THREE.Quaternion(), e = new THREE.Vector3(), r = new THREE.Matrix4();
  const kayma = new THREE.Vector3(), konum = new THREE.Vector3();
  return {
    tablo,
    yaz(miktar) {
      ofsetler(tablo, miktar, o);
      for (let i = 0; i < n; i++) {
        e.fromArray(tablo.eksen, i * 3);
        q.setFromAxisAngle(e, o[i * 4 + 3]);
        r.makeRotationFromQuaternion(q);
        mx.copy(tabanlar[i]);
        konum.setFromMatrixPosition(mx);
        mx.setPosition(0, 0, 0).premultiply(r);
        kayma.set(o[i * 4], o[i * 4 + 1], o[i * 4 + 2]).applyMatrix3(ters).multiplyScalar(olcek);
        mx.setPosition(konum.add(kayma));
        mesh.setMatrixAt(i, mx);
      }
      mesh.instanceMatrix.needsUpdate = true;
    },
  };
}

function yuzeyParcalari(ctx, hedef, a, merkez, kutu) {
  const { THREE } = ctx;
  const ornek = yuzeyOrnekle(ctx, hedef, Math.min(a.parca_sayisi, 3000), 'patlama_toplanma');
  const boy = Math.max(...kutu.boyut) * 0.035;
  const kaynak = meshler(hedef)[0].material;
  const mat = new THREE.MeshStandardNodeMaterial({ color: kaynak.color ?? 0xcccccc, roughness: 0.5, metalness: kaynak.metalness ?? 0 });
  const mesh = new THREE.InstancedMesh(new THREE.BoxGeometry(boy, boy, boy), mat, ornek.sayi);
  const mx = new THREE.Matrix4();
  for (let i = 0; i < ornek.sayi; i++) {
    mx.makeTranslation(ornek.konum[i * 3], ornek.konum[i * 3 + 1], ornek.konum[i * 3 + 2]);
    mesh.setMatrixAt(i, mx);
  }
  mesh.castShadow = true;
  return { mesh, sur: orneklileriSur(ctx, mesh, a, merkez) };
}

/** @param {object} ctx @param {object} hedef @param {object} [hamAyar] */
export function kur(ctx, hedef, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  const kutu = sinirKutusu(ctx, hedef);
  const merkez = [kutu.merkez[0], kutu.min[1] + kutu.boyut[1] * 0.4, kutu.merkez[2]];
  const ozel = hedef.userData?.ffParcalar?.mesh;
  if (ozel) {
    const sur = orneklileriSur(ctx, ozel, a, merkez);
    const esler = hedef.userData.ffParcalar.esler ?? [];
    const cekirdek = hedef.userData.ffCekirdek ?? null;
    return {
      nesne: null,
      tablo: sur.tablo,
      durum: (t) => durum(a, t),
      guncelle(t) {
        const d = durum(a, t);
        sur.yaz(d.a);
        for (const e of esler) {
          e.instanceMatrix.array.set(ozel.instanceMatrix.array);
          e.instanceMatrix.needsUpdate = true;
        }
        if (cekirdek) cekirdek.parlaklik(cekirdekParlakligi(d.a));
      },
    };
  }
  const { mesh, sur } = yuzeyParcalari(ctx, hedef, a, merkez, kutu);
  const asil = meshler(hedef);
  return {
    nesne: mesh,
    tablo: sur.tablo,
    durum: (t) => durum(a, t),
    guncelle(t) {
      const d = durum(a, t);
      const butun = d.a <= 1e-4;
      for (const m of asil) m.visible = butun;
      mesh.visible = !butun;
      sur.yaz(d.a);
    },
  };
}
