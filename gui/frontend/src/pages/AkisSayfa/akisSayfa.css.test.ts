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
});
