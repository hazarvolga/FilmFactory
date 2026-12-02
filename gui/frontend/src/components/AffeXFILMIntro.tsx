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
    ag.fillStyle = '#0e1014';
    ag.fillRect(0, 0, W, H);
    // İnce fırçalanmış metal yatay çizgileri
    for (let y = 0; y < H; y += 2) {
      const v = 14 + ((y * 17) % 7);
      ag.fillStyle = `rgba(${v + 12}, ${v + 15}, ${v + 20}, 0.22)`;
      ag.fillRect(0, y, W, 1);
    }
    // İnce antrasit çerçeve
    ag.strokeStyle = 'rgba(220, 212, 198, 0.22)';
    ag.lineWidth = 4;
    ag.strokeRect(36, 36, W - 72, H - 72);

    // Ana tipografi: AffeXFILM
    ag.textAlign = 'center';
    ag.textBaseline = 'middle';
    ag.font = '700 218px "SF Pro Display", "Helvetica Neue", system-ui, sans-serif';
    ag.fillStyle = '#d6cfc2';
    ag.fillText('AffeXFILM', W / 2, H / 2 - 14);

    // Alt mimari şerit
    ag.font = '500 28px "SF Mono", Menlo, ui-monospace, monospace';
    ag.fillStyle = 'rgba(214, 207, 194, 0.55)';
    ag.fillText('S T U D I O', W / 2, H / 2 + 136);
  }

  // 2. Bump map (kabartma harf derinliği)
  const bumpCanvas = document.createElement('canvas');
  bumpCanvas.width = W;
  bumpCanvas.height = H;
  const bg = bumpCanvas.getContext('2d');
  if (bg) {
    bg.fillStyle = '#181818';
    bg.fillRect(0, 0, W, H);
    bg.strokeStyle = '#606060';
    bg.lineWidth = 5;
    bg.strokeRect(36, 36, W - 72, H - 72);
    bg.textAlign = 'center';
    bg.textBaseline = 'middle';
    bg.font = '700 218px "SF Pro Display", "Helvetica Neue", system-ui, sans-serif';
    bg.fillStyle = '#f2f2f2';
    bg.fillText('AffeXFILM', W / 2, H / 2 - 14);
  }

  // 3. Roughness map (harfler daha parlak cilalı titanyum, zemin daha mat)
  const roughCanvas = document.createElement('canvas');
  roughCanvas.width = W;
  roughCanvas.height = H;
  const rg = roughCanvas.getContext('2d');
  if (rg) {
    rg.fillStyle = '#8e8e8e';
    rg.fillRect(0, 0, W, H);
    rg.textAlign = 'center';
    rg.textBaseline = 'middle';
    rg.font = '700 218px "SF Pro Display", "Helvetica Neue", system-ui, sans-serif';
    rg.fillStyle = '#262626';
    rg.fillText('AffeXFILM', W / 2, H / 2 - 14);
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

    const w = Math.max(host.clientWidth || 640, 280);
    const h = Math.max(host.clientHeight || 268, 140);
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

    const camera = new THREE.PerspectiveCamera(34, w / h, 0.1, 60);
    camera.position.set(0, -0.22, 5.1);

    const pmrem = new THREE.PMREMGenerator(renderer);
    const roomEnv = new RoomEnvironment();
    const envRT = pmrem.fromScene(roomEnv, 0.04);
    roomEnv.dispose();
    scene.environment = envRT.texture;
    scene.environmentIntensity = 0.42;

    const { map, bumpMap, roughnessMap, flareMap } = createMonolithTextures();

    // Ağır koyu titanyum monolit gövde
    const sideMat = new THREE.MeshStandardMaterial({
      color: 0x0d0f13,
      metalness: 0.9,
      roughness: 0.28,
    });
    const frontMat = new THREE.MeshStandardMaterial({
      map,
      bumpMap,
      bumpScale: 0.06,
      roughnessMap,
      metalness: 0.86,
      roughness: 0.34,
    });
    const slabGeo = new THREE.BoxGeometry(6.6, 2.06, 0.44);
    const monolith = new THREE.Mesh(slabGeo, [sideMat, sideMat, sideMat, sideMat, frontMat, sideMat]);
    scene.add(monolith);

    // İnce anamorfik ışık geçişi düzlemi
    const flareGeo = new THREE.PlaneGeometry(7.8, 0.52);
    const flareMat = new THREE.MeshBasicMaterial({
      map: flareMap,
      transparent: true,
      opacity: 0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const flareMesh = new THREE.Mesh(flareGeo, flareMat);
    flareMesh.position.set(0, 0.04, 0.26);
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
      const nw = Math.max(host.clientWidth || 640, 280);
      const nh = Math.max(host.clientHeight || 268, 140);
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

      // Yavaş IMAX dolly-out ve hafif açı düzelmesi
      camera.position.z = 5.05 + e * 1.45;
      camera.position.y = -0.22 + e * 0.28;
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
        display: 'grid',
        placeItems: 'center',
        padding: 20,
        background: 'rgba(5, 6, 8, 0.56)',
        backdropFilter: 'blur(8px)',
        opacity: fadeOut ? 0 : 1,
        transition: 'opacity 500ms cubic-bezier(0.22, 1, 0.36, 1)',
        cursor: 'pointer',
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          position: 'relative',
          width: 'min(640px, 90vw)',
          aspectRatio: '2.39 / 1',
          borderRadius: 12,
          overflow: 'hidden',
          background: '#050608',
          border: '1px solid rgba(214, 207, 194, 0.18)',
          boxShadow: '0 24px 64px rgba(0, 0, 0, 0.65)',
          transform: fadeOut ? 'scale(0.98)' : 'scale(1)',
          transition: 'transform 500ms cubic-bezier(0.22, 1, 0.36, 1)',
        }}
      >
        <div ref={hostRef} onClick={finish} style={{ width: '100%', height: '100%' }} />
        <button
          type="button"
          onClick={(e) => { e.stopPropagation(); finish(); }}
          style={{
            position: 'absolute',
            right: 12,
            bottom: 10,
            background: 'rgba(14, 16, 20, 0.76)',
            color: '#d6cfc2',
            border: '1px solid rgba(214, 207, 194, 0.22)',
            borderRadius: 5,
            padding: '4px 10px',
            fontSize: 11,
            letterSpacing: '0.05em',
            cursor: 'pointer',
          }}
        >
          Geç (Esc)
        </button>
      </div>
    </div>
  );
}
