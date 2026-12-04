// Analitik parcacik alani: konum = (baslangic + ruzgar*t + dusus*t + gurultu(t)) mod kutu. Onceki kareye bagli
// durum yok; ayni t ayni konumlar. Cizim: kameraya donuk yumusak diskler (InstancedBufferGeometry + TSL).

const mod = (a, n) => ((a % n) + n) % n;

/**
 * Saf konum alani (three gerektirmez).
 * @param {{sayi:number, kutu:[number,number,number], merkez?:[number,number,number], ruzgar?:[number,number,number],
 *   dusus?:number, hizSapma?:number, gurultuGenlik?:number, gurultuFrekans?:number}} ayar
 * @param {() => number} rand tohumlu akis
 * @param {{simplex3:Function}} gurultu
 */
export function alanKur(ayar, rand, gurultu) {
  const n = Math.max(1, Math.floor(ayar.sayi));
  const [kx, ky, kz] = ayar.kutu;
  const merkez = ayar.merkez ?? [0, 0, 0];
  const ruzgar = ayar.ruzgar ?? [0, 0, 0];
  const dusus = ayar.dusus ?? 0;
  const sapma = ayar.hizSapma ?? 0.4;
  const genlik = ayar.gurultuGenlik ?? 0;
  const frekans = ayar.gurultuFrekans ?? 0.5;
  const taban = new Float32Array(n * 3);
  const hiz = new Float32Array(n);
  const faz = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    taban[i * 3] = rand() * kx;
    taban[i * 3 + 1] = rand() * ky;
    taban[i * 3 + 2] = rand() * kz;
    hiz[i] = 1 - sapma + rand() * 2 * sapma;
    faz[i] = rand() * 100;
  }
  /** @param {number} t @param {Float32Array} [cikti] */
  function konumlar(t, cikti = new Float32Array(n * 3)) {
    for (let i = 0; i < n; i++) {
      const h = hiz[i], f = faz[i];
      let ox = 0, oz = 0;
      if (genlik > 0) {
        ox = genlik * gurultu.simplex3(f, t * frekans, 0.5);
        oz = genlik * gurultu.simplex3(0.5, f, t * frekans);
      }
      cikti[i * 3] = merkez[0] - kx / 2 + mod(taban[i * 3] + ruzgar[0] * h * t + ox, kx);
      cikti[i * 3 + 1] = merkez[1] - ky / 2 + mod(taban[i * 3 + 1] + (ruzgar[1] - dusus) * h * t, ky);
      cikti[i * 3 + 2] = merkez[2] - kz / 2 + mod(taban[i * 3 + 2] + ruzgar[2] * h * t + oz, kz);
    }
    return cikti;
  }
  return { sayi: n, konumlar };
}

/**
 * Kameraya donuk disk bulutu. `merkezYaz(Float32Array)` ile konumlar her karede yazilir.
 * @param {object} ctx
 * @param {number} sayi
 * @param {{renk?:object, boyut?:number, boyutSapma?:number, opaklik?:number, toplamali?:boolean, yumusaklik?:number,
 *   sis?:boolean, golge?:number, rand?:()=>number}} s
 */
export function diskBulutu(ctx, sayi, s = {}) {
  const { THREE, TSL } = ctx;
  const quad = new THREE.PlaneGeometry(1, 1);
  const geo = new THREE.InstancedBufferGeometry();
  geo.index = quad.index;
  geo.setAttribute('position', quad.attributes.position);
  geo.setAttribute('uv', quad.attributes.uv);
  const merkez = new THREE.InstancedBufferAttribute(new Float32Array(sayi * 3), 3);
  merkez.setUsage(THREE.DynamicDrawUsage);
  const boyutlar = new Float32Array(sayi);
  const r = s.rand ?? (() => 0.5);
  const b = s.boyut ?? 0.03, bs = s.boyutSapma ?? 0.5;
  for (let i = 0; i < sayi; i++) boyutlar[i] = b * (1 - bs + 2 * bs * r());
  geo.setAttribute('merkez', merkez);
  const boyutAttr = new THREE.InstancedBufferAttribute(boyutlar, 1);
  boyutAttr.setUsage(THREE.DynamicDrawUsage);
  geo.setAttribute('boyut', boyutAttr);
  geo.instanceCount = sayi;
  geo.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e5);

  const { attribute, positionGeometry, cameraWorldMatrix, uv, length, smoothstep, float, color } = TSL;
  const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
  const m = attribute('merkez', 'vec3');
  const boy = attribute('boyut', 'float');
  const sag = cameraWorldMatrix[0].xyz, ust = cameraWorldMatrix[1].xyz;
  mat.positionNode = m.add(sag.mul(positionGeometry.x.mul(boy))).add(ust.mul(positionGeometry.y.mul(boy)));
  const yumusak = s.yumusaklik ?? 0.5;
  const disk = float(1).sub(smoothstep(float(0.5).sub(float(0.5).mul(yumusak)), 0.5, length(uv().sub(0.5))));
  const temel = color(s.renk ?? new THREE.Color(1, 1, 1));
  // golge: diskin alt yarisi koyu (bulut ve sis kumelerinde hacim hissi); isik yonu yukaridan varsayilir.
  mat.colorNode = s.golge ? temel.mul(uv().y.mul(s.golge).add(1 - s.golge)) : temel;
  mat.opacityNode = disk.mul(s.opaklik ?? 1);
  mat.fog = s.sis ?? true;
  if (s.toplamali) mat.blending = THREE.AdditiveBlending;
  const mesh = new THREE.Mesh(geo, mat);
  mesh.frustumCulled = false;
  return {
    mesh,
    taban: boyutlar.slice(),
    merkezYaz(dizi) {
      merkez.array.set(dizi);
      merkez.needsUpdate = true;
    },
    /** Ornek basina boyut (0 = gorunmez); gizlenip beliren noktalar icin. */
    boyutYaz(dizi) {
      boyutAttr.array.set(dizi);
      boyutAttr.needsUpdate = true;
    },
  };
}

/**
 * Hazir alan + bulut: {nesne, guncelle(t), konumlar(t)}.
 * @param {object} ctx
 * @param {string} ad akis adi
 * @param {object} alanAyar alanKur ayari
 * @param {object} cizim diskBulutu ayari
 */
export function kur(ctx, ad, alanAyar, cizim = {}) {
  const alan = alanKur(alanAyar, ctx.prng(`atmosfer:${ad}`), ctx.gurultu);
  const bulut = diskBulutu(ctx, alan.sayi, { ...cizim, rand: ctx.prng(`atmosfer:${ad}:boyut`) });
  const tampon = new Float32Array(alan.sayi * 3);
  bulut.mesh.name = `ff-${ad}`;
  return {
    nesne: bulut.mesh,
    konumlar: (t) => alan.konumlar(t),
    guncelle(t) { bulut.merkezYaz(alan.konumlar(t, tampon)); },
  };
}
