import type { KilitSatiri, UretimDurum } from '../../../lib/uretimDurum';

export type KilitTuru = 1 | 2;

/** Kapının sabit metinleri: neyi kilitlediği, düğmeler, kaldırma sorusu (neyin eskimiş görüneceği), pilot notu. */
export interface KilitMetni {
  baslik: string;
  kilitler: string;
  ver: string;
  kaldir: string;
  soru: string;
  evet: string;
  pilot: string;
  /** Her zaman görünen ek açıklama (K1: kaldırmanın pilotu durdurduğu; K2: danışma niteliği). */
  ek: string;
}

export const KILIT_METINLERI: Record<KilitTuru, KilitMetni> = {
  1: {
    baslik: 'KİLİT 1 · Ön prodüksiyon onayı',
    kilitler: 'Kilitlenen: storyboard tahtası (çekim kapısı). 7 Çekim, 8 Dailies ve 9 Kurgu bu tahtaya dayanır.',
    ver: 'Ön prodüksiyonu onayla',
    kaldir: 'Onayı kaldır',
    soru: 'Storyboard onayı kaldırılacak. Dosyalar ve diğer onaylar (keyframe, niyet, senaryo…) silinmez. 7 Çekim, 8 Dailies ve 9 Kurgu\'da çıktısı olan adımlar eskimiş görünür. Otomatik pilot onayı yeniden vermez ve siz yeniden onaylayana kadar çekim başlatmaz.',
    evet: 'Evet, onayı kaldır',
    pilot: 'Pilot durak 1 burada durur.',
    ek: 'Onayı kaldırırsanız otomatik pilot onayı kendiliğinden yeniden vermez ve siz yeniden onaylayana kadar çekim yapmaz.',
  },
  2: {
    baslik: 'KİLİT 2 · Picture lock',
    kilitler: 'Kilitlenen: kurgunun bugünkü kesimi (edit.json klipleri). 10 Skor, 11 Ses & miks, 12 Master ve 13 Teslim bu kesime dayanır.',
    ver: 'Picture lock ver',
    kaldir: 'Picture lock\'u kaldır',
    soru: 'Picture lock kaydı kaldırılacak. Dosyalar ve diğer onaylar silinmez. 10 Skor, 11 Ses & miks, 12 Master ve 13 Teslim\'de çıktısı olan adımlar eskimiş görünür.',
    evet: 'Evet, kilidi kaldır',
    pilot: 'Pilot durak 2 burada durur.',
    ek: 'Picture lock bilgi amaçlıdır, hiçbir komutu engellemez.',
  },
};

/** Not boşken düğmenin yanındaki neden (sunucu da 422 döner). */
export const BOS_NOT = 'Not olmadan kilitlenmez: yönetmenin sözünü yazın.';

const DURUM_ADI: Record<string, string> = {
  yok: 'yok (onay verilmedi)', otomatik: 'otomatik (pilot önerisi)', ok: 'onaylı, kilitli',
  bayat: 'bayat (içerik kilitten sonra değişti)', kaldirildi: 'kaldırıldı',
};

const KAYNAK_ADI: Record<string, string> = { yonetmen: 'yönetmen', otomatik: 'otomatik pilot' };

export interface KayitDurumu {
  /** Kaydın sunucudaki hali; okunamadıysa null (yazma düğmesi sunulmaz). */
  kayit: KilitSatiri<string> | null;
  etiket: string;
  /** Verme düğmesi: kayıt yönetmen onayıyla güncel değilse. */
  verilebilir: boolean;
  /** Kaldırma düğmesi: kayıt varsa (onaylı, pilot önerisi ya da bayat). */
  kaldirilabilir: boolean;
}

const BILINEN = new Set(Object.keys(DURUM_ADI));

/** Kapının kaydı `uretim-durum.kilit_n`'den; tanınmayan ya da okunamayan kayıt "bilinmiyor" (fail-closed). */
export function kayitDurumu(tur: KilitTuru, ud: UretimDurum | null): KayitDurumu {
  const k = (tur === 1 ? ud?.kilit_1 : ud?.kilit_2) as KilitSatiri<string> | null | undefined;
  if (!k || typeof k !== 'object' || !BILINEN.has(k.durum)) {
    return { kayit: null, etiket: 'bilinmiyor', verilebilir: false, kaldirilabilir: false };
  }
  const kayitVar = k.durum === 'ok' || k.durum === 'otomatik' || k.durum === 'bayat';
  return { kayit: k, etiket: DURUM_ADI[k.durum], verilebilir: k.durum !== 'ok', kaldirilabilir: kayitVar };
}

/** "yönetmen · 2026-12-01T10:00" biçiminde kayıt ayrıntısı; kayıt yoksa null. */
export function kayitAyrintisi(k: KilitSatiri<string> | null): string | null {
  if (!k) return null;
  const parcalar = [k.kaynak ? KAYNAK_ADI[k.kaynak] ?? k.kaynak : null, k.zaman].filter(Boolean);
  return parcalar.length ? parcalar.join(' · ') : null;
}
