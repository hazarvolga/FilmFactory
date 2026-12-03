import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, renderHook, screen, act } from '@testing-library/react';
import { PlanListesi, type PlanSatiri } from './PlanListesi';
import { KucukGorsel } from './KucukGorsel';
import { usePlanSecimi } from './usePlanSecimi';

const SATIRLAR: PlanSatiri[] = [
  { id: 'P01', baslik: 'P01 · Açılış', rozet: { durum: 'hazir' } },
  { id: 'P02', baslik: 'P02 · Kovalama', altBaslik: '3 take', rozet: { durum: 'bekliyor', metin: 'Karar bekliyor' } },
];

describe('PlanListesi', () => {
  it('satırları ve seçili işaretini çizer', () => {
    render(<PlanListesi satirlar={SATIRLAR} secili="P02" onSec={() => {}} />);
    const opts = screen.getAllByRole('option');
    expect(opts).toHaveLength(2);
    expect(opts[0]).toHaveAttribute('aria-selected', 'false');
    expect(opts[1]).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByText('Karar bekliyor')).toBeInTheDocument();
  });

  it('satıra tıklayınca onSec id ile çağrılır', () => {
    const onSec = vi.fn();
    render(<PlanListesi satirlar={SATIRLAR} secili="P01" onSec={onSec} />);
    fireEvent.click(screen.getByRole('option', { name: /P02/ }));
    expect(onSec).toHaveBeenCalledWith('P02');
  });

  it('boş listede yer tutucu gösterir', () => {
    render(<PlanListesi satirlar={[]} secili={null} onSec={() => {}} />);
    expect(screen.getByText('Plan yok')).toBeInTheDocument();
    expect(screen.queryAllByRole('option')).toHaveLength(0);
  });
});

describe('KucukGorsel', () => {
  it('url yoksa yer tutucu çizer, img yok', () => {
    const { container } = render(<KucukGorsel alt="x" />);
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('.hub-kucukgorsel--bos')).not.toBeNull();
  });

  it('resim hata verirse yer tutucuya düşer', () => {
    const { container } = render(<KucukGorsel url="/a.png" alt="x" />);
    const img = container.querySelector('img')!;
    expect(img).not.toBeNull();
    fireEvent.error(img);
    expect(container.querySelector('img')).toBeNull();
    expect(container.querySelector('.hub-kucukgorsel--bos')).not.toBeNull();
  });

  it('video turunde video öğesi çizer', () => {
    const { container } = render(<KucukGorsel url="/a.mp4" tur="video" alt="x" />);
    expect(container.querySelector('video')).not.toBeNull();
  });
});

describe('usePlanSecimi', () => {
  it('seçili plan listeden düşünce ilk plana döner', () => {
    const { result, rerender } = renderHook(({ idler }) => usePlanSecimi(idler), {
      initialProps: { idler: ['a', 'b', 'c'] },
    });
    expect(result.current.secili).toBe('a');
    act(() => result.current.sec('c'));
    expect(result.current.secili).toBe('c');
    rerender({ idler: ['a', 'b'] });
    expect(result.current.secili).toBe('a');
  });

  it('boş listede null', () => {
    const { result } = renderHook(() => usePlanSecimi([]));
    expect(result.current.secili).toBeNull();
  });
});
