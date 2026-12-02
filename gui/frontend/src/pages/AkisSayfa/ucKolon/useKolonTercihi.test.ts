import { act, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { useKolonTercihi } from './useKolonTercihi';

function darEkran(dar: boolean) {
  vi.stubGlobal('matchMedia', (q: string) => ({
    matches: dar, media: q, addEventListener: vi.fn(), removeEventListener: vi.fn(),
  }));
}

describe('useKolonTercihi', () => {
  beforeEach(() => { localStorage.clear(); });
  afterEach(() => { vi.restoreAllMocks(); });

  it('varsayılan iki kolon kapalı', () => {
    const { result } = renderHook(() => useKolonTercihi());
    expect(result.current.solAcik).toBe(false);
    expect(result.current.sagAcik).toBe(false);
  });

  it("'0' kapalı okunur; değiştirince anahtar '1' yazılır", () => {
    localStorage.setItem('ff.ucKolon.sol', '0');
    const { result } = renderHook(() => useKolonTercihi());
    expect(result.current.solAcik).toBe(false);
    act(() => { result.current.solDegis(); });
    expect(result.current.solAcik).toBe(true);
    expect(localStorage.getItem('ff.ucKolon.sol')).toBe('1');
    act(() => { result.current.sagDegis(); });
    expect(localStorage.getItem('ff.ucKolon.sag')).toBe('1');
  });

  it('depolama fırlatırsa iki kolon kapalı ve hata yok', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('engelli'); });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('engelli'); });
    const { result } = renderHook(() => useKolonTercihi());
    expect(result.current.solAcik).toBe(false);
    expect(result.current.sagAcik).toBe(false);
    act(() => { result.current.solDegis(); });
    expect(result.current.solAcik).toBe(true);
  });

  it('dar ekranda ayrı anahtar kullanılır ve varsayılan kapalı', () => {
    darEkran(true);
    localStorage.setItem('ff.ucKolon.sol', '1');
    const { result } = renderHook(() => useKolonTercihi());
    expect(result.current.solAcik).toBe(false);
    expect(result.current.sagAcik).toBe(false);
    act(() => { result.current.solDegis(); });
    expect(localStorage.getItem('ff.ucKolon.dar.sol')).toBe('1');
    expect(localStorage.getItem('ff.ucKolon.sol')).toBe('1');
  });
});
