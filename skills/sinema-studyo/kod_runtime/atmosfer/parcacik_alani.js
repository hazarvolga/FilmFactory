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
  /** Analitik hiz (m/s): ruzgar*hiz ve dusus; gurultu salinimi dahil degil. Iz (hareket izlenimi) icin. */
  function hizlar() {
    const v = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) {
      v[i * 3] = ruzgar[0] * hiz[i];
      v[i * 3 + 1] = (ruzgar[1] - dusus) * hiz[i];
      v[i * 3 + 2] = ruzgar[2] * hiz[i];
    }
    return v;
  }
  return { sayi: n, konumlar, hizlar };
}

/**
 * Hareket izi uzunlugu (m): hiz * pozlama. Pozlama 180 derece obtruratorle 1/(2 fps) sn.
 * @param {number[]} hiz [x,y,z] m/s @param {number} fps
 */
export function izUzunlugu(hiz, fps) {
  return Math.hypot(hiz[0], hiz[1], hiz[2]) / (2 * fps);
}

// Yakin sinir: kameraya cok yakin gecen tane (ucus kamerasi kutunun icinden gecer) karenin ortasinda dev, bulanik bir
// leke olmasin. soluk: [tam gorunmez, tam gorunur] kamera uzakligi (m); maks_aci: gorunen genislik / uzaklik (radyan).
export const YAKIN_SINIR = Object.freeze({ soluk: [0.35, 1.4], maks_aci: 0.035 });

const yumusakEsik = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

/** Kamera uzakligina gore opaklik carpani (saf; TSL esi diskBulutu'nda). @param {number} d m */
export function yakinSoluklugu(d) {
  return yumusakEsik(YAKIN_SINIR.soluk[0], YAKIN_SINIR.soluk[1], d);
}

/** Gorunen boyut acisal sinirla kirpilir (saf; TSL esi diskBulutu'nda). @param {number} boy m @param {number} d m */
export function aciSinirliBoyut(boy, d) {
  return Math.min(boy, d * YAKIN_SINIR.maks_aci);
}

// On (kameraya yakin, iri, odak disi yumusak, hizli), orta (verilen), arka (uzak, ince, yavas, kalabalik).
const KATMANLAR = Object.freeze([
  { ad: 'on', z: 1, kutu: 0.6, sayi: 0.15, boyut: 2.6, hiz: 1.35, yumusak: 1, opak: 0.55 },
  { ad: 'orta', z: 0, kutu: 1, sayi: 0.45, boyut: 1, hiz: 1, yumusak: null, opak: 1 },
  { ad: 'arka', z: -1, kutu: 2.2, sayi: 0.9, boyut: 0.7, hiz: 0.7, yumusak: null, opak: 0.8 },
]);

/**
 * Tek alan tarifinden uc derinlik katmani (saf). On katman orta kutunun kameraya bakan (+z) yuzunun onundedir.
 * @param {object} alan alanKur ayari (sayi, kutu, merkez, ruzgar, dusus...)
 * @param {object} cizim diskBulutu ayari
 * @returns {{ad:string, alan:object, cizim:object}[]}
 */
export function katmanAyarlari(alan, cizim) {
  const [kx, ky, kz] = alan.kutu;
  const m = alan.merkez ?? [0, 0, 0];
  return KATMANLAR.map((k) => {
    const kutu = [kx * k.kutu, ky * Math.max(1, k.kutu * 0.8), kz * k.kutu];
    const dz = k.z > 0 ? kz / 2 + kutu[2] / 2 : k.z < 0 ? -(kz / 2 + kutu[2] / 2) : 0;
    return {
      ad: k.ad,
      alan: { ...alan, sayi: Math.max(1, Math.round(alan.sayi * k.sayi)), kutu, merkez: [m[0], m[1], m[2] + dz],
        ruzgar: (alan.ruzgar ?? [0, 0, 0]).map((v) => v * k.hiz), dusus: (alan.dusus ?? 0) * k.hiz },
      cizim: { ...cizim, boyut: (cizim.boyut ?? 0.03) * k.boyut, opaklik: (cizim.opaklik ?? 1) * k.opak,
        yumusaklik: k.yumusak ?? cizim.yumusaklik ?? 0.5, yakin: cizim.yakin ?? true },
    };
  });
}

