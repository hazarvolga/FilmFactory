import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { CastCard } from './CastCard';

const temel = (ek: object = {}) => ({
  slug: 'film',
  id: 'selin',
  value: { description: 'a woman', tr: 'Selin', ref: '01_bible/referans/karakter/selin.png' },
  candidates: [],
  busy: null,
  working: false,
  onTr: vi.fn(),
  onTrBlur: vi.fn(),
  onOpen: vi.fn(),
  onPreview: vi.fn(),
  ...ek,
});

/** Yönetmen görselin kendisine tıklayınca büyük pencereyi bekler; köşedeki küçük "Büyüt" gözden kaçıyordu (29.11.2026). */
describe('CastCard görsel tıklaması', () => {
  it('görsel varsa görsele tıklamak büyük pencereyi açar, ayrıntı çekmecesini açmaz', async () => {
    const onZoom = vi.fn();
    const onOpen = vi.fn();
    render(<CastCard {...temel({ onZoom, onOpen })} />);

    await userEvent.click(screen.getByRole('img', { name: 'selin önizleme' }));

    expect(onZoom).toHaveBeenCalledTimes(1);
    expect(onOpen).not.toHaveBeenCalled();
  });

  it('görsel yokken önizleme alanına tıklamak ayrıntı çekmecesini açar', async () => {
    const onZoom = vi.fn();
    const onOpen = vi.fn();
    render(<CastCard {...temel({ onZoom, onOpen, value: { description: 'a woman', tr: 'Selin' } })} />);

    await userEvent.click(screen.getByRole('button', { name: 'selin ayrıntısını aç' }));

    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(onZoom).not.toHaveBeenCalled();
  });

  it('ayrıntı çekmecesi kart başlığından açılabilir', async () => {
    const onOpen = vi.fn();
    render(<CastCard {...temel({ onZoom: vi.fn(), onOpen })} />);

    await userEvent.click(screen.getByRole('button', { name: 'selin ayrıntılarını ve adaylarını aç' }));

    expect(onOpen).toHaveBeenCalledTimes(1);
  });

  it('cutoutUrl varsa 3B kesim küçük resmini gösterir ve tıklanınca GLB yerine kesim inceleyiciyi açar', async () => {
    const onInspectCutout = vi.fn();
    const onInspectGlb = vi.fn();
    render(
      <CastCard
        {...temel({
          glbRelPath: '01_bible/referans/karakter/selin.glb',
          glbPreviews: ['01_bible/referans/karakter/selin__glb_onizleme/kareler/000000.png'],
          cutoutUrl: '/api/media/film/01_bible/referans/karakter/selin.cutout.png',
          onInspectCutout,
          onInspectGlb,
        })}
      />,
    );

    const cutBtn = screen.getByRole('button', { name: 'selin 3B kesim (.cutout.png)' });
    const cutImg = screen.getByRole('img', { name: 'selin 3B kesim (.cutout.png)' });
    expect(cutImg.getAttribute('src')).toBe('/api/media/film/01_bible/referans/karakter/selin.cutout.png');

    await userEvent.click(cutBtn);
    expect(onInspectCutout).toHaveBeenCalledTimes(1);
    expect(onInspectGlb).not.toHaveBeenCalled();
  });
});
