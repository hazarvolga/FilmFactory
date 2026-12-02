export type Dna = Record<string, unknown>;

export interface LookDnaState {
  dna: Dna;
  var: boolean;
  kilitli: boolean;
  uyarilar: string[];
  sablon: Dna;
}

export interface DnaField { group: string; key: string; label: string; placeholder: string }

export const DNA_FIELDS: DnaField[] = [
  { group: 'yonetmen_dili', key: 'kamera_mizaci', label: 'Kamera mizacı', placeholder: 'örn. sabit, nefes alan el kamerası' },
  { group: 'yonetmen_dili', key: 'kurgu_ritmi', label: 'Kurgu ritmi', placeholder: 'örn. yavaş, uzun planlar' },
  { group: 'yonetmen_dili', key: 'alan_derinligi', label: 'Alan derinliği', placeholder: 'örn. sığ, arka plan yumuşak' },
  { group: 'dp_lens_kilidi', key: 'en_boy_orani', label: 'En-boy oranı', placeholder: '2.39:1' },
  { group: 'dp_lens_kilidi', key: 'kamera_hareket_siniri', label: 'Kamera hareket sınırı', placeholder: 'örn. yalnız yavaş itme' },
  { group: 'dp_lens_kilidi', key: 'renk_notrlugu', label: 'Renk nötrlüğü', placeholder: 'örn. nötr, LUT yok' },
  { group: 'isik_profili', key: 'ana_yon', label: 'Işığın ana yönü', placeholder: 'örn. soldan yan ışık' },
  { group: 'isik_profili', key: 'kontrast_duzeyi', label: 'Kontrast', placeholder: 'örn. orta-yüksek' },
  { group: 'isik_profili', key: 'sicaklik_tanim', label: 'Renk sıcaklığı', placeholder: 'örn. soğuk gölge, sıcak vurgu' },
  { group: 'isik_profili', key: 'golge_sertligi', label: 'Gölge sertliği', placeholder: 'örn. yumuşak' },
];

export interface GorselProfil {
  id: string;
  ad: string;
  ozet: string;
  alanlar: Record<string, string>;
}