/**
 * Kameraya donuk disk bulutu. `merkezYaz(Float32Array)` ile konumlar her karede yazilir.
 * @param {object} ctx
 * @param {number} sayi
 * @param {{renk?:object, boyut?:number, boyutSapma?:number, opaklik?:number, toplamali?:boolean, yumusaklik?:number,
 *   sis?:boolean, golge?:number, rand?:()=>number, iz?:{hizlar:Float32Array, pozlama_s:number}|null,
 *   yakin?:boolean}} s yakin: kameraya cok yakin tane solar ve acisal boyut siniri (YAKIN_SINIR) uygulanir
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

  const { attribute, positionGeometry, cameraWorldMatrix, cameraPosition, uv, length, smoothstep, float, color, dot, cross,
    normalize, max, min, select } = TSL;
  const mat = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false });
  const m = attribute('merkez', 'vec3');
  const hamBoy = attribute('boyut', 'float');
  let boy = hamBoy;
  let yakinCarpan = null;
  if (s.yakin) {
    const d = length(m.sub(cameraPosition));
    boy = min(hamBoy, d.mul(YAKIN_SINIR.maks_aci));
    yakinCarpan = smoothstep(YAKIN_SINIR.soluk[0], YAKIN_SINIR.soluk[1], d);
  }
  const sag = cameraWorldMatrix[0].xyz, ust = cameraWorldMatrix[1].xyz;
  let izOran = null;
  if (s.iz) {
    // Hareket izi (analitik): ekran duzlemine izdusen hiz yonunde, hiz * pozlama kadar uzayan disk. Isik enerjisi
    // korunur: opaklik boy / (boy + iz).
    geo.setAttribute('hiz', new THREE.InstancedBufferAttribute(s.iz.hizlar, 3));
    const v = attribute('hiz', 'vec3');
    const ileri = cameraWorldMatrix[2].xyz;
    const vs = v.sub(ileri.mul(dot(v, ileri)));
    const vl = length(vs);
    const iz = vl.mul(s.iz.pozlama_s);
    const eksen = select(vl.greaterThan(1e-4), vs.div(max(vl, 1e-4)), ust);
    const yan = normalize(cross(eksen, ileri));
    mat.positionNode = m.add(yan.mul(positionGeometry.x.mul(boy))).add(eksen.mul(positionGeometry.y.mul(boy.add(iz))));
    izOran = boy.div(boy.add(iz));
  } else {
    mat.positionNode = m.add(sag.mul(positionGeometry.x.mul(boy))).add(ust.mul(positionGeometry.y.mul(boy)));
  }
  const yumusak = s.yumusaklik ?? 0.5;
  const disk = float(1).sub(smoothstep(float(0.5).sub(float(0.5).mul(yumusak)), 0.5, length(uv().sub(0.5))));
  const temel = color(s.renk ?? new THREE.Color(1, 1, 1));
  // golge: diskin alt yarisi koyu (bulut ve sis kumelerinde hacim hissi); isik yonu yukaridan varsayilir.
  mat.colorNode = s.golge ? temel.mul(uv().y.mul(s.golge).add(1 - s.golge)) : temel;
  const opak = izOran ? disk.mul(s.opaklik ?? 1).mul(izOran) : disk.mul(s.opaklik ?? 1);
  mat.opacityNode = yakinCarpan ? opak.mul(yakinCarpan) : opak;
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
  const iz = cizim.iz ? { hizlar: alan.hizlar(), pozlama_s: 1 / (2 * (ctx.fps || 24)) } : null;
  const bulut = diskBulutu(ctx, alan.sayi, { ...cizim, iz, rand: ctx.prng(`atmosfer:${ad}:boyut`) });
  const tampon = new Float32Array(alan.sayi * 3);
  bulut.mesh.name = `ff-${ad}`;
  return {
    nesne: bulut.mesh,
    konumlar: (t) => alan.konumlar(t),
    guncelle(t) { bulut.merkezYaz(alan.konumlar(t, tampon)); },
  };
}

/**
 * Uc derinlik katmanli alan: {nesne (grup), guncelle(t), konumlar(t) (orta katman), katmanlar}.
 * Katman adlari `${ad}_on`, `${ad}_orta`, `${ad}_arka` (ayri tohumlu akislar).
 */
export function katmanliKur(ctx, ad, alanAyar, cizim = {}) {
  const grup = new ctx.THREE.Group();
  grup.name = `ff-${ad}`;
  const katmanlar = katmanAyarlari(alanAyar, cizim).map((k) => kur(ctx, `${ad}_${k.ad}`, k.alan, k.cizim));
  for (const k of katmanlar) grup.add(k.nesne);
  return {
    nesne: grup,
    katmanlar,
    konumlar: (t) => katmanlar[1].konumlar(t),
    guncelle(t) { for (const k of katmanlar) k.guncelle(t); },
  };
}
