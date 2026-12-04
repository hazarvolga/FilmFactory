import { useCallback, useEffect, useRef, useState } from 'react';
import {
  ApiHatasi,
  olayGonder,
  pilotOku,
  type OlayAdi,
  type PilotDurum,
  type PilotYaniti,
} from './api';
import { ekranlariBirlestir } from './ekranlar';

const PILOT_HATA = 'Pilot durumu okunamadı';
const HIZLI_YOKLAMA_MS = 1000;
const YAVAS_YOKLAMA_MS = 5000;

function hataMetni(err: unknown): string {
  if (err instanceof ApiHatasi && err.status >= 400 && err.status < 500 && err.detail) {
    return err.detail;
  }
  return PILOT_HATA;
}

/** Look ve Kimlikler Hikâye'nin sekmeleri olduğundan şerit ve adım ekranları birleştirilmiş hâliyle tutulur. */
function gorunurVeri(yanit: PilotYaniti): PilotYaniti {
  const birlesik = ekranlariBirlestir({ adimlar: yanit.omurga.adimlar, ekranlar: yanit.ekranlar });
  return { ...yanit, ekranlar: birlesik.ekranlar, omurga: { ...yanit.omurga, adimlar: birlesik.adimlar } };
}

export function usePilot(slug: string): {
  veri: PilotYaniti | null;
  hata: string | null;
  gonder: (ad: OlayAdi, veri?: Record<string, unknown>) => Promise<boolean>;
  gonderiliyor: boolean;
  yenile: () => void;
} {
  const [veri, setVeri] = useState<PilotYaniti | null>(null);
  const [hata, setHata] = useState<string | null>(null);
  const [gonderiliyor, setGonderiliyor] = useState(false);

  const gonderiliyorRef = useRef(false);
  const durumRef = useRef<PilotDurum | null>(null);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const aktifRef = useRef(false);
  const nesilRef = useRef(0);

  const zamanlayiciTemizle = useCallback(() => {
    if (timerRef.current !== null) {
      clearTimeout(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  const oku = useCallback(async () => {
    zamanlayiciTemizle();
    const nesil = nesilRef.current;
    try {
      const yanit = await pilotOku(slug);
      if (!aktifRef.current || nesil !== nesilRef.current) return;
      durumRef.current = yanit.pilot.durum;
      setVeri(gorunurVeri(yanit));
      setHata(null);
    } catch (err) {
      if (!aktifRef.current || nesil !== nesilRef.current) return;
      setHata(hataMetni(err));
    } finally {
      if (
        aktifRef.current &&
        nesil === nesilRef.current &&
        document.visibilityState !== 'hidden'
      ) {
        const aralik =
          durumRef.current === 'calisiyor' ? HIZLI_YOKLAMA_MS : YAVAS_YOKLAMA_MS;
        timerRef.current = setTimeout(() => {
          void oku();
        }, aralik);
      }
    }
  }, [slug, zamanlayiciTemizle]);

  useEffect(() => {
    aktifRef.current = true;
    nesilRef.current += 1;
    durumRef.current = null;

    void oku();

    const gorunurlukDegisti = () => {
      if (document.visibilityState === 'hidden') {
        zamanlayiciTemizle();
      } else {
        void oku();
      }
    };
    document.addEventListener('visibilitychange', gorunurlukDegisti);

    return () => {
      aktifRef.current = false;
      zamanlayiciTemizle();
      document.removeEventListener('visibilitychange', gorunurlukDegisti);
    };
  }, [oku, zamanlayiciTemizle]);

  const gonder = useCallback(
    async (ad: OlayAdi, ekVeri?: Record<string, unknown>) => {
      if (gonderiliyorRef.current) return false;
      gonderiliyorRef.current = true;
      setGonderiliyor(true);
      zamanlayiciTemizle();
      const nesil = nesilRef.current;
      try {
        const yanit = await olayGonder(slug, ad, ekVeri);
        if (!aktifRef.current || nesil !== nesilRef.current) return false;
        durumRef.current = yanit.pilot.durum;
        setVeri(gorunurVeri(yanit));
        setHata(null);
        return true;
      } catch (err) {
        if (!aktifRef.current || nesil !== nesilRef.current) return false;
        setHata(hataMetni(err));
        return false;
      } finally {
        gonderiliyorRef.current = false;
        if (aktifRef.current && nesil === nesilRef.current) {
          setGonderiliyor(false);
          if (document.visibilityState !== 'hidden') {
            const aralik =
              durumRef.current === 'calisiyor'
                ? HIZLI_YOKLAMA_MS
                : YAVAS_YOKLAMA_MS;
            timerRef.current = setTimeout(() => {
              void oku();
            }, aralik);
          }
        }
      }
    },
    [slug, oku, zamanlayiciTemizle],
  );

  const yenile = useCallback(() => {
    void oku();
  }, [oku]);

  return { veri, hata, gonder, gonderiliyor, yenile };
}
