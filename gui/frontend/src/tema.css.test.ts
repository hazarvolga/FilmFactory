import { describe, expect, it } from 'vitest';

// vitest css:false: CSS uygulanmaz ve ?raw boş döner; tema.css node fs ile
// metin olarak okunur. Projede @types/node yok, bu yüzden en dar tipler elle verilir.
interface DugumFs {
  existsSync(yol: string): boolean;
  readFileSync(yol: string, kodlama: 'utf8'): string;
}
const FS_MODUL = 'node:fs';
const fs = (await import(/* @vite-ignore */ FS_MODUL)) as DugumFs;
const KOK = (globalThis as unknown as { process: { cwd(): string } }).process.cwd();
const ADAYLAR = [`${KOK}/src/tema.css`, `${KOK}/gui/frontend/src/tema.css`];
const YOL = ADAYLAR.find((a) => fs.existsSync(a)) ?? ADAYLAR[0];
const CSS = fs.readFileSync(YOL, 'utf8');

interface Kural {
  secici: string;
  govde: string;
  medyaIcinde: boolean;
}

function yorumsuz(metin: string): string {
  return metin.replace(/\/\*[\s\S]*?\*\//g, '');
}

/** Basit ayrıştırıcı: üst düzey kurallar ve bir kat @media içindeki kurallar. */
function kurallar(metin: string): Kural[] {
  const sonuc: Kural[] = [];
  const temiz = yorumsuz(metin);
  let i = 0;
  let tampon = '';
  const medya: string[] = [];
  while (i < temiz.length) {
    const c = temiz[i];
    if (c === '{') {
      const secici = tampon.trim();
      tampon = '';
      if (secici.startsWith('@')) {
        medya.push(secici);
        i += 1;
        continue;
      }
      const kapanis = temiz.indexOf('}', i);
      sonuc.push({ secici, govde: temiz.slice(i + 1, kapanis), medyaIcinde: medya.length > 0 });
      i = kapanis + 1;
      continue;
    }
    if (c === '}') {
      medya.pop();
      tampon = '';
      i += 1;
      continue;
    }
    tampon += c;
    i += 1;
  }
  return sonuc;
}

const TUM = kurallar(CSS);
const tekSeciciler = (k: Kural) => k.secici.split(',').map((s) => s.trim()).filter(Boolean);

describe('tema.css çekirdeği', () => {
  it('kural içerir', () => {
    expect(TUM.length).toBeGreaterThan(10);
  });

  it('her seçici .tema-yeni ile başlar', () => {
    const kacak = TUM.flatMap(tekSeciciler).filter((s) => !/^\.tema-yeni(?![\w-])/.test(s));
    expect(kacak).toEqual([]);
  });

  it('.tema-yeni kökünde yarıçap jetonları 0 ve gölge jetonu none', () => {
    const kok = TUM.find((k) => k.secici === '.tema-yeni' && !k.medyaIcinde);
    expect(kok).toBeDefined();
    const g = kok?.govde ?? '';
    expect(g).toMatch(/--radius-sm:\s*0\s*;/);
    expect(g).toMatch(/--radius-md:\s*0\s*;/);
    expect(g).toMatch(/--radius-lg:\s*0\s*;/);
    expect(g).toMatch(/--shadow-elevated:\s*none\s*;/);
    // styles.css'te tanımsız --radius, var(--radius, 8px) yedeğiyle yuvarlak kalıyordu.
    expect(g).toMatch(/(^|[\s;{])--radius:\s*0\s*;/);
  });

  it('istisnalar (nokta, ölçer, renk örneği) yarıçapı sıfırlanan kurallarda yer almaz', () => {
    const duzlestiren = TUM.filter((k) => /border(-[a-z]+)*-radius:\s*0\s*[;}]?/.test(k.govde + ';'));
    expect(duzlestiren.length).toBeGreaterThan(0);
    const yasak =
      /\.dot\b|\.dot-|\.tab-dot|\.dirty-dot|\.ram-meter|\.legend-swatch|\.swatch|data-yuvarlak(?!-yok)|\.cast-progress|\.oto-progress-track|\.oto-progress-fill|\.preview-loading-track|\.akis-cubuk/;
    const ihlal = duzlestiren.flatMap(tekSeciciler).filter((s) => yasak.test(s));
    expect(ihlal).toEqual([]);
  });

  it('!important yalnız azaltılmış hareket bloğunda', () => {
    // Tek ikinci istisna: satır içi stili ezen [data-yuvarlak-yok]/[data-golge-yok].
    const disarida = TUM.filter(
      (k) => k.govde.includes('!important') && !k.medyaIcinde && !/\[data-(yuvarlak|golge)-yok\]/.test(k.secici),
    );
    expect(disarida).toEqual([]);
  });

  it('azaltılmış hareket bloğu geçişleri kapatır', () => {
    expect(CSS).toMatch(/@media\s*\(prefers-reduced-motion:\s*reduce\)/);
    const hareket = TUM.filter((k) => k.medyaIcinde && /transition:\s*none\s*!important/.test(k.govde));
    expect(hareket.length).toBe(1);
    expect(hareket[0].secici).toContain('.tema-yeni *');
  });

  it('odak halkası tanımlı', () => {
    const odak = TUM.find((k) => k.secici === '.tema-yeni :focus-visible');
    expect(odak?.govde).toMatch(/outline:\s*2px solid var\(--amber-bright\)/);
    expect(odak?.govde).toMatch(/outline-offset:\s*1px/);
  });

  it('bulanıklık ve gradyan kalmaz', () => {
    const govdeler = TUM.map((k) => k.govde).join('\n');
    expect(govdeler).not.toMatch(/blur\(/);
    expect(govdeler).not.toMatch(/(?<!repeating-)linear-gradient|radial-gradient/);
  });
});

// ---------- Görev 3: seçili durum göstergeleri ve ortak yapı taşları ----------
const TEMA_SECICILER = new Set(TUM.flatMap(tekSeciciler));
const kurallarIcin = (secici: string) =>
  TUM.filter((k) => !k.medyaIcinde && tekSeciciler(k).includes(`.tema-yeni ${secici}`));

/** styles.css'te seçili/durum göstergesi yalnız box-shadow ile verilenler. */
const GOLGE_GOSTERGE = [
  '.engine-btn.on',
  '.engine-btn.on.kod',
  '.shot-card.selected',
  '.shot-card.take-selected',
  '.shot-card.drop-before',
  '.shot-card.drop-after',
  '.vote.on',
  '.cast-card.st-locked',
  '.nle-clip.is-selected',
  '.nle-clip.is-drop-target',
  '.nle-audio-bar.is-selected',
];

const YAPI_TASLARI = [
  '.btn',
  '.btn-sm',
  '.btn-ghost',
  '.panel',
  '.input-field',
  '.banner-warn',
  '.modal-backdrop',
  '.toast',
  '.infotip-pop',
  '.tab-btn.active::after',
  '.cast-card.st-pending',
  '.cand-card.selected',
  '.nle-clip-id',
  '.nle-clip-dur',
  '.ff-select-popup',
  '.ff-select-option.is-selected',
];

/** Vurgu jetonu ya da styles.css'te zaten kullanılan NLE/kod mavisi. */
const VURGU = /var\(--(amber|sage|ochre|crimson)[\w-]*\)|#38bdf8/;

/** styles.css'te seçili durumu yalnız renkle (zemin/kenarlık/metin) verenler. */
const RENK_YALNIZ = [
  '.sub-tab.on::after',
  '.cand.on',
  '.src-card.on',
  '.mode-option.active',
  '.cleanup-option.active',
  '.cleanup-option.danger.active',
  '.nav-btn.active',
  '.nav-btn[aria-pressed="true"]',
  '.filter-pill.active',
  '.chip.on',
  '.plan-chip.on',
  '.cont-chip.cont-loc.on',
  '.cont-chip.cont-obj.on',
  '.cont-chip.cont-char.on',
  '.approval-warn-chip.active',
];

describe('tema.css seçili durum göstergeleri ve ortak yapı taşları', () => {
  it.each([...GOLGE_GOSTERGE, ...YAPI_TASLARI])('%s .tema-yeni altında tanımlı', (s) => {
    expect(TEMA_SECICILER.has(`.tema-yeni ${s}`)).toBe(true);
  });

  it.each(GOLGE_GOSTERGE)('%s gölgeyi kaldırır, gölge dışı gösterge koyar', (s) => {
    const ilgili = kurallarIcin(s);
    const govde = ilgili.map((k) => k.govde).join(';');
    expect(govde).toMatch(/box-shadow:\s*none/);
    const golgeler = [...govde.matchAll(/box-shadow:\s*([^;]+)/g)].map((m) => m[1].trim());
    expect(golgeler.every((g) => g === 'none')).toBe(true);
    const gostergeler = [
      ...govde.matchAll(/(?:^|;)\s*(outline|border(?:-(?:left|right|bottom))?(?:-color)?)\s*:\s*([^;]+)/g),
    ].map((m) => ({ ozellik: m[1], deger: m[2].trim() }));
    expect(gostergeler.length).toBeGreaterThan(0);
    for (const { ozellik, deger } of gostergeler) {
      expect(deger).not.toMatch(/transparent|none/);
      // currentColor yalnız oy düğmelerinde: her oy kendi vurgu metin rengini taşır.
      const renk = s === '.vote.on' ? /currentColor/ : VURGU;
      expect(deger).toMatch(renk);
      if (ozellik === 'outline' || /^border(-(left|right|bottom))?$/.test(ozellik)) {
        const genislik = Number(/^(\d+(?:\.\d+)?)px/.exec(deger)?.[1] ?? 0);
        expect(genislik).toBeGreaterThanOrEqual(ozellik === 'outline' ? 2 : 3);
      }
    }
  });

  it('hiçbir kural none dışında box-shadow koymaz', () => {
    const golgeler = TUM.flatMap((k) => [...k.govde.matchAll(/box-shadow:\s*([^;]+)/g)].map((m) => m[1].trim()));
    expect(golgeler.filter((g) => g !== 'none')).toEqual([]);
  });

  it('NLE klip etiketleri gölge yerine düz zemin kullanır', () => {
    for (const s of ['.nle-clip-id', '.nle-clip-dur']) {
      const govde = kurallarIcin(s).map((k) => k.govde).join(';');
      expect(govde).toMatch(/text-shadow:\s*none/);
      expect(govde).toMatch(/background:\s*(var\(--bg-[a-z]+\)|#[0-9a-f]{3,6})\s*(;|$)/i);
    }
  });

  it('backdrop-filter yalnız none olabilir', () => {
    const degerler = TUM.flatMap((k) => [...k.govde.matchAll(/backdrop-filter:\s*([^;]+)/g)].map((m) => m[1].trim()));
    expect(degerler.length).toBeGreaterThan(0);
    expect(degerler.filter((d) => d !== 'none')).toEqual([]);
  });

  it('border-radius hiçbir kuralda 0 dışında değildir', () => {
    const degerler = TUM.flatMap((k) => [...k.govde.matchAll(/border(-[a-z]+)*-radius:\s*([^;]+)/g)].map((m) => m[2].trim()));
    // '0 !important' yalnız [data-yuvarlak-yok] kuralında (Görev 6); ayrı testle sınırlıdır.
    expect(degerler.filter((d) => d !== '0' && d !== '0 !important')).toEqual([]);
  });

  it('sekme şeridi 3px düz çizgi', () => {
    const govde = kurallarIcin('.tab-btn.active::after').map((k) => k.govde).join(';');
    expect(govde).toMatch(/height:\s*3px/);
  });

  it('soluk metin jetonu panelde 4.5:1 için açılır', () => {
    const kok = TUM.find((k) => k.secici === '.tema-yeni' && !k.medyaIcinde);
    expect(kok?.govde).toMatch(/--text-muted:\s*#908676\s*;/);
  });

  it('ray görünümü dış seçim çerçevesini kırpmaz', () => {
    const govde = kurallarIcin('.storyboard-grid.is-rail').map((k) => k.govde).join(';');
    expect(govde).toMatch(/padding:\s*2px 4px 2px 2px/);
  });

  it('aday kartı çerçevesi içte çizilir (kaydırma kabında kırpılmaz)', () => {
    const govde = kurallarIcin('.cand-card.selected').map((k) => k.govde).join(';');
    expect(govde).toMatch(/outline-offset:\s*-2px/);
  });

  it.each(RENK_YALNIZ)('%s renk dışı ipucu taşır', (s) => {
    const govde = kurallarIcin(s).map((k) => k.govde).join(';');
    expect(govde).toMatch(
      /border-(left|bottom):\s*3px solid|border-bottom-color:\s*var\(--amber\)|border-left-color:\s*var\(--crimson\)|outline:\s*2px solid|height:\s*3px|font-weight:\s*[67]00/,
    );
    expect(govde).not.toMatch(/box-shadow:(?!\s*none\b)/);
  });
});

// ---------- Görev 4: üst çubuk ve kabuk ----------
describe('tema.css üst çubuk ve kabuk', () => {
  const govde = (s: string) => kurallarIcin(s).map((k) => k.govde).join(';');

  it.each([
    '.topbar',
    '.brand',
    '.brand-mark',
    '.main-nav .nav-btn',
    '.main-nav .nav-btn.active',
    '.telemetry-pill',
    '.film-select',
    '.film-select .ff-select-trigger',
  ])('%s .tema-yeni altında tanımlı', (s) => {
    expect(TEMA_SECICILER.has(`.tema-yeni ${s}`)).toBe(true);
  });

  it('üst çubuk en az 56px, düz, alt kenarlıklı ve sabit yükseklik yok', () => {
    const g = govde('.topbar');
    expect(g).toMatch(/min-height:\s*56px/);
    expect(g).toMatch(/border-bottom:\s*1px solid var\(--border-subtle\)/);
    expect(g).not.toMatch(/(^|;)\s*height:/);
    expect(g).not.toMatch(/box-shadow:(?!\s*none\b)/);
  });

  it('marka işareti düz kare ve gradyansız', () => {
    const g = govde('.brand-mark');
    expect(g).toMatch(/border-radius:\s*0/);
    expect(g).toMatch(/background:\s*var\(--bg-elevated\)/);
  });

  it('aktif gezinme düğmesi saydam olmayan 3px amber alt şeridi taşır', () => {
    const g = govde('.main-nav .nav-btn.active');
    expect(g).toMatch(/border-bottom-color:\s*var\(--amber\)/);
    expect(g).not.toMatch(/border-bottom-color:\s*transparent/);
    expect(govde('.main-nav .nav-btn')).toMatch(/border-bottom:\s*3px solid transparent/);
  });

  it('Ayrıntı düğmesi ana gezinmeyle aynı şerit dilini kullanır, yükseklik kaymaz', () => {
    const taban = govde('.topbar-right .nav-btn');
    expect(taban).toMatch(/border:\s*1px solid transparent/);
    expect(taban).toMatch(/border-bottom:\s*3px solid transparent/);
    const basili = govde('.topbar-right .nav-btn[aria-pressed="true"]');
    expect(basili).toMatch(/border-bottom-color:\s*var\(--amber\)/);
    // Yan/üst kenarlar amber olmaz: basılı kuralda yalnız alt kenar rengi vardır.
    expect(basili).not.toMatch(/(^|;)\s*border(-(top|left|right))?(-color)?\s*:/);
    expect(basili).not.toMatch(/(^|;)\s*border(-bottom)?(-width)?\s*:/);
  });

  it('azaltılmış harekette belirsiz yükleme çubuğu tam genişlik ve soluk', () => {
    const k = TUM.find((x) => x.medyaIcinde && x.secici === '.tema-yeni .preview-loading-bar');
    expect(k?.govde).toMatch(/width:\s*100%/);
    expect(k?.govde).toMatch(/opacity:\s*0?\.5/);
  });

  it('durum etiketleri köşeli, noktayı ve yazıyı korur', () => {
    expect(govde('.telemetry-pill')).toMatch(/border-radius:\s*0/);
    expect(govde('.telemetry-pill')).toMatch(/min-height:/);
  });

  it('film seçici düz ve gölgesiz', () => {
    const g = govde('.film-select .ff-select-trigger');
    expect(g).toMatch(/border-radius:\s*0/);
    expect(g).toMatch(/box-shadow:\s*none/);
  });

  it('yeni bölümde gölge yalnız none, yarıçap yalnız 0', () => {
    const kendi = TUM.filter((k) => tekSeciciler(k).some((s) => /^\.tema-yeni (\.topbar|\.brand|\.main-nav|\.telemetry-pill|\.doctor-btn|\.film-select)/.test(s)));
    const metin = kendi.map((k) => k.govde).join(';');
    const golgeler = [...metin.matchAll(/box-shadow:\s*([^;]+)/g)].map((m) => m[1].trim());
    expect(golgeler.every((g) => g === 'none')).toBe(true);
    const yaricaplar = [...metin.matchAll(/border(-[a-z]+)*-radius:\s*([^;]+)/g)].map((m) => m[2].trim());
    expect(yaricaplar.every((y) => y === '0')).toBe(true);
  });
});

// ---------- Görev 5: Pano, Projeler, Kurulum yerleşimi (sayfa kabuğu) ----------
describe('tema.css sayfa kabuğu yerleşimi', () => {
  const govde = (s: string) => kurallarIcin(s).map((k) => k.govde).join(';');
  const BASLIK = '.page > .view-header';

  it.each([
    '.page',
    BASLIK,
    `${BASLIK} > div:not(.actions-row)`,
    `${BASLIK} > .actions-row`,
    `${BASLIK} .view-title`,
    `${BASLIK} .view-subtitle`,
    '.cards-3',
    '.cards-4',
    '.film-grid',
    '.film-card',
    '.kurulum-tabs',
    '.kurulum-tabs .tab-btn',
    '.kurulum-tabs .tab-btn.active',
    '.kurulum-tabs .tab-btn.active::after',
  ])('%s .tema-yeni altında tanımlı', (s) => {
    expect(TEMA_SECICILER.has(`.tema-yeni ${s}`)).toBe(true);
  });

  it('sayfa genişlik sınırı yeni temada kalkar', () => {
    expect(govde('.page')).toMatch(/max-width:\s*none/);
  });

  it('başlık tek satırda üç sütunlu ızgara, düz alt kenarlık', () => {
    const g = govde(BASLIK);
    expect(g).toMatch(/display:\s*grid/);
    // fit-content: başlık/eylemler tavanında sarar, açıklama en az 20ch kalır (760-1050px taşması).
    expect(g).toMatch(/grid-template-columns:\s*fit-content\(32%\)\s+minmax\(20ch,\s*1fr\)\s+fit-content\(45%\)/);
    expect(govde(`${BASLIK} > .actions-row`)).toMatch(/flex-wrap:\s*wrap/);
    expect(g).toMatch(/border-bottom:\s*1px solid var\(--border-subtle\)/);
    // başlık metin sarmalayıcısı ızgaraya açılır: h1 ve açıklama ayrı sütunlar olur
    expect(govde(`${BASLIK} > div:not(.actions-row)`)).toMatch(/display:\s*contents/);
    expect(govde(`${BASLIK} > .actions-row`)).toMatch(/grid-column:\s*3/);
  });

  it('760px altında başlık alt alta dizilir', () => {
    const temiz = CSS.replace(/\/\*[\s\S]*?\*\//g, '');
    // Tüm 760px blokları toplanır; başlık kuralı herhangi birinde olabilir.
    const bloklar: string[] = [];
    const bas = /@media\s*\(max-width:\s*760px\)\s*\{/g;
    for (let m = bas.exec(temiz); m; m = bas.exec(temiz)) {
      let derinlik = 1;
      let j = m.index + m[0].length;
      while (j < temiz.length && derinlik > 0) {
        if (temiz[j] === '{') derinlik += 1;
        else if (temiz[j] === '}') derinlik -= 1;
        j += 1;
      }
      bloklar.push(temiz.slice(m.index + m[0].length, j - 1));
    }
    expect(bloklar.length).toBeGreaterThan(0);
    expect(bloklar.some((b) => /\.tema-yeni \.page > \.view-header\s*\{[^}]*grid-template-columns:\s*1fr/.test(b))).toBe(true);
    expect(bloklar.some((b) => /\.tema-yeni \.page > \.view-header > \.actions-row\s*\{[^}]*grid-column:\s*auto/.test(b))).toBe(true);
  });

  it('film kartı ve tablo uzun boşluksuz adlarda sayfayı yatay taşırmaz', () => {
    const kart = govde('.film-card');
    expect(kart).toMatch(/min-width:\s*0/);
    expect(kart).toMatch(/overflow-wrap:\s*anywhere/);
    expect(govde('.film-card-title')).toMatch(/min-width:\s*0/);
    const tablo = govde('.film-table-wrap');
    expect(tablo).toMatch(/overflow-x:\s*auto/);
    expect(tablo).toMatch(/max-width:\s*100%/);
    // Yalnız ad ve slug sütunu (1-2) kırılır; sayı/rozet sütunları sıkışmaz.
    expect(govde('.film-table td:nth-child(-n+2)')).toMatch(/overflow-wrap:\s*anywhere/);
    expect(TEMA_SECICILER.has('.tema-yeni .film-table td')).toBe(false);
  });

  it('çalışma alanı görünümlerindeki .view-header etkilenmez (yalnız .page altı)', () => {
    const kacak = [...TEMA_SECICILER].filter((s) => /^\.tema-yeni \.view-header/.test(s));
    expect(kacak).toEqual([]);
  });

  it('kurulum sekmeleri düz şerit: kenarlıksız düğme, etkin sekmede tam genişlik 3px şerit', () => {
    expect(govde('.kurulum-tabs .tab-btn')).toMatch(/border:\s*none/);
    expect(govde('.kurulum-tabs .tab-btn')).toMatch(/background:\s*transparent/);
    const sonra = govde('.kurulum-tabs .tab-btn.active::after');
    expect(sonra).toMatch(/left:\s*0/);
    expect(sonra).toMatch(/right:\s*0/);
    expect(govde('.tab-btn.active::after')).toMatch(/height:\s*3px/);
  });

  it('yeni bölümde gölge yalnız none, yarıçap yalnız 0, dönüşüm yok', () => {
    const kendi = TUM.filter((k) => tekSeciciler(k).some((s) =>
      /^\.tema-yeni (\.page|\.cards-3|\.cards-4|\.film-grid|\.film-card|\.kurulum-tabs)/.test(s)));
    expect(kendi.length).toBeGreaterThan(5);
    const metin = kendi.map((k) => k.govde).join(';');
    const golgeler = [...metin.matchAll(/box-shadow:\s*([^;]+)/g)].map((m) => m[1].trim());
    expect(golgeler.every((g) => g === 'none')).toBe(true);
    const yaricaplar = [...metin.matchAll(/border(-[a-z]+)*-radius:\s*([^;]+)/g)].map((m) => m[2].trim());
    expect(yaricaplar.every((y) => y === '0')).toBe(true);
    const donusum = [...metin.matchAll(/transform:\s*([^;]+)/g)].map((m) => m[1].trim());
    expect(donusum.every((d) => d === 'none')).toBe(true);
  });
});

// ---------- Görev 6: film çalışma alanı çerçevesi ----------
describe('tema.css film çalışma alanı çerçevesi', () => {
  const kendi = TUM.filter((k) => tekSeciciler(k).some((s) => /^\.tema-yeni \[data-(yuvarlak|golge)-yok\]/.test(s)));

  it('bölüm başlığı yorumu var', () => {
    expect(CSS).toMatch(/Film çalışma alanı çerçevesi/);
  });

  it('[data-yuvarlak-yok] .tema-yeni altında yarıçapı sıfırlar (satır içi stili ezmek için !important)', () => {
    expect(TEMA_SECICILER.has('.tema-yeni [data-yuvarlak-yok]')).toBe(true);
    const g = kendi.map((k) => k.govde).join(';');
    expect(g).toMatch(/border-radius:\s*0\s*!important/);
    expect(g).not.toMatch(/box-shadow:(?!\s*none\b)/);
  });

  it('!important yalnız bu işaretli kurallarda (medya dışı)', () => {
    const digerleri = TUM.filter((k) => k.govde.includes('!important') && !k.medyaIcinde && !kendi.includes(k));
    expect(digerleri).toEqual([]);
  });

  it.each(['.film-strip', '.workspace-tabs', '.tab-strip', '.tab-btn', '.rec709-badge', '.pilot-toggle-btn',
    '.autopilot-bar', '.rehber-seridi', '.sticky-head', '.log-console', '.edit-stage'])(
    '%s yeni temada yuvarlak/gölge geri getirmez',
    (s) => {
      const g = kurallarIcin(s).map((k) => k.govde).join(';');
      expect(g).not.toMatch(/box-shadow:(?!\s*none\b)/);
      const yaricaplar = [...g.matchAll(/border(-[a-z]+)*-radius:\s*([^;]+)/g)].map((m) => m[2].trim());
      expect(yaricaplar.every((y) => y === '0')).toBe(true);
    },
  );
});
