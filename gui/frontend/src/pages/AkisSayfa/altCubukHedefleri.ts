import type { AkisSayfa, SayfaAdim } from '../../lib/akisSayfa';
import type { BirlesikAdim } from './adimModeli';

interface AdimRef { id: string; ad: string }

export interface AltCubukHedefleri {
  onceki: BirlesikAdim | null;
  sonraki: BirlesikAdim | null;
  /** Hazırlık `simdi`si (listede varsa). */
  simdi: SayfaAdim | null;
  /** Geri dönülecek adım: hazırlıkta `simdi`, rehber bitmişse ilk "sıradaki" üretim adımı; seçiliyse null. */
  donus: (AdimRef & { sirada: boolean }) | null;
  /** Rehber bitince ana eylem (eski sunucu `sonraki_ekran` göndermeyebilir: yoksa null). */
  ana: (AdimRef & { etiket: string }) | null;
}

/** Alt çubuğun ve üç kolon alt eyleminin hedefleri: saf, sayfa verisinden ve seçili sıradan. */
export function altCubukHedefleri(adimlar: ReadonlyArray<BirlesikAdim>, veri: AkisSayfa, sira: number): AltCubukHedefleri {
  const adim = adimlar[sira];
  const simdi = veri.adimlar.find((a) => a.id === veri.simdi) ?? null;
  const donusHedef = simdi ?? adimlar.find((a) => a.uretim?.durum === 'siradaki') ?? null;
  const donus = donusHedef && donusHedef.id !== adim?.id ? { id: donusHedef.id, ad: donusHedef.ad, sirada: simdi === null } : null;
  const se = veri.sonraki_ekran;
  const anaId = se && typeof se.sekme === 'string' ? `uretim:${se.sekme}` : null;
  const ana = anaId && veri.simdi === null && adimlar.some((a) => a.id === anaId) ? { id: anaId, ad: se?.ad ?? '', etiket: se?.ad ?? '' } : null;
  return { onceki: adimlar[sira - 1] ?? null, sonraki: adimlar[sira + 1] ?? null, simdi, donus, ana };
}
