import type { AkisSayfa } from '../../lib/akisSayfa';

export interface SecimKarari {
  secilecek: string | null;
  ileti: string | null;
}

const KALIR: SecimKarari = { secilecek: null, ileti: null };

/**
 * Kullanıcı eyleminden (kaydet/onay/kilit) sonra seçimin sıradaki "şimdi" adımına geçip
 * geçmeyeceğini söyler. Yalnız eylem sonrası ve seçili adım eski "şimdi" iken karar verir;
 * arka plan yenilemesi ya da başka adımı gezen kullanıcı yerinden oynatılmaz.
 * Yalnız seçim kararıdır: hiçbir onay ya da kapı geçişi başlatmaz.
 */
export function sonrakiSecim(onceki: AkisSayfa | null, yeni: AkisSayfa, seciliId: string, eylemSonrasi: boolean): SecimKarari {
  if (!eylemSonrasi || !onceki || seciliId !== onceki.simdi || yeni.simdi === onceki.simdi) return KALIR;
  if (yeni.simdi === null) return { secilecek: null, ileti: 'Tüm adımlar tamam.' };
  const hedef = yeni.adimlar.find((a) => a.id === yeni.simdi);
  if (!hedef) return KALIR;
  return { secilecek: hedef.id, ileti: `Sıradaki adıma geçildi: ${hedef.ad}` };
}
