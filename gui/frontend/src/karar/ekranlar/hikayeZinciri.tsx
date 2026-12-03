import { useEffect, useRef, useState, type JSX } from 'react';
import type { KimlikApi } from './KimliklerEkrani';
import type { LookApi } from './LookEkrani';

export type HikayeSekme =
  | 'anlatim' | 'sinopsis' | 'senaryo' | 'sekanslar'
  | 'karakterler' | 'mekanlar' | 'nesneler' | 'isik'
  | 'look-profil' | 'look-kamera' | 'look-lens' | 'look-isik' | 'look-yasak' | 'look-kurallar';

export type Halka =
  | 'anlatim' | 'baslangic' | 'sinopsis' | 'sinopsis_onay' | 'sahneler' | 'senaryo' | 'sekanslar'
  | 'kimlikler' | 'kimlik_kayit' | 'look' | 'look_kayit';

export type HalkaDurum = 'calisiyor' | 'sizde' | 'tamam' | 'atlandi' | 'hata';

/** Zincirin sırası: her halka bir öncekinin sonucunu girdi alır. "Sizde" halkalarında karar ve kayıt yönetmenindir. */
export const HALKALAR: ReadonlyArray<{ id: Halka; ad: string; sekme: HikayeSekme }> = [
  { id: 'anlatim', ad: 'Anlatım', sekme: 'anlatim' },
  { id: 'baslangic', ad: 'Başlangıç alanları', sekme: 'anlatim' },
  { id: 'sinopsis', ad: 'Sinopsis', sekme: 'sinopsis' },
  { id: 'sinopsis_onay', ad: 'Sinopsis onayı', sekme: 'sinopsis' },
  { id: 'sahneler', ad: 'Sahne listesi', sekme: 'senaryo' },
  { id: 'senaryo', ad: 'Senaryo (1. geçiş)', sekme: 'senaryo' },
  { id: 'sekanslar', ad: 'Sekanslar', sekme: 'sekanslar' },
  { id: 'kimlikler', ad: 'Karakter, mekân, nesne, ışık önerisi', sekme: 'karakterler' },
  { id: 'kimlik_kayit', ad: 'Kimlikleri kaydet', sekme: 'karakterler' },
  { id: 'look', ad: 'Look önerisi', sekme: 'look-profil' },
  { id: 'look_kayit', ad: 'Look DNA kaydet', sekme: 'look-profil' },
];

const DURUM_ETIKET: Record<HalkaDurum, string> = {
  calisiyor: 'çalışıyor', sizde: 'sizde', tamam: 'tamam', atlandi: 'atlandı', hata: 'hata',
};

/** Zincirin her adımda en güncel hâliyle okuduğu Hikâye durumu ve işlemleri. */
export interface ZincirOrtami {
  anlatimVar: boolean;
  anlatimKirli: boolean;
  anlatimKaydet: () => Promise<boolean>;
  /** Anlatımdan Başlangıç'ın YALNIZ boş alanlarını doldurup brief'i kaydeder; dolu alanlar ve bölge/lisans korunur. */
  baslangicDoldur: () => Promise<{ ok: boolean; adet: number; hata?: string }>;
  digerKirli: boolean;
  dogrudan: boolean;
  sinopsisDurum: string;
  sinopsisUret: () => Promise<boolean>;
  sahneSayisi: number;
  sahneleriUret: () => Promise<boolean>;
  senaryoEksik: boolean;
  senaryoUret: () => Promise<boolean>;
  kimlik: KimlikApi | null;
  kimlikKirli: boolean;
  look: LookApi | null;
  lookKayitSayaci: number;
  sekmeAc: (sekme: HikayeSekme) => void;
}

type Bekleyen = { kosul: () => boolean; coz: (ok: boolean) => void };
type AdimSonucu = HalkaDurum | { hata: string };

