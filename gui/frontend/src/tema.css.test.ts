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
      /\.dot\b|\.dot-|\.tab-dot|\.dirty-dot|\.ram-meter|\.legend-swatch|\.swatch|data-yuvarlak|\.cast-progress|\.oto-progress-track|\.oto-progress-fill|\.preview-loading-track|\.akis-cubuk/;
    const ihlal = duzlestiren.flatMap(tekSeciciler).filter((s) => yasak.test(s));
    expect(ihlal).toEqual([]);
  });

  it('!important yalnız azaltılmış hareket bloğunda', () => {
    const disarida = TUM.filter((k) => k.govde.includes('!important') && !k.medyaIcinde);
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
  '.proj-btn.active',
  '.seg-btn.on',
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
  '.btn-primary',
  '.btn-sm',
  '.btn-ghost',
  '.panel',
  '.input-field',
  '.banner-warn',
  '.modal',
  '.modal-backdrop',
  '.toast',
  '.infotip-pop',
  '.seg',
  '.tab-btn.active::after',
  '.cast-card.st-pending',
  '.cand-card.selected',
  '.nle-clip-id',
  '.nle-clip-dur',
  '.ff-select-popup',
  '.ff-select-option.is-selected',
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
    expect(govde).toMatch(/outline:\s*2px solid|border(-(left|right|bottom))?(-color)?:/);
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
    expect(degerler.filter((d) => d !== '0')).toEqual([]);
  });

  it('sekme şeridi 3px düz çizgi', () => {
    const govde = kurallarIcin('.tab-btn.active::after').map((k) => k.govde).join(';');
    expect(govde).toMatch(/height:\s*3px/);
  });

  it('soluk metin jetonu panelde 4.5:1 için açılır', () => {
    const kok = TUM.find((k) => k.secici === '.tema-yeni' && !k.medyaIcinde);
    expect(kok?.govde).toMatch(/--text-muted:\s*#908676\s*;/);
  });
});
