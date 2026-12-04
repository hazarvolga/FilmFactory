// Parcaciga dagilma: hedef yuzeyinden init'te tohumlu N nokta; her parcacigin yolu analitik:
// gecikme = f(yon sirasi), yerel ilerleme q, konum = ev + (yon * mesafe + ruzgar) * q^2 + gurultu(q).
// Hedefin kendisi ayni siraya gore eriyerek kaybolur (alpha maskesi). Hedef `userData.ffParcalar` tasiyorsa
// (karahindiba tohumlari gibi) ornekleme yerine o ornekler ucurulur.
import { aralik, egri } from '../cekirdek/zaman.js';
import { ayarCoz, meshler, sinirKutusu, siraKur, yuzeyOrnekle, YONLER } from './ortak.js';
import { diskBulutu } from '../atmosfer/parcacik_alani.js';

export const VARSAYILAN = { baslangic_s: 0.5, bitis_s: 3.5, yon: 'yukari', parca_sayisi: 6000, mesafe: 2.5,
  ruzgar: [0.8, 0.15, 0.1], gecikme_payi: 0.55 };
// Kademeli kopma payi katalog araligi (katalog.json, _kod_tarif.py _SINIR ile ayni). 1'e yakin pay (1 - pay) * sure
// suresini sifira indirip her taneyi aninda koparirdi; serbest modulden gelen deger de sinirlanir.
const GECIKME_ARALIK = [0.2, 0.9];

/** Saf: cozulmus ayardan sinirli gecikme payi. */
export function gecikmePayi(a) {
  return Math.min(GECIKME_ARALIK[1], Math.max(GECIKME_ARALIK[0], Number(a.gecikme_payi ?? VARSAYILAN.gecikme_payi)));
}

/**
 * Saf parcacik yolu.
 * @param {object} a cozulmus ayar
 * @param {{ev:Float32Array, sira:Float32Array, faz:Float32Array}} tablo
 * @param {{simplex3:Function}} gurultu
 * @param {number} t
 * @param {Float32Array} [cikti]
 * @returns {{p:number, konum:Float32Array, ilerleme:Float32Array}}
 */
export function yol(a, tablo, gurultu, t, cikti) {
  const n = tablo.sira.length;
  const konum = cikti ?? new Float32Array(n * 3);
  const ilerleme = new Float32Array(n);
  const sure = a.bitis_s - a.baslangic_s;
  const pay = gecikmePayi(a);
  const d = YONLER[a.yon] ?? YONLER.yukari;
  for (let i = 0; i < n; i++) {
    const bas = a.baslangic_s + tablo.sira[i] * pay * sure;
    const q = aralik(t, bas, bas + (1 - pay) * sure);
    const e = q * q;
    const f = tablo.faz[i];
    const gx = q > 0 ? gurultu.simplex3(f, q * 2.2, 0.3) * 0.5 * q : 0;
    const gy = q > 0 ? gurultu.simplex3(0.7, f, q * 2.2) * 0.3 * q : 0;
    const gz = q > 0 ? gurultu.simplex3(q * 2.2, 0.1, f) * 0.5 * q : 0;
    konum[i * 3] = tablo.ev[i * 3] + (d[0] * a.mesafe + a.ruzgar[0] * 2) * e + gx;
    konum[i * 3 + 1] = tablo.ev[i * 3 + 1] + (d[1] * a.mesafe + a.ruzgar[1] * 2) * e + gy;
    konum[i * 3 + 2] = tablo.ev[i * 3 + 2] + (d[2] * a.mesafe + a.ruzgar[2] * 2) * e + gz;
    ilerleme[i] = q;
  }
  return { p: aralik(t, a.baslangic_s, a.bitis_s), konum, ilerleme };
}

/** Saf durum: genel ilerleme ve erime cephesi (sira uzayinda). */
export function durum(ayar, t) {
  const a = ayarCoz(ayar, VARSAYILAN);
  const p = aralik(t, a.baslangic_s, a.bitis_s);
  return { p, cephe: aralik(t, a.baslangic_s, a.baslangic_s + gecikmePayi(a) * (a.bitis_s - a.baslangic_s) + 1e-6) };
}

