import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { SayfaKabugu } from './SayfaKabugu';

describe('SayfaKabugu', () => {
  it('başlık, açıklama, eylemler ve içeriği mevcut sınıflarla ayrı bölgelerde verir', () => {
    const { container } = render(
      <SayfaKabugu baslik="Pano" aciklama="Filmleriniz." eylemler={<button>Yeni film</button>}>
        <div data-testid="icerik">içerik</div>
      </SayfaKabugu>,
    );
    const sayfa = container.firstElementChild as HTMLElement;
    expect(sayfa.tagName).toBe('DIV');
    expect(sayfa.className).toBe('page');

    const baslik = sayfa.children[0] as HTMLElement;
    expect(baslik.tagName).toBe('HEADER');
    expect(baslik.className).toBe('view-header');
    expect(baslik.children).toHaveLength(2);

    const metin = baslik.children[0] as HTMLElement;
    expect(metin.tagName).toBe('DIV');
    expect(metin.className).toBe('');
    const h1 = screen.getByRole('heading', { level: 1, name: 'Pano' });
    expect(h1.className).toBe('view-title');
    expect(h1.parentElement).toBe(metin);
    const p = metin.querySelector('p.view-subtitle');
    expect(p?.textContent).toBe('Filmleriniz.');

    const eylem = baslik.children[1] as HTMLElement;
    expect(eylem.className).toBe('actions-row');
    expect(eylem.getAttribute('style')).toBeNull();
    expect(eylem.contains(screen.getByRole('button', { name: 'Yeni film' }))).toBe(true);

    expect(sayfa.children[1]).toBe(screen.getByTestId('icerik'));
  });

  it('açıklama ve eylemler verilmezse o bölgeleri çizmez', () => {
    const { container } = render(<SayfaKabugu baslik="Projeler">x</SayfaKabugu>);
    expect(container.querySelector('.view-subtitle')).toBeNull();
    expect(container.querySelector('.actions-row')).toBeNull();
    expect(container.querySelector('header.view-header > div > h1.view-title')?.textContent).toBe('Projeler');
  });

  it('eylem satırı biçimi mevcut satır içi stili korumak için aktarılır', () => {
    const { container } = render(
      <SayfaKabugu baslik="Projeler" eylemler={<span>a</span>} eylemStili={{ gap: 8, flexWrap: 'wrap' }}>x</SayfaKabugu>,
    );
    const eylem = container.querySelector('.actions-row') as HTMLElement;
    expect(eylem.style.gap).toBe('8px');
    expect(eylem.style.flexWrap).toBe('wrap');
  });
});
