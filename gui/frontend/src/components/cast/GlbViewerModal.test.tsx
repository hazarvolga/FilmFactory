import { render } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

const calls = vi.hoisted(() => ({
  dracoPath: '',
  dracoBound: 0,
  meshoptBound: 0,
  pmrem: 0,
  dracoDisposed: 0,
  pmremDisposed: 0,
  envRtDisposed: 0,
}));

vi.mock('three', async () => {
  const actual = await vi.importActual<typeof import('three')>('three');
  class MockWebGLRenderer {
    domElement = document.createElement('canvas');
    outputColorSpace = '';
    toneMapping = 0;
    toneMappingExposure = 1;
    setPixelRatio() {}
    setSize() {}
    render() {}
    dispose() {}
  }
  class MockPMREMGenerator {
    fromScene() {
      calls.pmrem += 1;
      return { texture: { isTexture: true }, dispose: () => { calls.envRtDisposed += 1; } };
    }
    dispose() { calls.pmremDisposed += 1; }
  }
  return {
    ...actual,
    WebGLRenderer: MockWebGLRenderer,
    PMREMGenerator: MockPMREMGenerator,
  };
});

vi.mock('three/examples/jsm/controls/OrbitControls.js', () => ({
  OrbitControls: class {
    enableDamping = false;
    dampingFactor = 0;
    autoRotate = false;
    autoRotateSpeed = 0;
    minDistance = 0;
    maxDistance = 0;
    target = { set() {} };
    update() {}
    dispose() {}
  },
}));

vi.mock('three/examples/jsm/loaders/GLTFLoader.js', () => ({
  GLTFLoader: class {
    setDRACOLoader() { calls.dracoBound += 1; }
    setMeshoptDecoder() { calls.meshoptBound += 1; }
    load() {}
  },
}));

vi.mock('three/examples/jsm/loaders/DRACOLoader.js', () => ({
  DRACOLoader: class {
    setDecoderPath(p: string) { calls.dracoPath = p; }
    dispose() { calls.dracoDisposed += 1; }
  },
}));

vi.mock('three/examples/jsm/libs/meshopt_decoder.module.js', () => ({
  MeshoptDecoder: { supported: true },
}));

vi.mock('three/examples/jsm/environments/RoomEnvironment.js', () => ({
  RoomEnvironment: class {
    dispose() {}
  },
}));

import GlbViewerModal from './GlbViewerModal';

describe('GlbViewerModal Draco/Meshopt/IBL ve dispose', () => {
  afterEach(() => {
    calls.dracoPath = '';
    calls.dracoBound = 0;
    calls.meshoptBound = 0;
    calls.pmrem = 0;
    calls.dracoDisposed = 0;
    calls.pmremDisposed = 0;
    calls.envRtDisposed = 0;
    vi.restoreAllMocks();
  });

  it('yerel Draco, Meshopt, RoomEnvironment IBL bağlar ve unmount sırasında hepsini temizler', () => {
    const origRO = globalThis.ResizeObserver;
    globalThis.ResizeObserver = class {
      observe() {}
      disconnect() {}
      unobserve() {}
    } as unknown as typeof ResizeObserver;
    vi.spyOn(window, 'requestAnimationFrame').mockReturnValue(1);
    vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {});

    const { unmount } = render(
      <GlbViewerModal slug="demo" title="Gemi" glbRelPath="01_bible/gemi.glb" onClose={() => {}} />,
    );

    expect(calls.dracoPath).toBe('/draco/');
    expect(calls.dracoBound).toBe(1);
    expect(calls.meshoptBound).toBe(1);
    expect(calls.pmrem).toBe(1);

    unmount();

    expect(calls.dracoDisposed).toBe(1);
    expect(calls.pmremDisposed).toBe(1);
    expect(calls.envRtDisposed).toBe(1);

    globalThis.ResizeObserver = origRO;
  });
});