function eritme(ctx, hedef, kutu, a, cepheU) {
  const { TSL } = ctx;
  const { positionWorld, vec3, step, mx_noise_float } = TSL;
  const d = YONLER[a.yon] ?? YONLER.yukari;
  const koseler = [];
  for (const x of [kutu.min[0], kutu.max[0]]) for (const y of [kutu.min[1], kutu.max[1]]) {
    for (const z of [kutu.min[2], kutu.max[2]]) koseler.push(d[0] * x + d[1] * y + d[2] * z);
  }
  // Sira ters: yon "yukari" ise once alttaki degil ustteki parcalar kopar (ruzgara acik uc).
  const enk = Math.min(...koseler), enb = Math.max(...koseler);
  const sira = positionWorld.dot(vec3(...d)).negate().add(enb).div(Math.max(1e-4, enb - enk));
  const v = sira.add(mx_noise_float(positionWorld.mul(4)).mul(0.08));
  for (const mesh of meshler(hedef)) {
    const m = mesh.material.clone();
    m.alphaTestNode = null;
    m.maskNode = step(cepheU, v);
    mesh.material = m;
  }
}

/**
 * Suzulme yonelimi (saf): tohum ucusta semsiye yukari doner, kendi ekseninde yavasca doner ve salinir.
 * @returns {{karisim:number, donus:number, egim:number}} karisim 0 (ev yonelimi) .. 1 (dik), donus ve egim radyan
 */
export function suzulme(q, faz) {
  const k = q <= 0 ? 0 : Math.min(1, q / 0.3);
  return { karisim: k * k * (3 - 2 * k), donus: faz + q * (1.5 + (faz % 2)), egim: Math.sin(q * 9 + faz) * 0.28 * k };
}

function eslereKopyala(ff) {
  for (const e of ff.esler ?? []) {
    e.instanceMatrix.array.set(ff.mesh.instanceMatrix.array);
    e.instanceMatrix.needsUpdate = true;
  }
}

function ozelParcalar(ctx, hedef, a) {
  const ff = hedef.userData.ffParcalar;
  const { THREE } = ctx;
  const mesh = ff.mesh;
  const n = mesh.count;
  const ev = new Float32Array(n * 3), sira = new Float32Array(n), faz = new Float32Array(n);
  const tabanlar = [], qEv = [], sEv = [];
  const mx = new THREE.Matrix4(), p = new THREE.Vector3();
  const r = ctx.prng('donusum:dagilma:ozel');
  mesh.updateMatrixWorld(true);
  for (let i = 0; i < n; i++) {
    mesh.getMatrixAt(i, mx);
    tabanlar.push(mx.clone());
    const qi = new THREE.Quaternion(), si = new THREE.Vector3();
    mx.decompose(p, qi, si);
    qEv.push(qi);
    sEv.push(si);
    p.setFromMatrixPosition(mx).applyMatrix4(mesh.matrixWorld);
    ev.set([p.x, p.y, p.z], i * 3);
    faz[i] = r() * 100;
  }
  // Sira yalniz parcalarin kendi kutusunda: tohumlar butun bitkinin (sap dahil) kutusunun tepesinde toplanip ayni anda
  // kopmasin, kademeli kopsun.
  const b = new THREE.Box3().setFromBufferAttribute(new THREE.BufferAttribute(ev, 3));
  const siraF = siraKur({ min: b.min.toArray(), max: b.max.toArray() }, a.yon === 'yukari' ? 'asagi' : a.yon);
  const rs = ctx.prng('donusum:dagilma:ozel:sira');
  for (let i = 0; i < n; i++) {
    sira[i] = Math.min(1, Math.max(0, siraF(ev[i * 3], ev[i * 3 + 1], ev[i * 3 + 2]) * 0.8 + rs() * 0.2));
  }
  const ters = new THREE.Matrix4().copy(mesh.matrixWorld).invert();
  const tablo = { ev, sira, faz };
  const tampon = new Float32Array(n * 3);
  const q = new THREE.Quaternion(), eksen = new THREE.Vector3(), yerel = new THREE.Vector3(), don = new THREE.Matrix4();
  const dik = new THREE.Quaternion(), egim = new THREE.Quaternion(), Y = new THREE.Vector3(0, 1, 0);
  const X = new THREE.Vector3(1, 0, 0);
  return {
    tablo,
    guncelle(t) {
      const y = yol(a, tablo, ctx.gurultu, t, tampon);
      for (let i = 0; i < n; i++) {
        yerel.set(y.konum[i * 3], y.konum[i * 3 + 1], y.konum[i * 3 + 2]).applyMatrix4(ters);
        if (ff.suzulme) {
          const s = suzulme(y.ilerleme[i], faz[i]);
          dik.setFromAxisAngle(Y, s.donus);
          egim.setFromAxisAngle(X, s.egim);
          dik.multiply(egim);
          q.copy(qEv[i]).slerp(dik, s.karisim);
          mx.compose(yerel, q, sEv[i]);
        } else {
          eksen.set(Math.sin(faz[i]), Math.cos(faz[i] * 1.3), Math.sin(faz[i] * 0.7)).normalize();
          q.setFromAxisAngle(eksen, y.ilerleme[i] * (2 + (faz[i] % 3)));
          don.makeRotationFromQuaternion(q);
          mx.copy(tabanlar[i]).premultiply(don);
          mx.setPosition(yerel);
        }
        mesh.setMatrixAt(i, mx);
      }
      mesh.instanceMatrix.needsUpdate = true;
      eslereKopyala(ff);
    },
  };
}

