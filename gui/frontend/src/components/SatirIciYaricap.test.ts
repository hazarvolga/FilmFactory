import { describe, expect, it } from 'vitest';

// Satır içi borderRadius taşıyan her öğe yeni temada düzleşmelidir: eski tema
// için satır içi stil kalır, öğe data-yuvarlak-yok ile işaretlenir ve
// tema.css bunu ezer. Renk örneği (yuvarlak) data-yuvarlak ile işaretlenir.
interface DugumFs {
  existsSync(yol: string): boolean;
  readFileSync(yol: string, kodlama: 'utf8'): string;
  readdirSync(yol: string, secenek: { withFileTypes: true }): { name: string; isDirectory(): boolean }[];
}
const FS_MODUL = 'node:fs';
const fs = (await import(/* @vite-ignore */ FS_MODUL)) as DugumFs;
const KOK = (globalThis as unknown as { process: { cwd(): string } }).process.cwd();
const SRC = [`${KOK}/src`, `${KOK}/gui/frontend/src`].find((a) => fs.existsSync(`${a}/tema.css`)) ?? `${KOK}/src`;

function tsxDosyalari(dizin: string): string[] {
  return fs.readdirSync(dizin, { withFileTypes: true }).flatMap((e) => {
    const yol = `${dizin}/${e.name}`;
    if (e.isDirectory()) return tsxDosyalari(yol);
    return /\.tsx$/.test(e.name) && !/\.test\.tsx$/.test(e.name) ? [yol] : [];
  });
}

interface Bulgu {
  dosya: string;
  satir: number;
  yakin: string;
}

const BULGULAR: Bulgu[] = tsxDosyalari(SRC).flatMap((dosya) => {
  const satirlar = fs.readFileSync(dosya, 'utf8').split('\n');
  return satirlar.flatMap((s, i) =>
    /borderRadius:/.test(s)
      ? [{ dosya: dosya.slice(SRC.length + 1), satir: i + 1, yakin: satirlar.slice(Math.max(0, i - 8), i + 1).join('\n') }]
      : [],
  );
});

const RENK_ORNEGI = 'components/actions/Sahne3DNesneAyarlari.tsx';
const CSS = fs.readFileSync(`${SRC}/tema.css`, 'utf8');

describe('satır içi yarıçap işaretleri', () => {
  it('satır içi borderRadius bulunur', () => {
    expect(BULGULAR.length).toBeGreaterThanOrEqual(10);
  });

  it('düz öğeler data-yuvarlak-yok taşır', () => {
    const eksik = BULGULAR.filter((b) => b.dosya !== RENK_ORNEGI && !/data-yuvarlak-yok(?![\w-])/.test(b.yakin));
    expect(eksik.map((b) => `${b.dosya}:${b.satir}`)).toEqual([]);
  });

  it('renk örneği yuvarlak kalır: data-yuvarlak var, data-yuvarlak-yok yok', () => {
    const ornek = BULGULAR.filter((b) => b.dosya === RENK_ORNEGI);
    expect(ornek.length).toBe(1);
    expect(ornek[0].yakin).toMatch(/data-yuvarlak(?![\w-])/);
    expect(ornek[0].yakin).not.toMatch(/data-yuvarlak-yok/);
  });

  it('tema.css işaretli öğeleri .tema-yeni altında !important ile düzleştirir', () => {
    expect(CSS).toMatch(/\.tema-yeni \[data-yuvarlak-yok\]\s*\{[^}]*border-radius:\s*0\s*!important/);
  });

  it('tema.css renk örneğini (data-yuvarlak) düzleştirmez', () => {
    expect(CSS.replace(/\/\*[\s\S]*?\*\//g, '')).not.toMatch(/\[data-yuvarlak\]/);
  });
});
