import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { ShotItem } from '../types';
import { ShotDetail } from './ShotDetail';

const { bos } = vi.hoisted(() => ({ bos: () => null }));
vi.mock('./actions/ShotEngineControls', () => ({ ShotEngineControls: bos }));
vi.mock('./actions/ShotContinuityChips', () => ({ ShotContinuityChips: bos }));
vi.mock('./actions/BlenderKeyframesButton', () => ({ BlenderKeyframesButton: bos }));
vi.mock('./actions/BlenderSceneButton', () => ({ BlenderSceneButton: bos }));
vi.mock('./NiyetPanel', () => ({ NiyetPanel: bos }));
vi.mock('./ShotCameraControls', () => ({ ShotCameraControls: bos }));
vi.mock('./actions/BlenderShootButton', () => ({
  BlenderShootButton: ({ shotId }: { shotId: string }) => <button type="button">Blender ile çek {shotId}</button>,
}));

function ciz(engine: string, inline: boolean) {
  const shot = { id: 'sc01_sh01', engine } as unknown as ShotItem;
  render(
    <ShotDetail slug="amat" shot={shot} intent={null} ratioClass="r169" inline={inline} notify={vi.fn()}
      onIntent={vi.fn()} reload={vi.fn()} onClose={vi.fn()} />,
  );
}

describe('ShotDetail Blender çekim düğmesi', () => {
  it.each([[true], [false]])('blender planında görünür (inline=%s)', (inline) => {
    ciz('blender', inline);
    expect(screen.getByRole('button', { name: 'Blender ile çek sc01_sh01' })).toBeInTheDocument();
  });

  it.each([['h3'], ['kod']])('%s planında görünmez', (engine) => {
    ciz(engine, true);
    expect(screen.queryByRole('button', { name: /Blender ile çek/ })).toBeNull();
  });
});
