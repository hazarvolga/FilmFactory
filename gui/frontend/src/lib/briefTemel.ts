/** Temel Bilgiler: Tür, Yayın hedefi, tahmini plan sayısı ve tempo ipucu. Satırlar brief.md içinde düz satırdır
 *  (`- Tür:`, `- Yayın hedefi:`, `- Tahmini plan sayısı:`); diğer satırlar olduğu gibi korunur. */
import { parseBrief, serializeBrief } from './brief';
import type { GuvenliAlan, SosyalProfil, SosyalUygulama } from './story';

export const TUR_SECENEKLERI = ['Fragman', 'Kısa film', 'Reklam', 'Klip', 'Belgesel', 'Sosyal medya'] as const;
export type TurAd = (typeof TUR_SECENEKLERI)[number];
/** Brief'te Tür satırı yoksa gösterilen (ama yazılmayan) değer. */
export const VARSAYILAN_TUR: TurAd = 'Kısa film';
export const SOSYAL_MEDYA: TurAd = 'Sosyal medya';

export const YAYIN_HEDEFLERI = ['Instagram Reels', 'YouTube Shorts', 'TikTok', 'X', 'LinkedIn'] as const;
export const DIKEY_ENBOY = '9:16';

/** "0.083" -> "%8". */
const yuzde = (v: number) => `%${Math.round(v * 100)}`;

/** Güvenli alan, okunur biçimde: "üst %8, alt %23, yanlar %7, sağda eylem sütunu %11 x %38". */
export function guvenliAlanMetni(g: GuvenliAlan | undefined | null): string {
  if (!g) return '';
  const parcalar = [`üst ${yuzde(g.ust)}`, `alt ${yuzde(g.alt)}`, `yanlar ${yuzde(g.yan)}`];
  if (g.sag_eylem_genislik && g.sag_eylem_yukseklik) {
    parcalar.push(`sağda eylem sütunu ${yuzde(g.sag_eylem_genislik)} x ${yuzde(g.sag_eylem_yukseklik)}`);
  }
  return parcalar.join(', ');
}

/** "2026-11-30" -> "30.11.2026"; okunamazsa metin olduğu gibi. */
export function tarihTr(iso: string | undefined): string {
  const m = (iso ?? '').match(/^(\d{4})-(\d{2})-(\d{2})/);
  return m ? `${m[3]}.${m[2]}.${m[1]}` : (iso ?? '');
}

/** Rozet: doğrulanmadıysa "Varsayılan, platformdan doğrulayın", doğrulandıysa "Doğrulandı <tarih>". */
export function dogrulamaRozeti(p: Pick<SosyalProfil, 'dogrulandi' | 'dogrulama_tarihi'>): string {
  return p.dogrulandi ? `Doğrulandı ${tarihTr(p.dogrulama_tarihi)}`.trim() : 'Varsayılan, platformdan doğrulayın';
}

/** Yayın hedefine uyan profil (tablo satırı); eşleşme yoksa hedefsiz varsayılan satır. */
export function profilSec(profiller: SosyalProfil[], hedef: string): SosyalProfil | null {
  const h = hedef.trim();
  return profiller.find((p) => (p.hedef ?? '') === h) ?? profiller.find((p) => !p.hedef) ?? null;
}

const DOLDURULAN_AD: Record<string, string> = { platform: 'Platform ve en-boy', sure_hedefi: 'Süre hedefi' };

/** Kayıttan sonra tek satırlık durum: ne otomatik ayarlandı ya da neden uygulanamadı. */
export function sosyalUygulamaMetni(u: SosyalUygulama | null | undefined, enBoy = DIKEY_ENBOY): string {
  if (!u) return '';
  const adlar = (u.doldurulan ?? []).map((k) => DOLDURULAN_AD[k] ?? k);
  if (u.uygulandi) {
    const yapilan = [...(u.aspect_degisti ? [`en-boy ${enBoy}`] : []), ...adlar];
    return yapilan.length ? `Otomatik ayarlandı: ${yapilan.join(', ')}.` : `Ölçüler zaten uygun (en-boy ${enBoy}).`;
  }
  const neden = u.uygulanmadi_nedeni || 'Ölçüler uygulanamadı.';
  return adlar.length ? `${neden} Yine de dolduruldu: ${adlar.join(', ')}.` : neden;
}

/** Ortalama plan süresi bu aralıktaysa (sn, uçlar dahil) tempo tutarlı sayılır. */
export const TEMPO_MIN_SN = 2;
export const TEMPO_MAX_SN = 8;

const DRAMATURJI: Record<TurAd, string> = {
  Fragman: 'film-3-perde',
  'Kısa film': 'film-3-perde',
  Belgesel: 'film-3-perde',
  Klip: 'film-3-perde',
  Reklam: 'reklam-av',
  'Sosyal medya': 'dikey-9-16',
};
export const dramaturjiPaketi = (tur: TurAd | '') => (tur ? DRAMATURJI[tur] : DRAMATURJI[VARSAYILAN_TUR]);

const kucuk = (s: string) => s.trim().toLocaleLowerCase('tr');

/** Brief'teki Tür satırının bilinen karşılığı; satır boşsa ya da yoksa varsayılan; bilinmeyen metin için ''. */
export function turSecimi(md: string): TurAd | '' {
  const v = briefDegeri(md, 'tur').trim();
  if (!v) return VARSAYILAN_TUR;
  return TUR_SECENEKLERI.find((t) => kucuk(t) === kucuk(v)) ?? '';
}

