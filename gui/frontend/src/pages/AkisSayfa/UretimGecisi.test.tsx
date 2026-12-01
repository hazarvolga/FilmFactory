import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { UretimGecisi } from './UretimGecisi';

const EKRANLAR = [
  ['storyboard', 'Niyet & Storyboard'], ['besteci', 'Müzik'], ['ses', 'Ses & Miks'], ['cekim', 'Çekim'],
  ['dailies', 'Dailies'], ['kurgu', 'Kurgu'], ['master', '4K Master'], ['lisans', 'Lisans'],
].map(([id, ad]) => ({ id, ad }));

afterEach(() => vi.unstubAllGlobals());

const kur = () => {
  const f = vi.fn();
  vi.stubGlobal('fetch', f);
  render(<div><UretimGecisi slug="film-1" ekranlar={EKRANLAR} /><button type="button">dışarısı</button></div>);
  return { f, dugme: screen.getByRole('button', { name: 'Üretim ekranları' }) };
};

describe('UretimGecisi', () => {
  it('kapalı başlar; açılınca 8 bağlantı doğru hash ile gelir', async () => {
    const { dugme } = kur();
    expect(dugme).toHaveAttribute('aria-expanded', 'false');
    expect(screen.queryByRole('link')).toBeNull();
    await userEvent.click(dugme);
    expect(dugme).toHaveAttribute('aria-expanded', 'true');
    const liste = document.getElementById(dugme.getAttribute('aria-controls') ?? '') as HTMLElement;
    const baglar = within(liste).getAllByRole('link');
    expect(baglar).toHaveLength(8);
    EKRANLAR.forEach((e, i) => {
      expect(baglar[i]).toHaveTextContent(e.ad);
      expect(baglar[i]).toHaveAttribute('href', `#/film/film-1/${e.id}`);
    });
  });

  it('Escape kapatır ve odak düğmeye döner', async () => {
    const { dugme } = kur();
    await userEvent.click(dugme);
    screen.getByRole('link', { name: 'Müzik' }).focus();
    await userEvent.keyboard('{Escape}');
    expect(dugme).toHaveAttribute('aria-expanded', 'false');
    expect(dugme).toHaveFocus();
  });

  it('dışarı tıklayınca kapanır', async () => {
    const { dugme } = kur();
    await userEvent.click(dugme);
    await userEvent.click(screen.getByRole('button', { name: 'dışarısı' }));
    expect(dugme).toHaveAttribute('aria-expanded', 'false');
  });

  it('hiçbir etkileşim istek göndermez', async () => {
    const { f, dugme } = kur();
    await userEvent.click(dugme);
    await userEvent.click(screen.getByRole('link', { name: 'Kurgu' }));
    await userEvent.click(dugme);
    await userEvent.keyboard('{Escape}');
    await userEvent.click(screen.getByRole('button', { name: 'dışarısı' }));
    expect(f).not.toHaveBeenCalled();
  });
});
