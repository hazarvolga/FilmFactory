export type Durum = 'yok' | 'taslak' | 'onayli' | 'bayat';
export type Tur = 'karakter' | 'mekan' | 'saat' | 'nesne';

export interface Suggestion { tur: Tur; ad: string; neden?: string; sahneler?: number[] }
export interface Scene {
  id: string; no: number; baslik: string; ozet?: string; slugline?: string; mekan?: string; saat?: string;
  karakterler?: string[]; nesneler?: string[]; olay?: string; replik?: { kim: string; soz: string }[];
  ses?: { ortam: string; muzik: string; efekt: string }; sure_sn?: number; planlar?: string[]; detay?: boolean;
  perde?: number | string; kaynak?: string; yeni_oneriler?: Suggestion[];
  /** Plan listesi sahnesi: kimlikli ayrıntı (mekân, saat, kişi, nesne, ses) yazıldı mı. */
  zenginlestirildi?: boolean;
}
export interface Stage { durum: Durum; sahne: number; detayli: number; model: string; zaman: string; onay: { not: string; zaman: string; kaynak?: 'yonetmen' | 'otomatik' } | null; kaynak: string }
/** Senaryodan öner'in kaydettiği iz (00_brief/oneri_kaynak.json): hangi senaryo özetinden, ne zaman. */
export interface OneriKaynak { hash: string; zaman: string; tur?: string }
/** Anlatımın algılanan (ya da elle seçilen) türü; GET /story içinde `anlatim_tur`. */
export type AnlatimTurAd = 'fikir' | 'sinopsis' | 'plan_listesi' | 'tam_senaryo';
export interface AnlatimTur {
  tur: AnlatimTurAd;
  otomatik: boolean;
  kanit: { kelime: number; pik_satir: number; kimlikli: number; slugline: number };
}
export const TUR_AD: Record<AnlatimTurAd, string> = { fikir: 'Fikir', sinopsis: 'Sinopsis', plan_listesi: 'Plan listesi', tam_senaryo: 'Tam senaryo' };
/** Plan listesi ve tam senaryo özetlenmez; doğrudan plan ve sahnelere çevrilir. */
export const yapisalMi = (t?: AnlatimTurAd | null) => t === 'plan_listesi' || t === 'tam_senaryo';
/** Rozet metni: "Algılandı: Plan listesi (17 satır, 17 kimlikli)"; elle seçildiyse "Elle seçildi: ...". Eski sunucuda alan yok: null (rozet yok). */
export function turRozetMetni(a?: AnlatimTur | null): string | null {
  if (!a) return null;
  const k = a.kanit ?? { kelime: 0, pik_satir: 0, kimlikli: 0, slugline: 0 };
  const onek = a.otomatik ? 'Algılandı' : 'Elle seçildi';
  if (a.tur === 'plan_listesi') return `${onek}: ${TUR_AD.plan_listesi} (${k.pik_satir} satır, ${k.kimlikli} kimlikli)`;
  if (a.tur === 'tam_senaryo') return `${onek}: ${TUR_AD.tam_senaryo} (${k.slugline} sahne başlığı)`;
  return `${onek}: ${TUR_AD[a.tur]}`;
}
export function turAciklamasi(t?: AnlatimTurAd | null): string {
  if (yapisalMi(t)) return 'Metniniz özetlenmeyecek; doğrudan plan ve sahnelere çevrilecek.';
  if (t === 'sinopsis') return 'Metniniz yerel modelle sinopsise düzenlenecek.';
  return 'Metniniz yerel modelle sinopsise genişletilecek.';
}
export interface PlanIceAktarSonuc { yazildi: boolean; planlar: string[]; sahneler: number; atlanan: { id: string; neden: string }[]; yedek: string }

/** F20: Sosyal medya filminin otomatik ölçüleri (GET /story `sosyal_profil`, GET /sosyal/profiller satırları). */
export interface GuvenliAlan { ust: number; alt: number; yan: number; sag_eylem_genislik?: number; sag_eylem_yukseklik?: number }
export interface SosyalProfil {
  hedef: string | null; aspect: string; master_res: string; preview_res: string; teslim_res?: string; keyframe_res?: string;
  max_sure_sn: number; platform_limit_sn?: number | null; kanca_sn: number; varsayilan_sure_sn: number;
  guvenli_alan: GuvenliAlan; dogrulandi: boolean; dogrulama_tarihi?: string; dogrulama_notu?: string; fps?: number; fps_notu?: string;
  /** Yalnız GET /story içinde (kayıtlı filme göre). */
  uygulandi?: boolean; uygulanmadi_nedeni?: string | null;
}
/** PUT /brief yanıtındaki `sosyal_uygulama` (yalnız sosyal filmlerde). */
export interface SosyalUygulama { uygulandi: boolean; uygulanmadi_nedeni?: string | null; doldurulan?: string[]; aspect_degisti?: boolean }

export interface Story {
  /** Eski sunucularda ve filmlerde yok: 'fikir' say, rozet gösterme. */
  anlatim_tur?: AnlatimTur;
  anlatim: { var: boolean; karakter: number };
  sinopsis: { durum: Durum; model: string; zaman: string; onay: { not: string; zaman: string; kaynak?: 'yonetmen' | 'otomatik' } | null; karakter: number };
  senaryo: Stage;
  sinopsis_metin: string;
  sahneler: Scene[];
  yeni_oneriler: Suggestion[];
  /** Şimdiki senaryo (yoksa sinopsis + anlatım) özeti; öneri izinden farklıysa öneriler bayattır. */
  senaryo_hash?: string;
  oneri_kaynak?: OneriKaynak | null;
  /** Temel bilgilerin (süre, tür, en-boy vb.) şimdiki özeti ve zincirin üretildiği andaki özeti; farklıysa zincir "güncelle?" işareti alır. Eski sunucuda yok. */
  temel_hash?: string;
  temel_kaynak?: string;
  /** Tür Sosyal medya değilse null; eski sunucuda yok. */
  sosyal_profil?: SosyalProfil | null;
}
export interface Links {
  sayilar: Record<string, number>;
  eksik_kayit: Suggestion[];
  kullanilmayan: Record<string, string[]>;
  planlar_sahnesiz: string[];
  sahne_planisiz: string[];
  sahne_sessiz: string[];
  detaysiz: string[];
}
export const DURUM_ETIKET: Record<Durum, string> = { yok: 'Henüz yok', taslak: 'Taslak', onayli: 'Onaylı', bayat: 'Bayat' };
export const durumClass = (d: Durum) => (d === 'onayli' ? 'st-locked' : d === 'taslak' ? 'st-pending' : d === 'bayat' ? 'st-stale' : '');
