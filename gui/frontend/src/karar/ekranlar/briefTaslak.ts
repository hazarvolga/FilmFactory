import { parseBrief, serializeBrief, TEMEL_EK_ANAHTAR } from '../../lib/brief';
import { setBriefLine } from '../../lib/briefTemel';

/** Taslak yanıtında farklı adla gelen alanlar (eski BriefForm ile aynı eşleme). */
const TASLAK_ANAHTARI: Record<string, string> = { yasak: 'yasaklar' };
/** "Senaryodan öner"in dokunabileceği alanlar. */
export const ONERI_ANAHTARLARI = ['ton', 'yasak', 'referans', 'kurgu', 'zorunlu', 'izleyici', 'ses', 'muzik'] as const;
/** Brief'te satırı yoksa eklenebilen öneri alanları. */
const EKLENEBILIR = ['ton', 'izleyici', 'referans'] as const;

export interface OneriCakismasi {
  anahtar: string;
  etiket: string;
  mevcut: string;
  onerilen: string;
}

export interface OneriPlani {
  /** Boş ya da hâlâ "Taslaktan" işaretli alanlara yazılacak değerler (anahtar → değer). */
  doldur: Record<string, string>;
  /** Yönetmenin yazdığı dolu alanlarla çakışan öneriler: açık onay olmadan yazılmaz. */
  cakismalar: OneriCakismasi[];
}

const kisaEtiket = (etiket: string) => etiket.replace(/\s*\(.*\)\s*$/, '');

/** Taslağın dokunabileceği satırlar: bölge ve Temel'in kendi satırları (tür, yayın, plan) hariç. */
function taslakSatirlari(md: string) {
  return parseBrief(md).filter((r) => r.key && r.key !== 'bolge' && !TEMEL_EK_ANAHTAR.has(r.key));
}

/** Brief taslağını uygular: yalnız BOŞ alanlar dolar, dolu alanlara dokunulmaz. Kayıt yapılmaz. */
export function taslakUygula(md: string, alanlar: Record<string, string>): { md: string; anahtarlar: string[] } {
  const degerler: Record<number, string> = {};
  const anahtarlar: string[] = [];
  for (const satir of taslakSatirlari(md)) {
    const deger = (alanlar[TASLAK_ANAHTARI[satir.key] ?? satir.key] ?? '').trim();
    if (!deger || satir.value.trim() || anahtarlar.includes(satir.key)) continue;
    degerler[satir.index] = deger;
    anahtarlar.push(satir.key);
  }
  return { md: anahtarlar.length ? serializeBrief(md, degerler) : md, anahtarlar };
}

/** Senaryodan gelen önerileri sınıflar: boş ya da işaretli alanlar dolar; elle yazılmış alan çakışma olur. */
export function oneriPlani(md: string, alanlar: Record<string, string>, isaretli: ReadonlySet<string>): OneriPlani {
  const doldur: Record<string, string> = {};
  const cakismalar: OneriCakismasi[] = [];
  const satirlar = taslakSatirlari(md);
  for (const anahtar of ONERI_ANAHTARLARI) {
    const deger = (alanlar[anahtar] ?? '').trim();
    if (!deger) continue;
    const satir = satirlar.find((r) => r.key === anahtar);
    if (!satir) {
      if ((EKLENEBILIR as readonly string[]).includes(anahtar)) doldur[anahtar] = deger;
      continue;
    }
    const mevcut = satir.value.trim();
    if (deger === mevcut) continue;
    if (!mevcut || isaretli.has(anahtar)) doldur[anahtar] = deger;
    else cakismalar.push({ anahtar, etiket: kisaEtiket(satir.label), mevcut, onerilen: deger });
  }
  return { doldur, cakismalar };
}

/** Değerleri brief'e yazar: satır varsa yerinde, yoksa (ton, izleyici, referans) yeni satır olarak. */
export function degerleriYaz(md: string, degerler: Record<string, string>): string {
  let sonuc = md;
  for (const [anahtar, deger] of Object.entries(degerler)) {
    const satir = taslakSatirlari(sonuc).find((r) => r.key === anahtar);
    if (satir) sonuc = serializeBrief(sonuc, { [satir.index]: deger });
    else if ((EKLENEBILIR as readonly string[]).includes(anahtar)) {
      sonuc = setBriefLine(sonuc, anahtar as (typeof EKLENEBILIR)[number], deger);
    }
  }
  return sonuc;
}
