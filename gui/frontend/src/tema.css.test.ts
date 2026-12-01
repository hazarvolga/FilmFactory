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
