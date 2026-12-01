import { renderHook } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { usePilotGezinme } from './usePilotGezinme';

describe('usePilotGezinme', () => {
  it('veri yüklenirken istek yok sayılır: "bulunamadı" bildirimi ve seçim yok', () => {
    const notify = vi.fn();
    const secVeYaz = vi.fn();
    const { result } = renderHook(() => usePilotGezinme({ birlesik: [], a13: [], durumlar: {}, veri: null, notify, secVeYaz, yonlendirmeyiKapat: vi.fn() }));
    result.current('storyboard');
    expect(notify).not.toHaveBeenCalled();
    expect(secVeYaz).not.toHaveBeenCalled();
  });
});