export function briefDegeri(md: string, key: string): string {
  return parseBrief(md).find((r) => r.key === key)?.value ?? '';
}

/** "1 dk", "60 sn", "1:30", "1-2 dk", "1 dk 30 sn" -> saniye; okunamazsa null. Sunucudaki brief_hedef_sure ile aynı kurallar. */
export function parseSureSn(text: string): number | null {
  const d = text.trim().toLowerCase();
  if (!d) return null;
  const sayi = (x: string) => parseFloat(x.replace(',', '.'));
  const mmss = d.match(/(\d+)\s*:\s*(\d{1,2})/);
  if (mmss) {
    const sn = Number(mmss[1]) * 60 + Number(mmss[2]);
    return sn > 0 ? sn : null;
  }
  const aralik = d.match(/(\d+(?:[.,]\d+)?)\s*[-–]\s*(\d+(?:[.,]\d+)?)\s*(dk|dakika|min|sn|saniye|sec|s)?\b/);
  if (aralik) {
    const carpan = ['dk', 'dakika', 'min'].includes(aralik[3] || '') ? 60 : 1;
    const toplam = sayi(aralik[1]) + sayi(aralik[2]);
    return toplam > 0 ? Math.round((toplam / 2) * carpan * 100) / 100 : null;
  }
  const dk = d.match(/(\d+(?:[.,]\d+)?)\s*(?:dk|dakika|min)\b/);
  const sn = d.match(/(\d+(?:[.,]\d+)?)\s*(?:sn|saniye|sec|s)\b/);
  if (dk || sn) {
    const toplam = (dk ? sayi(dk[1]) * 60 : 0) + (sn ? sayi(sn[1]) : 0);
    return toplam > 0 ? Math.round(toplam * 100) / 100 : null;
  }
  const tek = d.match(/(\d+(?:[.,]\d+)?)/);
  if (tek) {
    const v = sayi(tek[1]);
    return v > 0 ? v : null;
  }
  return null;
}

/** "17", "~17 plan" -> 17; okunamazsa ya da 0 ise null. */
export function parsePlanSayisi(text: string): number | null {
  const m = text.match(/\d+/);
  const n = m ? Number(m[0]) : 0;
  return n > 0 ? n : null;
}

export interface Tempo { ortalamaSn: number; tutarli: boolean }

/** Süre / plan sayısı; ikisinden biri okunamazsa null (ipucu gösterilmez). */
export function tempoDurumu(sureMetni: string, planMetni: string): Tempo | null {
  const sure = parseSureSn(sureMetni);
  const plan = parsePlanSayisi(planMetni);
  if (sure === null || plan === null) return null;
  const ortalamaSn = sure / plan;
  return { ortalamaSn, tutarli: ortalamaSn >= TEMPO_MIN_SN && ortalamaSn <= TEMPO_MAX_SN };
}

export const ondalikTr = (n: number) => String(Math.round(n * 10) / 10).replace('.', ',');

const ETIKET: Record<string, string> = {
  tur: 'Tür',
  yayin: 'Yayın hedefi',
  plan: 'Tahmini plan sayısı',
  amac: 'Amaç',
  sure: 'Süre hedefi',
  platform: 'Platform ve en-boy oranı',
  ton: 'Ton',
  izleyici: 'İzleyici',
  referans: 'Referans',
};

export type BriefLineKey = 'tur' | 'yayin' | 'plan' | 'amac' | 'sure' | 'platform' | 'ton' | 'izleyici' | 'referans';

/** Satırın değerini yazar. Satır yoksa ve değer doluysa uygun yere ekler; boş değer için yeni satır açmaz. Diğer satırlar bire bir korunur. */
export function setBriefLine(md: string, key: BriefLineKey, value: string): string {
  const rows = parseBrief(md);
  const mevcut = rows.find((r) => r.key === key);
  if (mevcut) return serializeBrief(md, { [mevcut.index]: value });
  if (!value.trim()) return md;
  const lines = md.split('\n');
  const temiz = value.replace(/\r?\n/g, ' ').trimStart();
  const satir = `- ${ETIKET[key]}: ${temiz}`;
  const index = (k: string) => rows.find((r) => r.key === k)?.index;
  let at: number | undefined;
  if (key === 'tur') at = index('amac');
  else if (key === 'yayin') {
    const t = index('tur');
    at = t !== undefined ? t + 1 : index('amac');
  } else if (key === 'plan') {
    const s = index('sure');
    at = s !== undefined ? s + 1 : undefined;
  } else if (key === 'amac') {
    const y = index('yayin');
    const t = index('tur');
    at = y !== undefined ? y + 1 : t !== undefined ? t + 1 : index('sure');
  } else if (key === 'sure') {
    const a = index('amac');
    at = a !== undefined ? a + 1 : index('plan');
  } else if (key === 'platform') {
    const p = index('plan');
    const s = index('sure');
    at = p !== undefined ? p + 1 : s !== undefined ? s + 1 : undefined;
  }
  if (at === undefined) {
    const son = rows.length ? rows[rows.length - 1].index + 1 : undefined;
    at = son ?? lines.reduce((last, l, i) => (l.trim() ? i + 1 : last), 0);
  }
  lines.splice(at, 0, satir);
  return lines.join('\n');
}
