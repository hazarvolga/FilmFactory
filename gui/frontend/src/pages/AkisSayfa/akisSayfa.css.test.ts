import { describe, expect, it } from 'vitest';

// vitest css:false: CSS ?raw ile boş döner; dosya node fs ile metin olarak okunur (tema.css.test.ts gibi).
interface DugumFs {
  existsSync(yol: string): boolean;
  readFileSync(yol: string, kodlama: 'utf8'): string;
}
const FS_MODUL = 'node:fs';
const fs = (await import(/* @vite-ignore */ FS_MODUL)) as DugumFs;
const KOK = (globalThis as unknown as { process: { cwd(): string } }).process.cwd();
const ADAYLAR = [`${KOK}/src/pages/AkisSayfa/akisSayfa.css`, `${KOK}/gui/frontend/src/pages/AkisSayfa/akisSayfa.css`];
const YOL = ADAYLAR.find((a) => fs.existsSync(a)) ?? ADAYLAR[0];
const CSS = fs.readFileSync(YOL, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
const SECICILER = [...CSS.matchAll(/([^{}]+)\{/g)].flatMap((m) => m[1].split(',').map((s) => s.trim()));

describe('akisSayfa.css gömülü araçlara sızmaz', () => {
  it('köşe sıfırlaması çıplak ".akis-sayfa *" ile yapılmaz', () => {
    expect(SECICILER.filter((s) => /^\.akis-sayfa\s+\*(?![\w-])/.test(s))).toEqual([]);
  });

  it('köşe sıfırlaması yalnız sayfanın kendi akis- öğelerine uygulanır', () => {
    const sifirlama = CSS.match(/([^{}]+)\{\s*border-radius:\s*0;?\s*\}/);
    expect(sifirlama).not.toBeNull();
    expect(sifirlama?.[1]).toMatch(/\[class\^="akis-"\]/);
  });

  it('paragraf aralığı ".akis-calisma p" ile değil yalnız doğrudan çocuklara verilir', () => {
    expect(SECICILER).not.toContain('.akis-calisma p');
    expect(SECICILER).toContain('.akis-calisma > p');
  });

  it('düzen sabit iz sayısına bağlı değildir: .akis-sayfa esnek sütun, kaydırma alanı esner', () => {
    expect(CSS).not.toMatch(/grid-template-rows/);
    const kok = CSS.match(/\.akis-sayfa\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(kok).toMatch(/display:\s*flex/);
    expect(kok).toMatch(/flex-direction:\s*column/);
    const kay = CSS.match(/\.akis-sayfa\s*>\s*\.akis-kaydirma\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(kay).toMatch(/flex:\s*1 1 auto/);
    expect(kay).toMatch(/min-height:\s*0/);
    expect(kay).toMatch(/overflow:\s*auto/);
  });

  it('gömülü yapışkan başlık sayfa başlığının üstüne taşmaz (top 0, margin-top 0)', () => {
    const k = CSS.match(/\.akis-kaydirma \.sticky-head\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(k).toMatch(/top:\s*0/);
    expect(k).toMatch(/margin-top:\s*0/);
  });

  it('menü adımı konumlandırılmıştır: .sr-only çocuğu yatay kayan menüden sayfayı genişletmez', () => {
    const k = CSS.match(/\.akis-adim\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(k).toMatch(/position:\s*relative/);
  });

  it('üç kolon ızgarası orta kolonu minmax(0, 1fr) ile esnetir; orta min-width 0', () => {
    const k = CSS.match(/\.akis-uk\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(k).toMatch(/grid-template-columns:[^;]*minmax\(0,\s*1fr\)/);
    const orta = CSS.match(/\.akis-uk-orta\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(orta).toMatch(/min-width:\s*0/);
    // auto orta kolonu kaydırma kabı yapar ve içerideki position: sticky öğeleri öldürür.
    expect(orta).toMatch(/overflow-x:\s*clip/);
    expect(orta).not.toMatch(/overflow(-x)?:\s*auto/);
  });

  it('979 px ve altında üç kolon tek kolona iner', () => {
    const blok = CSS.match(/@media \(max-width: 979px\)\s*\{([\s\S]*?)\n\}/)?.[1] ?? '';
    const k = blok.match(/\.akis-uk\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(k).toMatch(/grid-template-columns:\s*minmax\(0,\s*1fr\)\s*;/);
  });

  it('onay eylem satırı dar ekranda alt satıra kayar (flex-wrap, gap)', () => {
    const k = CSS.match(/\.akis-onay-eylem\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(k).toMatch(/flex-wrap:\s*wrap/);
    expect(k).toMatch(/gap:/);
  });

  it('13 adımlık şerit sayfayı taşırmaz: kendi içinde yatay kayar, öğeler konumlandırılmış', () => {
    const k = CSS.match(/\.akis-serit13\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(k).toMatch(/overflow-x:\s*auto/);
    expect(k).toMatch(/min-width:\s*0/);
    const oge = CSS.match(/\.akis-serit13-oge\s*\{([^}]*)\}/)?.[1] ?? '';
    expect(oge).toMatch(/position:\s*relative/);
  });

  it('yeni seçiciler yalnız akis- önekiyle (styles.css\'e dokunulmaz)', () => {
    const yeni = SECICILER.filter((s) => /serit13|altsekme|muzik-|kapi-paneli|hazirlik-orta/.test(s));
    expect(yeni.length).toBeGreaterThan(5);
    expect(yeni.every((s) => /^\.akis-/.test(s))).toBe(true);
  });
});