export function useHikayeZinciri(ortam: ZincirOrtami) {
  const ref = useRef(ortam);
  ref.current = ortam;
  const [durumlar, setDurumlar] = useState<Partial<Record<Halka, HalkaDurum>>>({});
  const [aktif, setAktif] = useState(false);
  const [mesaj, setMesaj] = useState<string | null>(null);
  const bekleyenler = useRef<Bekleyen[]>([]);
  const iptal = useRef(false);
  const tamamlanan = useRef(new Set<Halka>());

  // Her çizimden sonra bekleyen koşullar yeniden denenir (sinopsis onayı, kimlik ve Look kaydı yönetmenden gelir).
  useEffect(() => {
    bekleyenler.current = bekleyenler.current.filter((b) => {
      if (!b.kosul()) return true;
      b.coz(true);
      return false;
    });
  });

  const bekle = (kosul: () => boolean) =>
    kosul() ? Promise.resolve(true) : new Promise<boolean>((coz) => bekleyenler.current.push({ kosul, coz }));
  /** Bir işlemden sonra Hikâye yeniden çizilene kadar bekler: sonraki halka güncel durumu okusun. */
  const ciz = () => new Promise<boolean>((coz) => bekleyenler.current.push({ kosul: () => true, coz }));
  /** İşlemi çalıştırır, başarılıysa yeni durum ekrana yansıyana kadar bekler. */
  const isle = async (islem: () => Promise<boolean>, yansidi: () => boolean, hata: string): Promise<AdimSonucu> => {
    if (!(await islem())) return { hata };
    await ciz();
    return (await bekle(yansidi)) ? 'tamam' : { hata: 'durduruldu' };
  };

  const durdur = () => {
    iptal.current = true;
    bekleyenler.current.forEach((b) => b.coz(false));
    bekleyenler.current = [];
    setDurumlar((d) => Object.fromEntries(Object.entries(d).filter(([, v]) => v !== 'calisiyor' && v !== 'sizde')));
    setAktif(false);
    setMesaj('Zincir durduruldu. Kaldığı yerden sürdürebilirsiniz.');
  };

  const sizde = async (metin: string, kosul: () => boolean): Promise<AdimSonucu> => {
    if (kosul()) return 'tamam';
    setMesaj(metin);
    return (await bekle(kosul)) ? 'tamam' : { hata: 'durduruldu' };
  };

  const ADIMLAR: Record<Halka, () => Promise<AdimSonucu>> = {
    anlatim: async () => {
      const o = ref.current;
      if (o.anlatimKirli) return isle(o.anlatimKaydet, () => !ref.current.anlatimKirli, 'Anlatım kaydedilemedi.');
      return o.anlatimVar ? 'tamam' : { hata: 'Önce Anlatım alanına filminizi yazın.' };
    },
    baslangic: async () => {
      const r = await ref.current.baslangicDoldur();
      if (!r.ok) return { hata: r.hata ?? 'Başlangıç alanları doldurulamadı.' };
      setMesaj(r.adet
        ? `Başlangıç'ta ${r.adet} boş alan anlatımdan dolduruldu ve kaydedildi; dolu alanlara dokunulmadı.`
        : "Başlangıç'ta doldurulacak boş alan yoktu.");
      return 'tamam';
    },
    sinopsis: async () => {
      const o = ref.current;
      if (o.dogrudan) return 'atlandi';
      if (o.sinopsisDurum !== 'yok') return 'tamam';
      return isle(o.sinopsisUret, () => ref.current.sinopsisDurum !== 'yok', 'Sinopsis üretilemedi.');
    },
    sinopsis_onay: async () => (ref.current.dogrudan ? 'atlandi' : sizde(
      'Sinopsisi okuyun; uygunsa onaylayın; not eklemek isteğe bağlıdır. Zincir onayınızla kendiliğinden sürer.',
      () => ref.current.sinopsisDurum === 'onayli',
    )),
    sahneler: async () => {
      const o = ref.current;
      if (o.sahneSayisi > 0) return 'tamam';
      if (o.dogrudan) {
        return sizde('Anlatımınız plan ve sahne olarak aktarılıyor: önizleyip "Plan ve sahneleri aktar" deyin.',
          () => ref.current.sahneSayisi > 0);
      }
      return isle(o.sahneleriUret, () => ref.current.sahneSayisi > 0, 'Sahne listesi üretilemedi.');
    },
    senaryo: async () => {
      const o = ref.current;
      if (!o.senaryoEksik) return 'tamam';
      return isle(o.senaryoUret, () => !ref.current.senaryoEksik, 'Senaryo ayrıntıları üretilemedi.');
    },
    sekanslar: async () => 'tamam',
    kimlikler: async () => {
      if (!(await bekle(() => ref.current.kimlik !== null))) return { hata: 'durduruldu' };
      const r = await ref.current.kimlik!.oneriIste();
      if (!r.ok) return { hata: r.hata ?? 'Kimlik önerisi hazırlanamadı.' };
      // Eklenen öneriler kaydedilmemiş değişiklik olarak görünene kadar bekle; sonraki halka onları kaydetmenizi ister.
      if (r.adet > 0 && !(await bekle(() => ref.current.kimlikKirli))) return { hata: 'durduruldu' };
      return 'tamam';
    },
    kimlik_kayit: async () => sizde(
      'Önerilen kimlikler dört sekmeye eklendi ("Taslaktan"). Kontrol edip "Kimlikleri kaydet" deyin; Look önerisi kayıtlı kimliklerden beslenir.',
      () => !ref.current.kimlikKirli,
    ),
    look: async () => {
      if (!(await bekle(() => ref.current.look !== null))) return { hata: 'durduruldu' };
      const r = await ref.current.look!.oneriIste();
      if (r.atlandi) {
        tamamlanan.current.add('look_kayit');
        setDurumlar((d) => ({ ...d, look_kayit: 'atlandi' }));
        return 'atlandi';
      }
      return r.ok ? 'tamam' : { hata: r.hata ?? 'Look önerisi hazırlanamadı.' };
    },
    look_kayit: async () => {
      const baslangic = ref.current.lookKayitSayaci;
      return sizde(
        'Look önerileri dört Look sekmesine dağıtıldı. Kontrol edip "Look DNA kaydet" deyin.',
        () => ref.current.lookKayitSayaci > baslangic,
      );
    },
  };

  const baslat = async () => {
    if (aktif) return;
    if (ref.current.digerKirli) {
      setMesaj('Önce sinopsis ve senaryodaki kaydedilmemiş değişiklikleri kaydedin.');
      return;
    }
    iptal.current = false;
    setAktif(true);
    setMesaj(null);
    for (const halka of HALKALAR) {
      if (iptal.current) return;
      if (tamamlanan.current.has(halka.id)) continue;
      setDurumlar((d) => ({ ...d, [halka.id]: 'calisiyor' }));
      ref.current.sekmeAc(halka.sekme);
      const bekleyen = halka.id === 'sinopsis_onay' || halka.id === 'kimlik_kayit' || halka.id === 'look_kayit';
      if (bekleyen) setDurumlar((d) => ({ ...d, [halka.id]: 'sizde' }));
      const sonuc = await ADIMLAR[halka.id]();
      if (iptal.current) return;
      if (typeof sonuc !== 'string') {
        setDurumlar((d) => ({ ...d, [halka.id]: 'hata' }));
        setMesaj(`${halka.ad}: ${sonuc.hata}`);
        setAktif(false);
        return;
      }
      tamamlanan.current.add(halka.id);
      setDurumlar((d) => ({ ...d, [halka.id]: sonuc }));
    }
    setAktif(false);
    setMesaj('Zincir tamamlandı: Anlatımdan Look DNA’ya kadar her halka sırayla dolduruldu.');
  };

  const sifirla = () => {
    if (aktif) return;
    tamamlanan.current = new Set();
    setDurumlar({});
    setMesaj(null);
  };

  return { durumlar, aktif, mesaj, baslat, durdur, sifirla };
}

