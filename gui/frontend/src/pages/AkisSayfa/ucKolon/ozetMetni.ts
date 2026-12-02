import { SAYFA_DURUM_ETIKETLERI } from '../../../lib/akisSayfa';
import type { KolonSatiri } from './kolonTipleri';

const AYRAC = ' · ';
const GOSTERILEN = 3;

const ayni = (a: string, b: string) => a.toLocaleLowerCase('tr') === b.toLocaleLowerCase('tr');
const ileBaslar = (metin: string, onek: string) => metin.toLocaleLowerCase('tr').startsWith(onek.toLocaleLowerCase('tr'));
/** "4 Süreklilik için" / "Senaryo" → kolonun konu adı ("Süreklilik" adımı satırların adıyla karşılaştırılır). */
const konuAdi = (konu: string) => konu.replace(/^\d+\s+/, '').replace(/\s+için$/, '');

/** Bir satırın daraltılmış metni: durum önekli değerde (adım satırı) önek, özet varsa düşer; ad tekrarlanmaz. */
function satirMetni(s: KolonSatiri, konu: string): string {
  if (s.ozet) return s.ozet;
  if (!s.deger) return s.etiket;
  const [ilk, ...geri] = s.deger.split(AYRAC);
  const durumlu = SAYFA_DURUM_ETIKETLERI.has(ilk);
  const govde = durumlu && geri.length > 0 ? geri.join(AYRAC) : s.deger;
  if (ileBaslar(govde, s.etiket) || ayni(s.etiket, konuAdi(konu))) return govde;
  return durumlu && geri.length > 0 ? `${s.etiket}: ${govde}` : `${s.etiket} ${govde}`;
}

/**
 * Yan kolonun daraltılmış özeti (başlık satırında): ilk üç satır, fazlası "+n"; satır yoksa null.
 * Tekrar ayıklanır: başlığın kendi adı, aynı adın iki kez yazılması ve özeti olan satırda durum sözcüğü.
 */
export function ozetMetni(satirlar: ReadonlyArray<KolonSatiri>, konu: string): string | null {
  if (satirlar.length === 0) return null;
  const parcalar = satirlar.slice(0, GOSTERILEN).map((s) => satirMetni(s, konu));
  const fazla = satirlar.length - GOSTERILEN;
  return [...parcalar, ...(fazla > 0 ? [`+${fazla}`] : [])].join(AYRAC);
}
