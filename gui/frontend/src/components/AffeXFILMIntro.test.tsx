import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

const stats = vi.hoisted(() => ({
  rendererDisposed: 0,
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
    dispose() { stats.rendererDisposed += 1; }
  }
  class MockPMREMGenerator {
    fromScene() {
      return { texture: { isTexture: true }, dispose: () => { stats.envRtDisposed += 1; } };
    }
    dispose() { stats.pmremDisposed += 1; }
  }
  return {
    ...actual,
    WebGLRenderer: MockWebGLRenderer,
    PMREMGenerator: MockPMREMGenerator,
  };
});

vi.mock('three/examples/jsm/environments/RoomEnvironment.js', () => ({
  RoomEnvironment: class {
    dispose() {}
  },
}));

import AffeXFILMIntro from './AffeXFILMIntro';

describe('AffeXFILMIntro A24/IMAX 3B açılış animasyonu', () => {
  afterEach(() => {
    stats.rendererDisposed = 0;
    stats.pmremDisposed = 0;
    stats.envRtDisposed = 0;
    vi.restoreAllMocks();
  });

  it('Geç düğmesi ve Esc ile anında kapanır; unmount sırasında tüm Three.js kaynaklarını temizler', () => {
    const origRO = globalThis.ResizeObserver;
    globalThis.ResizeObserver = class {
      observe() {}
      disconnect() {}
      unobserve() {}
    } as unknown as typeof ResizeObserver;
    vi.spyOn(window, 'requestAnimationFrame').mockReturnValue(1);
    vi.spyOn(window, 'cancelAnimationFrame').mockImplementation(() => {});

    const onDone = vi.fn();
    const { unmount } = render(<AffeXFILMIntro onDone={onDone} />);

    expect(screen.getByRole('dialog', { name: 'AffeXFILM 3B açılış animasyonu' })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Geç (Esc)' }));
    expect(onDone).toHaveBeenCalledTimes(1);

    unmount();
    expect(stats.rendererDisposed).toBe(1);
    expect(stats.pmremDisposed).toBe(1);
    expect(stats.envRtDisposed).toBe(1);

    const onDoneEsc = vi.fn();
    const r2 = render(<AffeXFILMIntro onDone={onDoneEsc} />);
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onDoneEsc).toHaveBeenCalledTimes(1);
    r2.unmount();

    globalThis.ResizeObserver = origRO;
  });
});
