import { useCallback, useEffect, useLayoutEffect, useRef } from 'react';
import { filmYazimiDuyur, yazimDinle } from '../../../api';

/** Ardışık yazımlar (anlatım otomatik kaydı, "Yeniden çek"in N PATCH'i) tek okumada birleşir. */
export const UD_BEKLEME_MS = 400;

/** Ham `fetch` ile yükleme yapan adım (DailiesView take yükleme, TakeSplitTools take bölme). */
const HAM_YUKLEMELI_ADIM = 'dailies';

/**
 * `uretim-durum`un yazımdan sonra tazelenmesi. Bu filme yapılan her yazım (`apiFetch`) 400 ms bekleyip tek okuma
 * yapar (sonda; unmount'ta iptal). `hemen()` bekleyen okumayı iptal edip hemen okur (yazımın sahibi sonucu bekliyorsa:
 * müzik modu, kilit kapısı): böylece bir tıklama tek okuma yapar. Dailies'ten çıkışta (ham `fetch` yüklemeleri
 * dinleyiciden geçmez, ekranlara dokunulmaz) yazım elle duyurulur: kolon önbelleği bayatlar ve okuma planlanır.
 */
export function useUdTazeleme(slug: string, udYenile: () => Promise<void>, adimId: string | null): () => Promise<void> {
  const zaman = useRef<ReturnType<typeof setTimeout> | null>(null);
  const iptal = useCallback(() => {
    if (zaman.current !== null) clearTimeout(zaman.current);
    zaman.current = null;
  }, []);

  useEffect(() => {
    const birak = yazimDinle((s) => {
      if (s !== slug) return;
      iptal();
      zaman.current = setTimeout(() => { zaman.current = null; void udYenile(); }, UD_BEKLEME_MS);
    });
    return () => { birak(); iptal(); };
  }, [slug, udYenile, iptal]);

  // Layout efekti: yeni adımın kolonları kendi okumasını (pasif efekt) bayatlamadan SONRA yapar.
  const onceki = useRef<string | null>(adimId);
  useLayoutEffect(() => {
    const cikti = onceki.current === HAM_YUKLEMELI_ADIM && adimId !== HAM_YUKLEMELI_ADIM;
    onceki.current = adimId;
    if (cikti) filmYazimiDuyur(slug);
  }, [adimId, slug]);

  return useCallback(async () => { iptal(); await udYenile(); }, [iptal, udYenile]);
}
