// Yerel varlik okuma: capture'da file://, onizlemede token'li asset yolu. fetch file:// desteklemedigi icin XHR.

/**
 * @param {string} url
 * @returns {Promise<ArrayBuffer>}
 */
export function yerelOku(url) {
  return new Promise((coz, reddet) => {
    const xhr = new XMLHttpRequest();
    xhr.open('GET', url, true);
    xhr.responseType = 'arraybuffer';
    xhr.onload = () => {
      const tamam = xhr.status === 200 || (xhr.status === 0 && xhr.response);
      if (tamam) coz(xhr.response); else reddet(new Error(`varlik okunamadi (${xhr.status}): ${url}`));
    };
    xhr.onerror = () => reddet(new Error(`varlik okunamadi: ${url}`));
    xhr.send();
  });
}

/**
 * ctx.varlik: yalniz cfg.varliklar'da kayitli (continuity) GLB'ler yuklenir.
 * @param {object} THREE
 * @param {{id:string,url:string}[]} varliklar
 */
export function varlikKur(THREE, varliklar) {
  const kayit = new Map(varliklar.map((v) => [v.id, v.url]));
  return Object.freeze({
    async glb(id) {
      const url = kayit.get(id);
      if (!url) throw new Error(`kayitli GLB yok: ${id}`);
      const [{ GLTFLoader }, veri] = await Promise.all([
        import('three/addons/loaders/GLTFLoader.js'), yerelOku(url),
      ]);
      const gltf = await new GLTFLoader().parseAsync(veri, '');
      const grup = new THREE.Group();
      grup.name = `glb:${id}`;
      grup.add(gltf.scene);
      grup.userData.animasyonlar = gltf.animations;
      return grup;
    },
  });
}
