import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Lightbox, type LightboxItem } from './Lightbox';

const ITEMS: LightboxItem[] = [
  { src: '/m/a.png', caption: 'Kilitli' },
  { src: '/m/b.png', caption: 'Aday 1' },
  { src: '/m/c.png', caption: 'Aday 2' },
];

function kur(start = 0, onClose = vi.fn()) {
  render(<Lightbox items={ITEMS} start={start} title="Galata" onClose={onClose} />);
  return onClose;
}

describe('Lightbox', () => {
  it('seçilen görseli büyük gösterir; başlık, sıra ve açıklamayı yazar', () => {
    kur(1);
    expect(screen.getByRole('img', { name: /Aday 1/ })).toHaveAttribute('src', '/m/b.png');
    expect(screen.getByText('2 / 3')).toBeInTheDocument();
    expect(screen.getByText('Galata')).toBeInTheDocument();
  });

  it('ok tuşları görseller arasında gezer ve uçlarda başa/sona sarar', async () => {
    kur(0);
    const kutu = screen.getByRole('dialog', { hidden: true });
    fireEvent.keyDown(kutu, { key: 'ArrowRight' });
    expect(screen.getByText('2 / 3')).toBeInTheDocument();
    fireEvent.keyDown(kutu, { key: 'ArrowLeft' });
    fireEvent.keyDown(kutu, { key: 'ArrowLeft' });
    expect(screen.getByText('3 / 3')).toBeInTheDocument();
    fireEvent.keyDown(kutu, { key: 'ArrowRight' });
    expect(screen.getByText('1 / 3')).toBeInTheDocument();
  });

  it('önceki/sonraki düğmeleri de gezer', async () => {
    kur(0);
    await userEvent.click(screen.getByRole('button', { name: 'Sonraki görsel' }));
    expect(screen.getByText('2 / 3')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Önceki görsel' }));
    expect(screen.getByText('1 / 3')).toBeInTheDocument();
  });

  it('yakınlaştırma düğmeleri ve görsele tıklama zoom seviyesini değiştirir, gezinince sıfırlanır', async () => {
    kur(0);
    const img = () => screen.getByRole('img', { name: /Kilitli/ });
    expect(img().style.width).toBe('100%');
    await userEvent.click(screen.getByRole('button', { name: 'Yakınlaştır' }));
    expect(img().style.width).toBe('200%');
    await userEvent.click(screen.getByRole('button', { name: 'Yakınlaştır' }));
    expect(img().style.width).toBe('300%');
    await userEvent.click(screen.getByRole('button', { name: 'Uzaklaştır' }));
    expect(img().style.width).toBe('200%');
    await userEvent.click(img());                                   // tıklama: sığdır <-> 200%
    expect(img().style.width).toBe('100%');
    await userEvent.click(screen.getByRole('button', { name: 'Yakınlaştır' }));
    await userEvent.click(screen.getByRole('button', { name: 'Sonraki görsel' }));
    expect(screen.getByRole('img', { name: /Aday 1/ }).style.width).toBe('100%');
  });

  it('kapat düğmesi onClose çağırır', async () => {
    const onClose = kur(0);
    await userEvent.click(screen.getByRole('button', { name: 'Kapat' }));
    expect(onClose).toHaveBeenCalled();
  });

  it('tek görselde gezinme düğmeleri gizlenir', () => {
    render(<Lightbox items={[ITEMS[0]]} start={0} title="T" onClose={vi.fn()} />);
    expect(screen.queryByRole('button', { name: 'Sonraki görsel' })).toBeNull();
    expect(screen.getByRole('link', { name: 'Yeni sekmede aç' })).toHaveAttribute('href', '/m/a.png');
  });
});
