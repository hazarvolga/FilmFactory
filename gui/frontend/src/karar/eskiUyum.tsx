import type { ReactNode } from 'react';
import eskiStiller from '../styles.css?inline';
import yeniTema from '../tema.css?inline';

/** Eski Studio kartlarını (story/*, cast/*, …) Karar Odası içinde olduğu gibi kullanmak için stil kapsamı. */
const KAPSAM = '.eski-uyum';

/** Dengeli süslü parantezle biten bloğun bitiş konumu (açılış `{` konumundan). */
function blokSonu(css: string, acilis: number): number {
  let derinlik = 0;
  for (let i = acilis; i < css.length; i += 1) {
    if (css[i] === '{') derinlik += 1;
    else if (css[i] === '}') {
      derinlik -= 1;
      if (derinlik === 0) return i + 1;
    }
  }
  return css.length;
}

/** `@keyframes` blokları kapsam içinde tanımlanamaz: dışarı alınır. */
function anahtarKareleriAyir(css: string): { govde: string; kareler: string[] } {
  const kareler: string[] = [];
  let govde = '';
  let i = 0;
  const desen = /@keyframes\s/g;
  for (let m = desen.exec(css); m; m = desen.exec(css)) {
    const son = blokSonu(css, css.indexOf('{', m.index));
    kareler.push(css.slice(m.index, son));
    govde += css.slice(i, m.index);
    i = son;
    desen.lastIndex = son;
  }
  return { govde: govde + css.slice(i), kareler };
}

/**
 * Eski stil sayfasını verilen kapsama bağlar: `:root` jetonları kapsam köküne geçer, sayfa kökünü (html, body, #root)
 * biçimleyen kurallar atılır; Karar Odası'nın kendi gövdesi ve kaydırması etkilenmez.
 */
export function kapsamliCss(css: string, kapsam: string): string {
  const { govde, kareler } = anahtarKareleriAyir(css);
  const temiz = govde
    .replace(/(^|\n)\s*html\s*,\s*body\s*,\s*#root\s*\{[^}]*\}/g, '$1')
    .replace(/:root\b/g, ':scope');
  return `${kareler.join('\n')}\n@scope (${kapsam}) {\n${temiz}\n}\n`;
}

const KOK_STILI = `@scope (${KAPSAM}) { :scope { font-family: var(--font-sans); font-size: 13px; line-height: 1.45; color: var(--text-primary); -webkit-font-smoothing: antialiased; } }`;

let eklendi = false;
function stilleriEkle(): void {
  // jsdom @scope'u ayrıştıramaz (yalnız gürültü); testlerde biçim gerekmez.
  if (eklendi || typeof document === 'undefined' || /jsdom/i.test(navigator.userAgent)) return;
  eklendi = true;
  const el = document.createElement('style');
  el.dataset.eskiUyum = '';
  el.textContent = [kapsamliCss(eskiStiller, KAPSAM), kapsamliCss(yeniTema, KAPSAM), KOK_STILI].join('\n');
  document.head.appendChild(el);
}

/** Eski Studio bileşenini sarar: stiller ilk kullanımda bir kez eklenir; köşe/yüzey dili eski "yeni tema"dır. */
export function EskiUyum({ children, className = '' }: { children: ReactNode; className?: string }) {
  stilleriEkle();
  return <div className={`eski-uyum tema-yeni${className ? ` ${className}` : ''}`}>{children}</div>;
}