export function ZincirSeridi({ zincir }: { zincir: ReturnType<typeof useHikayeZinciri> }): JSX.Element | null {
  const { durumlar, aktif, mesaj, baslat, durdur, sifirla } = zincir;
  if (!aktif && !mesaj && Object.keys(durumlar).length === 0) return null;
  const hata = Object.values(durumlar).includes('hata');
  return (
    <div className="card calisma-form" aria-label="Öneri zinciri">
      <ol className="row" aria-label="Zincir halkaları">
        {HALKALAR.map((h) => {
          const d = durumlar[h.id];
          return (
            <li key={h.id} className={`chip${d === 'tamam' || d === 'atlandi' ? ' ok' : d === 'hata' ? ' bad' : ''}`}
              data-durum={d ?? 'bekliyor'}>
              {h.ad}{d ? ` · ${DURUM_ETIKET[d]}` : ''}
            </li>
          );
        })}
      </ol>
      {mesaj && <p role="status">{mesaj}</p>}
      <div className="row">
        {aktif && <button type="button" className="btn small" onClick={durdur}>Zinciri durdur</button>}
        {!aktif && (hata || Object.keys(durumlar).length > 0) && !Object.values(durumlar).every((d) => d === 'tamam' || d === 'atlandi') && (
          <button type="button" className="btn small main" onClick={() => void baslat()}>Buradan devam et</button>
        )}
        {!aktif && <button type="button" className="btn small ghost" onClick={sifirla}>Zinciri temizle</button>}
      </div>
    </div>
  );
}
