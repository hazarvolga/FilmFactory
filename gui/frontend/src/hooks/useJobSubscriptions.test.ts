import { renderHook } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';

const kapatilanlar: string[] = [];
vi.mock('../api', async (asil) => ({
  ...(await asil<typeof import('../api')>()),
  subscribeJobLogs: (id: string) => () => { kapatilanlar.push(id); },
}));

const { useJobSubscriptions } = await import('./useJob');

describe('useJobSubscriptions', () => {
  it('bileşen kapanınca açık iş akışlarının hepsi kapanır; kapandıktan sonraki abonelik yok sayılır', () => {
    kapatilanlar.length = 0;
    const { result, unmount } = renderHook(() => useJobSubscriptions());
    result.current('a', () => {});
    result.current('b', () => {});
    unmount();
    expect(kapatilanlar.sort()).toEqual(['a', 'b']);
    const sonra = result.current('c', () => {});
    sonra();
    expect(kapatilanlar).not.toContain('c');
  });
});
