import { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { mediaUrl } from '../../api';

interface Props {
  slug: string;
  title: string;
  glbRelPath: string;
  onClose: () => void;
}

interface ModelStats {
  meshes: number;
  triangles: number;
  animations: string[];
}

export default function GlbViewerModal({ slug, title, glbRelPath, onClose }: Props) {
  const hostRef = useRef<HTMLDivElement | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadPct, setLoadPct] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [stats, setStats] = useState<ModelStats | null>(null);
  const [autoRotate, setAutoRotate] = useState(true);
  const [wireframe, setWireframe] = useState(false);
  const [lightMode, setLightMode] = useState<'studio' | 'night'>('studio');
  const [animPlaying, setAnimPlaying] = useState(true);

  const controlsRef = useRef<OrbitControls | null>(null);
  const rootRef = useRef<THREE.Object3D | null>(null);
  const lightsRef = useRef<{
    scene: THREE.Scene;
    hemi: THREE.HemisphereLight;
    key: THREE.DirectionalLight;
    fill: THREE.DirectionalLight;
    rim: THREE.DirectionalLight;
  } | null>(null);
  const animPlayingRef = useRef(animPlaying);
  animPlayingRef.current = animPlaying;
  const resetCamRef = useRef<(() => void) | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return;

    let disposed = false;
    setLoading(true);
    setLoadPct(null);
    setError(null);
    setStats(null);

    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#11151d');

    const w = Math.max(host.clientWidth, 320);
    const h = Math.max(host.clientHeight, 320);
    const camera = new THREE.PerspectiveCamera(42, w / h, 0.05, 100);
    camera.position.set(2.4, 1.7, 3.2);

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(w, h);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.1;
    host.innerHTML = '';
    host.appendChild(renderer.domElement);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.07;
    controls.autoRotate = autoRotate;
    controls.autoRotateSpeed = 1.6;
    controls.minDistance = 0.6;
    controls.maxDistance = 16;
    controls.target.set(0, 0.85, 0);
    controls.update();
    controlsRef.current = controls;

    const grid = new THREE.GridHelper(8, 16, 0x3b4458, 0x202634);
    scene.add(grid);

    const hemi = new THREE.HemisphereLight(0xeef4ff, 0x262c3a, 1.25);
    const key = new THREE.DirectionalLight(0xfff4e2, 2.2);
    key.position.set(3.5, 5.5, 4.0);
    const fill = new THREE.DirectionalLight(0x9ec5ff, 0.9);
    fill.position.set(-4.0, 2.5, 2.5);
    const rim = new THREE.DirectionalLight(0xf59e0b, 1.1);
    rim.position.set(-1.5, 3.2, -4.5);
    scene.add(hemi, key, fill, rim);
    lightsRef.current = { scene, hemi, key, fill, rim };

    const pmrem = new THREE.PMREMGenerator(renderer);
    const roomEnv = new RoomEnvironment();
    const envRT = pmrem.fromScene(roomEnv, 0.04);
    roomEnv.dispose();
    scene.environment = envRT.texture;
    scene.environmentIntensity = lightMode === 'studio' ? 0.85 : 0.35;

    let mixer: THREE.AnimationMixer | null = null;
    const dracoLoader = new DRACOLoader();
    dracoLoader.setDecoderPath('/draco/');
    const loader = new GLTFLoader();
    loader.setDRACOLoader(dracoLoader);
    loader.setMeshoptDecoder(MeshoptDecoder);
    const url = mediaUrl(slug, glbRelPath);

    loader.load(
      url,
      (gltf) => {
        if (disposed) return;
        const root = gltf.scene;
        const box = new THREE.Box3().setFromObject(root);
        const size = new THREE.Vector3();
        const center = new THREE.Vector3();
        box.getSize(size);
        box.getCenter(center);

        const maxDim = Math.max(size.x, size.y, size.z, 0.001);
        const scale = 2.1 / maxDim;
        root.scale.setScalar(scale);
        root.position.set(
          -center.x * scale,
          -box.min.y * scale,
          -center.z * scale,
        );
        scene.add(root);
        rootRef.current = root;

        const normH = size.y * scale;
        const fitCam = () => {
          controls.target.set(0, Math.max(0.35, normH * 0.48), 0);
          camera.position.set(2.35, Math.max(1.2, normH * 0.72), 2.95);
          controls.update();
        };
        resetCamRef.current = fitCam;
        fitCam();

        let meshes = 0;
        let triangles = 0;
        root.traverse((obj) => {
          if (obj instanceof THREE.Mesh) {
            meshes += 1;
            const geom = obj.geometry;
            if (geom.index) triangles += Math.round(geom.index.count / 3);
            else if (geom.attributes.position) triangles += Math.round(geom.attributes.position.count / 3);
          }
        });

        const animations = (gltf.animations || []).map((a, idx) => a.name || `Klip ${idx + 1}`);
        if (gltf.animations && gltf.animations.length > 0) {
          mixer = new THREE.AnimationMixer(root);
          mixer.clipAction(gltf.animations[0]).play();
        }
        setStats({ meshes, triangles, animations });
        setLoading(false);
      },
      (xhr) => {
        if (!disposed && xhr.lengthComputable && xhr.total > 0) {
          setLoadPct(Math.min(100, Math.round((xhr.loaded / xhr.total) * 100)));
        }
      },
      (err) => {
        if (disposed) return;
        setLoading(false);
        setError(err instanceof Error ? err.message : '3D model (.glb) yüklenemedi.');
      },
    );

    const onResize = () => {
      if (!host) return;
      const nw = Math.max(host.clientWidth, 320);
      const nh = Math.max(host.clientHeight, 320);
      camera.aspect = nw / nh;
      camera.updateProjectionMatrix();
      renderer.setSize(nw, nh);
    };
    const ro = new ResizeObserver(onResize);
    ro.observe(host);

    const clock = new THREE.Clock();
    let raf = 0;
    const tick = () => {
      raf = requestAnimationFrame(tick);
      const dt = clock.getDelta();
      if (mixer && animPlayingRef.current) mixer.update(dt);
      controls.update();
      renderer.render(scene, camera);
    };
    tick();

    return () => {
      disposed = true;
      cancelAnimationFrame(raf);
      ro.disconnect();
      controls.dispose();
      controlsRef.current = null;
      rootRef.current = null;
      lightsRef.current = null;
      resetCamRef.current = null;
      scene.traverse((obj) => {
        if (obj instanceof THREE.Mesh) {
          obj.geometry?.dispose();
          const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
          for (const m of mats) {
            if (!m) continue;
            const mat = m as Record<string, unknown>;
            for (const tk of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap', 'aoMap']) {
              const tex = mat[tk];
              if (tex && typeof (tex as THREE.Texture).dispose === 'function') {
                (tex as THREE.Texture).dispose();
              }
            }
            m.dispose?.();
          }
        }
      });
      dracoLoader.dispose();
      envRT.dispose();
      pmrem.dispose();
      renderer.dispose();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug, glbRelPath]);

  useEffect(() => {
    if (controlsRef.current) controlsRef.current.autoRotate = autoRotate;
  }, [autoRotate]);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return;
    root.traverse((obj) => {
      if (obj instanceof THREE.Mesh) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const m of mats) {
          if (m && 'wireframe' in m) (m as THREE.MeshStandardMaterial).wireframe = wireframe;
        }
      }
    });
  }, [wireframe, stats]);

  useEffect(() => {
    const l = lightsRef.current;
    if (!l) return;
    if (lightMode === 'studio') {
      l.scene.background = new THREE.Color('#11151d');
      l.scene.environmentIntensity = 0.85;
      l.hemi.intensity = 1.25;
      l.key.color.setHex(0xfff4e2);
      l.key.intensity = 2.2;
      l.fill.color.setHex(0x9ec5ff);
      l.fill.intensity = 0.9;
      l.rim.color.setHex(0xf59e0b);
      l.rim.intensity = 1.1;
    } else {
      l.scene.background = new THREE.Color('#06080f');
      l.scene.environmentIntensity = 0.35;
      l.hemi.intensity = 0.45;
      l.key.color.setHex(0x88b4ff);
      l.key.intensity = 1.35;
      l.fill.color.setHex(0x2d436e);
      l.fill.intensity = 0.55;
      l.rim.color.setHex(0xff922b);
      l.rim.intensity = 2.3;
    }
  }, [lightMode]);

  return (
    <div className="glb-modal-backdrop" role="dialog" aria-modal="true" aria-label={`${title} 3D İnceleyici`} onClick={onClose}>
      <div className="glb-modal-card" onClick={(e) => e.stopPropagation()}>
        <header className="glb-modal-head">
          <div>
            <strong>{title} · 3D İnceleyici</strong>
            <span className="hint" style={{ marginLeft: 8 }}>{glbRelPath.split('/').pop()}</span>
          </div>
          <button type="button" className="btn btn-sm" onClick={onClose} aria-label="Kapat">
            Kapat (Esc)
          </button>
        </header>

        <div className="glb-canvas-wrap">
          <div ref={hostRef} className="glb-canvas-host" />
          {loading && <div className="glb-overlay-msg">3D model yükleniyor…{loadPct != null ? ` %${loadPct}` : ''}</div>}
          {error && <div className="glb-overlay-msg is-err">{error}</div>}
          <div className="glb-help-pill">Sol tık: Döndür · Tekerlek: Yakınlaştır · Sağ tık: Kaydır</div>
        </div>

        <footer className="glb-modal-foot">
          <div className="glb-controls-row">
            <button
              type="button"
              className={`btn btn-sm ${autoRotate ? 'is-on' : ''}`} aria-pressed={autoRotate}
              onClick={() => setAutoRotate((v) => !v)}
            >
              {autoRotate ? 'Döndürmeyi Durdur' : 'Otomatik Döndür'}
            </button>
            <button
              type="button"
              className={`btn btn-sm ${wireframe ? 'is-on' : ''}`} aria-pressed={wireframe}
              onClick={() => setWireframe((v) => !v)}
            >
              Tel Kafes
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setLightMode((m) => (m === 'studio' ? 'night' : 'studio'))}
            >
              Işık: {lightMode === 'studio' ? 'Stüdyo' : 'Gece'}
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => resetCamRef.current?.()}
            >
              Kamerayı Sıfırla
            </button>
            {stats && stats.animations.length > 0 && (
              <button
                type="button"
                className={`btn btn-sm ${animPlaying ? 'is-on' : ''}`} aria-pressed={animPlaying}
                onClick={() => setAnimPlaying((v) => !v)}
              >
                {animPlaying ? 'Animasyonu Duraklat' : 'Animasyonu Oynat'}
              </button>
            )}
          </div>
          {stats && (
            <span className="hint">
              {stats.meshes} parça · {stats.triangles.toLocaleString('tr-TR')} üçgen
              {stats.animations.length > 0 ? ` · ${stats.animations.length} animasyon` : ''}
            </span>
          )}
        </footer>
      </div>
    </div>
  );
}