/**
 * @param {object} ctx @param {object} hedef @param {object} [hamAyar] (renk: parcacik rengi, isik olarak)
 */
export function kur(ctx, hedef, hamAyar) {
  const a = ayarCoz(hamAyar, VARSAYILAN);
  if (hedef.userData?.ffParcalar) {
    const ozel = ozelParcalar(ctx, hedef, a);
    return { nesne: null, durum: (t) => durum(a, t), guncelle: ozel.guncelle, tablo: ozel.tablo };
  }
  const { THREE } = ctx;
  const kutu = sinirKutusu(ctx, hedef);
  const ornek = yuzeyOrnekle(ctx, hedef, a.parca_sayisi, 'parcaciga_dagilma');
  const siraF = siraKur(kutu, a.yon === 'yukari' ? 'asagi' : a.yon);
  const r = ctx.prng('donusum:dagilma:faz');
  const n = ornek.sayi;
  const sira = new Float32Array(n), faz = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const x = ornek.konum[i * 3], y = ornek.konum[i * 3 + 1], z = ornek.konum[i * 3 + 2];
    sira[i] = Math.min(1, siraF(x, y, z) * 0.92 + r() * 0.08);
    faz[i] = r() * 100;
  }
  const tablo = { ev: ornek.konum, sira, faz };
  const cepheU = ctx.TSL.uniform(0);
  eritme(ctx, hedef, kutu, a, cepheU);
  const olcek = Math.max(...kutu.boyut);
  const bulut = diskBulutu(ctx, n, {
    boyut: 0.012 * olcek, boyutSapma: 0.5, renk: new THREE.Color(...(a.renk ?? [1.2, 1.15, 1.05])), opaklik: 0.95,
    rand: ctx.prng('donusum:dagilma:boyut'),
  });
  const tampon = new Float32Array(n * 3);
  const boyut = new Float32Array(n);
  return {
    nesne: bulut.mesh,
    tablo,
    durum: (t) => durum(a, t),
    guncelle(t) {
      const y = yol(a, tablo, ctx.gurultu, t, tampon);
      bulut.merkezYaz(y.konum);
      for (let i = 0; i < n; i++) {
        const q = y.ilerleme[i];
        boyut[i] = q <= 0 ? 0 : bulut.taban[i] * (1 - egri.giris(q) * 0.7);
      }
      bulut.boyutYaz(boyut);
      cepheU.value = durum(a, t).cephe;
    },
  };
}
