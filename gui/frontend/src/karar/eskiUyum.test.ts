import { describe, expect, it } from 'vitest';
import { kapsamliCss } from './eskiUyum';

describe('eski Studio stillerini Karar Odası içinde kapsamlama', () => {
  const kaynak = [
    ':root {\n  --amber: #d9a452;\n}',
    '* { box-sizing: border-box; margin: 0; padding: 0; }',
    'html, body, #root {\n  height: 100%;\n  overflow: hidden;\n}',
    '.btn { color: var(--amber); }',
    '@keyframes pulseDot { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }',
    '@media (max-width: 900px) { .btn { padding: 2px; } }',
  ].join('\n');

  it('jetonları kapsam köküne taşır, sayfa kökü kurallarını atar, anahtar kareleri dışarı çıkarır', () => {
    const css = kapsamliCss(kaynak, '.eski-uyum');
    expect(css).toContain('@scope (.eski-uyum) {');
    expect(css).toContain(':scope {\n  --amber: #d9a452;\n}');
    expect(css).not.toMatch(/html, body, #root/);
    expect(css).not.toMatch(/:root/);
    const kapsamBasi = css.indexOf('@scope');
    expect(css.indexOf('@keyframes pulseDot')).toBeLessThan(kapsamBasi);
    expect(css.slice(kapsamBasi)).toContain('.btn { color: var(--amber); }');
    expect(css.slice(kapsamBasi)).toContain('@media (max-width: 900px)');
  });
});
