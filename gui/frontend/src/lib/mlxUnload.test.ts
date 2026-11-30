import { describe, expect, it } from 'vitest';
import { mlxUnloadGosterim } from './mlxUnload';

describe('mlxUnloadGosterim', () => {
  it('serbest kalan GB değerini gösterir, ipucu yok', () => {
    const g = mlxUnloadGosterim({ count: 1, mlx_rss_before_gb: 6.2, mlx_rss_after_gb: 0.7, mlx_rss_freed_gb: 5.5, bellek_serbest_birakilmadi: false });
    expect(g.mesaj).toBe('MLX-Serve modelleri boşaltıldı: 5,5 GB serbest kaldı (6,2 GB -> 0,7 GB).');
    expect(g.ipucu).toBe('');
  });

  it('bellek serbest kalmadıysa tutulan GB ve ipucunu döndürür', () => {
    const g = mlxUnloadGosterim({ mlx_rss_before_gb: 5.5, mlx_rss_after_gb: 5.5, mlx_rss_freed_gb: 0, bellek_serbest_birakilmadi: true, mlx_rss_held_gb: 5.5, bellek_ipucu: 'MLX-Serve uygulamasını yeniden başlatın.' });
    expect(g.mesaj).toContain('bellek serbest kalmadı');
    expect(g.mesaj).toContain('5,5 GB tutuyor');
    expect(g.ipucu).toBe('MLX-Serve uygulamasını yeniden başlatın.');
  });

  it('eski sunucuda bellek alanları yoksa düz mesaj verir', () => {
    expect(mlxUnloadGosterim({ count: 0 })).toEqual({ mesaj: 'MLX-Serve modelleri bellekten boşaltıldı.', ipucu: '' });
  });
});
