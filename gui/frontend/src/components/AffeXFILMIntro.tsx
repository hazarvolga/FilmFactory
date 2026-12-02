import { useCallback, useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

interface Props {
  onDone: () => void;
}

const TOTAL_MS = 2600;
const FADE_START_MS = 2050;

function easeOutCubic(t: number): number {
  const c = Math.max(0, Math.min(1, t));
  return 1 - Math.pow(1 - c, 3);
}

/** Yüksek çözünürlüklü fırçalanmış titanyum + kabartma `AffeXFILM` PBR doku seti (sıfır harici font/CDN). */
function createMonolithTextures(): {
  map: THREE.CanvasTexture;
  bumpMap: THREE.CanvasTexture;
  roughnessMap: THREE.CanvasTexture;
  flareMap: THREE.CanvasTexture;
} {
  const W = 2048;
  const H = 640;

  // 1. Albedo (koyu titanyum + ince yatay fırça dokusu + keskin tipografi)
  const albedoCanvas = document.createElement('canvas');
  albedoCanvas.width = W;
  albedoCanvas.height = H;
  const ag = albedoCanvas.getContext('2d');
  if (ag) {
    // Sadece saf koyu zemin (çerçeve yok, sahneyle bütünleşir)
    ag.fillStyle = '#050608';
    ag.fillRect(0, 0, W, H);

    // Ana tipografi: AffeXFILM (minimal, zarif aralık)
    ag.textAlign = 'center';
    ag.textBaseline = 'middle';
    ag.font = '600 176px "SF Pro Display", "Helvetica Neue", system-ui, sans-serif';
    ag.fillStyle = '#d6cfc2';
    ag.fillText('AffeXFILM', W / 2, H / 2 - 12);

    // İnce alt stüdyo satırı
    ag.font = '500 22px "SF Mono", Menlo, ui-monospace, monospace';
    ag.fillStyle = 'rgba(214, 207, 194, 0.48)';
    ag.fillText('S T U D I O', W / 2, H / 2 + 108);
  }

  // 2. Bump map (kabartma harf derinliği, dış çerçeve yok)
  const bumpCanvas = document.createElement('canvas');
  bumpCanvas.width = W;
  bumpCanvas.height = H;
  const bg = bumpCanvas.getContext('2d');
  if (bg) {
    bg.fillStyle = '#101010';
    bg.fillRect(0, 0, W, H);
    bg.textAlign = 'center';
    bg.textBaseline = 'middle';
    bg.font = '600 176px "SF Pro Display", "Helvetica Neue", system-ui, sans-serif';
    bg.fillStyle = '#f2f2f2';
    bg.fillText('AffeXFILM', W / 2, H / 2 - 12);
  }

  // 3. Roughness map (harfler cilalı titanyum, zemin mat siyah)
  const roughCanvas = document.createElement('canvas');
  roughCanvas.width = W;
  roughCanvas.height = H;
  const rg = roughCanvas.getContext('2d');
  if (rg) {
    rg.fillStyle = '#e5e5e5';
    rg.fillRect(0, 0, W, H);
    rg.textAlign = 'center';
    rg.textBaseline = 'middle';
    rg.font = '600 176px "SF Pro Display", "Helvetica Neue", system-ui, sans-serif';
    rg.fillStyle = '#222222';
    rg.fillText('AffeXFILM', W / 2, H / 2 - 12);
  }

  // 4. İnce anamorfik şampanya-gümüş ışık çizgisi (neon yok)
  const flareCanvas = document.createElement('canvas');
  flareCanvas.width = 1024;
  flareCanvas.height = 128;
  const fg = flareCanvas.getContext('2d');
  if (fg) {
    const gx = fg.createLinearGradient(0, 0, 1024, 0);
    gx.addColorStop(0, 'rgba(232, 220, 200, 0)');
    gx.addColorStop(0.32, 'rgba(232, 220, 200, 0.14)');
    gx.addColorStop(0.5, 'rgba(255, 248, 236, 0.78)');
    gx.addColorStop(0.68, 'rgba(232, 220, 200, 0.14)');
    gx.addColorStop(1, 'rgba(232, 220, 200, 0)');
    fg.fillStyle = gx;
    fg.fillRect(0, 58, 1024, 12);

    const gy = fg.createRadialGradient(512, 64, 2, 512, 64, 56);
    gy.addColorStop(0, 'rgba(255, 250, 240, 0.65)');
    gy.addColorStop(1, 'rgba(232, 220, 200, 0)');
    fg.fillStyle = gy;
    fg.fillRect(420, 0, 184, 128);
  }

  const map = new THREE.CanvasTexture(albedoCanvas);
  map.colorSpace = THREE.SRGBColorSpace;
  map.anisotropy = 8;

  const bumpMap = new THREE.CanvasTexture(bumpCanvas);
  const roughnessMap = new THREE.CanvasTexture(roughCanvas);
  const flareMap = new THREE.CanvasTexture(flareCanvas);
  flareMap.colorSpace = THREE.SRGBColorSpace;

  return { map, bumpMap, roughnessMap, flareMap };
}

/** A24 / IMAX Minimalist Monolit 3B Three.js açılış animasyonu (~3.2 sn, tek tık / Esc ile geçilebilir). */
export default function AffeXFILMIntro({ onDone }: Props) {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const doneRef = useRef(false);
  const [fadeOut, setFadeOut] = useState(false);

  const finish = useCallback(() => {
    if (doneRef.current) return;
    doneRef.current = true;
    onDone();
  }, [onDone]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' || e.key === ' ' || e.key === 'Enter') {
        e.preventDefault();
        finish();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [finish]);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    let renderer: THREE.WebGLRenderer | null = null;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    } catch {
      const t = window.setTimeout(finish, 900);
      return () => window.clearTimeout(t);
    }

    const w = Math.max(host.clientWidth || window.innerWidth, 320);
    const h = Math.max(host.clientHeight || window.innerHeight, 240);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.08;
    host.innerHTML = '';
    host.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#050608');
    scene.fog = new THREE.FogExp2(0x050608, 0.048);

    const camera = new THREE.PerspectiveCamera(32, w / h, 0.1, 60);
    camera.position.set(0, -0.14, 9.4);

    const pmrem = new THREE.PMREMGenerator(renderer);
    const roomEnv = new RoomEnvironment();
    const envRT = pmrem.fromScene(roomEnv, 0.04);
    roomEnv.dispose();
    scene.environment = envRT.texture;
    scene.environmentIntensity = 0.42;

    const { map, bumpMap, roughnessMap, flareMap } = createMonolithTextures();

    // İnce, zarif 3B tipografi plakası (dış çerçeve yok, karanlık boşlukta minimal yüzer)
    const sideMat = new THREE.MeshStandardMaterial({
      color: 0x050608,
      metalness: 0.4,
      roughness: 0.9,
    });
    const frontMat = new THREE.MeshStandardMaterial({
      map,
      bumpMap,
      bumpScale: 0.055,
      roughnessMap,
      metalness: 0.85,
      roughness: 0.36,
    });
    const slabGeo = new THREE.BoxGeometry(4.2, 1.32, 0.18);
    const monolith = new THREE.Mesh(slabGeo, [sideMat, sideMat, sideMat, sideMat, frontMat, sideMat]);
    scene.add(monolith);

    // İnce anamorfik ışık geçişi düzlemi
    const flareGeo = new THREE.PlaneGeometry(5.2, 0.32);
    const flareMat = new THREE.MeshBasicMaterial({
      map: flareMap,
      transparent: true,
      opacity: 0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const flareMesh = new THREE.Mesh(flareGeo, flareMat);
    flareMesh.position.set(0, 0.03, 0.12);
    scene.add(flareMesh);

    // İnce havada süzülen sinema tozu (90 parçacık)
    const dustCount = 90;
    const dustPos = new Float32Array(dustCount * 3);
    for (let i = 0; i < dustCount; i++) {
      const s = (i * 9301 + 49297) % 233280;
      const r1 = s / 233280;
      const r2 = ((s * 7 + 13) % 233280) / 233280;
      const r3 = ((s * 19 + 71) % 233280) / 233280;
      dustPos[i * 3] = (r1 - 0.5) * 11;
      dustPos[i * 3 + 1] = (r2 - 0.5) * 5.2;
      dustPos[i * 3 + 2] = (r3 - 0.5) * 3.8 + 0.6;
    }
    const dustGeo = new THREE.BufferGeometry();
    dustGeo.setAttribute('position', new THREE.BufferAttribute(dustPos, 3));
    const dustMat = new THREE.PointsMaterial({
      color: 0xe6dcc8,
      size: 0.022,
      transparent: true,
      opacity: 0.28,
      depthWrite: false,
    });
    const dust = new THREE.Points(dustGeo, dustMat);
    scene.add(dust);

    // Tek keskin yan rim ışığı + kayan tungsten tarama ışığı
    const rimDir = new THREE.DirectionalLight(0xfff1dc, 1.4);
    rimDir.position.set(-5.5, 2.2, 3.2);
    scene.add(rimDir);

    const sweepLight = new THREE.PointLight(0xffebd2, 26, 14, 1.6);
    sweepLight.position.set(-6.5, 0.4, 2.1);
    scene.add(sweepLight);

    const backRim = new THREE.DirectionalLight(0x8ea8cc, 0.75);
    backRim.position.set(4.0, -1.8, -3.5);
    scene.add(backRim);

    const onResize = () => {
      if (!renderer || !host) return;
      const nw = Math.max(host.clientWidth || window.innerWidth, 320);
      const nh = Math.max(host.clientHeight || window.innerHeight, 240);
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    const ro = new ResizeObserver(onResize);
    ro.observe(host);

    const startTime = performance.now();
    let raf = 0;

    const tick = (now: number) => {
      const elapsed = now - startTime;
      const p = Math.min(1, elapsed / TOTAL_MS);
      const e = easeOutCubic(Math.min(1, elapsed / 2600));

      // Yavaş minimal dolly-out (yazı ekranda küçük ve ferah kalır)
      camera.position.z = 9.4 + e * 1.4;
      camera.position.y = -0.14 + e * 0.16;
      camera.lookAt(0, 0, 0);

      // Monolit hafif sinematik açılış dönüşü
      monolith.rotation.y = (1 - e) * -0.14;
      monolith.rotation.x = (1 - e) * 0.05;

      // Keskin yan ışığın monolit boyunca süzülmesi
      const sweepP = easeOutCubic(Math.min(1, elapsed / 2400));
      const sx = -6.8 + sweepP * 13.4;
      sweepLight.position.x = sx;
      sweepLight.intensity = 22 + Math.sin(sweepP * Math.PI) * 18;
      rimDir.position.x = -5.5 + sweepP * 9.5;

      // Anamorfik ince parıltı tam ortadaki 'X' üzerinden geçerken belirir
      const centerGlow = Math.exp(-Math.pow((sweepP - 0.52) / 0.16, 2));
      flareMat.opacity = centerGlow * 0.42;
      flareMesh.position.x = sx * 0.18;

      dust.rotation.y = p * 0.06;
      dust.position.y = p * 0.12;

      renderer?.render(scene, camera);

      if (elapsed >= FADE_START_MS) setFadeOut(true);
      if (elapsed >= TOTAL_MS) {
        finish();
        return;
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      slabGeo.dispose();
      flareGeo.dispose();
      dustGeo.dispose();
      sideMat.dispose();
      frontMat.dispose();
      flareMat.dispose();
      dustMat.dispose();
      map.dispose();
      bumpMap.dispose();
      roughnessMap.dispose();
      flareMap.dispose();
      envRT.dispose();
      pmrem.dispose();
      renderer?.dispose();
    };
  }, [finish]);

  return (
    <div
      role="dialog"
      aria-label="AffeXFILM 3B açılış animasyonu"
      onClick={finish}
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 9999,
        background: '#050608',
        opacity: fadeOut ? 0 : 1,
        transition: 'opacity 550ms cubic-bezier(0.22, 1, 0.36, 1)',
        cursor: 'pointer',
      }}
    >
      <div ref={hostRef} style={{ width: '100%', height: '100%' }} />
      <button
        type="button"
        onClick={(e) => { e.stopPropagation(); finish(); }}
        data-yuvarlak-yok
        style={{
          position: 'fixed',
          right: 24,
          bottom: 20,
          background: 'rgba(14, 16, 20, 0.72)',
          color: '#d6cfc2',
          border: '1px solid rgba(214, 207, 194, 0.22)',
          borderRadius: 6,
          padding: '6px 14px',
          fontSize: 12,
          letterSpacing: '0.06em',
          cursor: 'pointer',
        }}
      >
        Geç (Esc)
      </button>
    </div>
  );
}