/** İsim yasağına uygun gözlenebilir görsel anlatı profilleri (`yonetmen_dili.referans_etiket`). */
export const GORSEL_PROFILLER: ReadonlyArray<GorselProfil> = [
  {
    id: 'barok_chiaroscuro',
    ad: 'Barok Chiaroscuro',
    ozet: 'Tek kaynaklı yan ışık, derin gölgeler, yüksek kontrast ve nefes alan ağırlıklı kamera.',
    alanlar: {
      kamera_mizaci: 'ağırbaşlı, hafif nefes alan el kamerası',
      kurgu_ritmi: 'gerilimli, sabırlı ve vurgulu',
      alan_derinligi: 'sığ, arka plan karanlıkta yumuşak',
      kamera_hareket_siniri: 'yalnız yavaş itme ve kontrollü takip',
      renk_notrlugu: 'nötr, LUT yok',
      ana_yon: 'tek kaynaklı keskin yan ışık',
      kontrast_duzeyi: 'yüksek, derin siyahlar',
      sicaklik_tanim: 'soğuk gölge, sıcak mum/fener vurgusu',
      golge_sertligi: 'orta-sert, belirgin geçiş',
    },
  },
  {
    id: 'siirsel_uzun_plan',
    ad: 'Şiirsel Uzun Plan',
    ozet: 'Yavaş süzülen kamera, uzun kesintisiz planlar, doğal yumuşak ışık ve sakin ritim.',
    alanlar: {
      kamera_mizaci: 'yavaş süzülen, dingin ve gözlemci',
      kurgu_ritmi: 'yavaş, uzun nefesli planlar',
      alan_derinligi: 'orta-derin, mekânla bütünleşik',
      kamera_hareket_siniri: 'çok yavaş yatay kaydırma veya sabit',
      renk_notrlugu: 'nötr, doğal film dokusu',
      ana_yon: 'pencere veya gökyüzünden dağınık doğal ışık',
      kontrast_duzeyi: 'düşük-orta, yumuşak tonlar',
      sicaklik_tanim: 'doğal serin gün ışığı',
      golge_sertligi: 'yumuşak, yayılmış',
    },
  },
  {
    id: 'dogal_el_kamerasi',
    ad: 'Doğal El Kamerası',
    ozet: 'Omuzda yakın takip, sığ alan derinliği, pratik ortam ışığı ve samimi yakınlık.',
    alanlar: {
      kamera_mizaci: 'yakın, samimi omuz kamerası',
      kurgu_ritmi: 'doğal diyalog ve duygu akışı',
      alan_derinligi: 'sığ, karakter odaklı',
      kamera_hareket_siniri: 'karakterle birlikte organik takip',
      renk_notrlugu: 'nötr, LUT yok',
      ana_yon: 'ortamdaki pratik ışık kaynakları',
      kontrast_duzeyi: 'orta, gerçekçi dinamik aralık',
      sicaklik_tanim: 'mekâna bağlı doğal sıcaklık',
      golge_sertligi: 'yumuşak',
    },
  },
  {
    id: 'simetrik_mimari',
    ad: 'Simetrik Mimari Kadraj',
    ozet: 'Sabit veya raylı merkezi eksen, derin odak, geometrik düzen ve dengeli kontrast.',
    alanlar: {
      kamera_mizaci: 'kesin, sabit tripod veya raylı eksen',
      kurgu_ritmi: 'ölçülü, ritmik ve keskin',
      alan_derinligi: 'derin, ön ve arka plan net',
      kamera_hareket_siniri: 'yalnız düz eksenli itme/çekme veya sabit',
      renk_notrlugu: 'nötr, temiz palet',
      ana_yon: 'dengeli üst ve yan dolgu ışık',
      kontrast_duzeyi: 'orta, temiz gölge ayrımı',
      sicaklik_tanim: 'kontrollü nötr denge',
      golge_sertligi: 'orta',
    },
  },
  {
    id: 'yuksek_kinetik',
    ad: 'Yüksek Kinetik Takip',
    ozet: 'Dinamik kamera takibi, keskin hareket aksı, enerjik kurgu ve vurucu kontrast.',
    alanlar: {
      kamera_mizaci: 'hızlı, dinamik takip kamerası',
      kurgu_ritmi: 'hızlı, hareket eksenli kesmeler',
      alan_derinligi: 'orta, hareket okunabilir',
      kamera_hareket_siniri: 'hızlı dolly, whip-pan ve takip serbest',
      renk_notrlugu: 'nötr, yüksek netlik',
      ana_yon: 'güçlü yan ve arka kontur ışığı',
      kontrast_duzeyi: 'yüksek, vurucu',
      sicaklik_tanim: 'serin gölge, canlı vurgu',
      golge_sertligi: 'sert',
    },
  },
  {
    id: 'belgesel_gozlemci',
    ad: 'Belgesel Gözlemci',
    ozet: 'Müdahalesiz gözlemci kamera, tamamen doğal ışık ve gerçekçi nötr renkler.',
    alanlar: {
      kamera_mizaci: 'müdahalesiz, doğal gözlemci',
      kurgu_ritmi: 'olay akışına uyumlu dengeli',
      alan_derinligi: 'orta-derin, çevreyi gösteren',
      kamera_hareket_siniri: 'doğal elde tutuş, yapay hareket yok',
      renk_notrlugu: 'tam nötr, renklendirmesiz',
      ana_yon: 'mevcut doğal ortam ışığı',
      kontrast_duzeyi: 'doğal orta',
      sicaklik_tanim: 'gerçekçi gün/mekân ışığı',
      golge_sertligi: 'doğal yumuşak',
    },
  },
];

export function profilBul(id: string | null | undefined): GorselProfil | null {
  if (!id) return null;
  return GORSEL_PROFILLER.find((p) => p.id === id) ?? null;
}

export function readProfilId(dna: Dna): string {
  const g = dna.yonetmen_dili;
  const v = g && typeof g === 'object' ? (g as Dna).referans_etiket : '';
  return typeof v === 'string' && profilBul(v) ? v : '';
}

/** Seçilen profili `referans_etiket`e yazar; yalnızca boş Look DNA alanlarını ön-doldurur (dolu alanlara dokunmaz). */
export function applyProfil(dna: Dna, profilId: string): Dna {
  const yd = dna.yonetmen_dili && typeof dna.yonetmen_dili === 'object' ? (dna.yonetmen_dili as Dna) : {};
  const p = profilBul(profilId);
  let next: Dna = { ...dna, yonetmen_dili: { ...yd, referans_etiket: p ? p.id : 'gozlenebilir_nitelik_bazli' } };
  if (!p) return next;
  for (const f of DNA_FIELDS) {
    const val = p.alanlar[f.key];
    if (val && !readField(next, f).trim()) {
      next = writeField(next, f, val);
    }
  }
  return next;
}

export function readField(dna: Dna, f: DnaField): string {
  const g = dna[f.group];
  const v = g && typeof g === 'object' ? (g as Dna)[f.key] : '';
  return typeof v === 'string' ? v : '';
}

/** Değişmez: yeni bir DNA nesnesi döndürür, girdiyi değiştirmez. */
export function writeField(dna: Dna, f: DnaField, value: string): Dna {
  const g = dna[f.group] && typeof dna[f.group] === 'object' ? (dna[f.group] as Dna) : {};
  return { ...dna, [f.group]: { ...g, [f.key]: value } };
}
