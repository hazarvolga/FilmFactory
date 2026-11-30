/** POST /api/system/mlx/unload yanıtı (bellek alanları eski sunucuda yok). */
export interface MlxUnloadSonuc {
  count?: number;
  mlx_rss_before_gb?: number;
  mlx_rss_after_gb?: number;
  mlx_rss_freed_gb?: number;
  mlx_rss_held_gb?: number;
  bellek_serbest_birakilmadi?: boolean;
  bellek_ipucu?: string;
}

export interface MlxUnloadGosterim {
  /** Ana satır: kaç GB serbest kaldı. */
  mesaj: string;
  /** Bellek geri verilmediyse ipucu (sarı uyarı, hata değil); aksi halde boş. */
  ipucu: string;
}

const gb = (n: number) => n.toFixed(1).replace('.', ',');

export function mlxUnloadGosterim(r: MlxUnloadSonuc): MlxUnloadGosterim {
  const bos = r.bellek_serbest_birakilmadi === true;
  const once = r.mlx_rss_before_gb;
  const sonra = r.mlx_rss_after_gb;
  const acik = typeof once === 'number' && typeof sonra === 'number' ? ` (${gb(once)} GB -> ${gb(sonra)} GB)` : '';
  if (bos) {
    const tutulan = typeof r.mlx_rss_held_gb === 'number' ? r.mlx_rss_held_gb : sonra;
    const tut = typeof tutulan === 'number' ? ` MLX-Serve hâlâ ${gb(tutulan)} GB tutuyor.` : '';
    return { mesaj: `Modeller boşaltıldı ama bellek serbest kalmadı.${tut}${acik}`, ipucu: r.bellek_ipucu || '' };
  }
  const freed = r.mlx_rss_freed_gb;
  if (typeof freed === 'number') return { mesaj: `MLX-Serve modelleri boşaltıldı: ${gb(freed)} GB serbest kaldı${acik}.`, ipucu: '' };
  return { mesaj: 'MLX-Serve modelleri bellekten boşaltıldı.', ipucu: '' };
}
