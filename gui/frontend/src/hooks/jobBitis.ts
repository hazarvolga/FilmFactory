/** Is bitis olayi (backend `bitis_olayi` sozlesmesi): basari yalniz status "done". */
export type JobBitisOlayi = { type: string; status?: string; exit_code?: number; hata?: string };

/** Bitis olayindan kullaniciya gosterilecek tek satirlik bildirim metni. */
export function bitisBildirimi(ad: string, ev: JobBitisOlayi): string {
  if (ev.type === 'done' && (ev.status === undefined || ev.status === 'done')) return `${ad} tamamlandı.`;
  if (ev.status === 'stopped') return `${ad} durduruldu.`;
  if (ev.hata) return `${ad} hata verdi: ${ev.hata}`;
  return ev.exit_code === undefined ? `${ad} hata verdi.` : `${ad} hata verdi (çıkış ${ev.exit_code}).`;
}
