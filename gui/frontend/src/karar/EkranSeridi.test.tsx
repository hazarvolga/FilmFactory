import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { EkranDurumu } from './ekranlar';
import { EkranSeridi } from './EkranSeridi';

const ORNEK_EKRANLAR: EkranDurumu[] = [
  { no: 1, ad: 'Başlangıç', durum: 'bitti', oran: 1, neden: null },
  { no: 2, ad: 'Hikâye', durum: 'bitti', oran: 1, neden: null },
  { no: 3, ad: 'Look', durum: 'simdi', oran: 0.5, neden: null },
  { no: 4, ad: 'Kimlikler', durum: 'gelecek', oran: 0, neden: 'Pilot şu an Look ekranında; açıp inceleyebilirsiniz' },
];

describe('EkranSeridi', () => {
  it('sırası gelmemiş ekran kilitli değildir; tıklanınca açılır ve bilgi notu kalır', () => {
    const onSec = vi.fn();
    render(<EkranSeridi ekranlar={ORNEK_EKRANLAR} gozdeki={null} onSec={onSec} />);

    const gelecekBtn = screen.getByRole('button', { name: 'Kimlikler' });
    expect(gelecekBtn).toBeEnabled();
    expect(gelecekBtn).toHaveAttribute('title', 'Pilot şu an Look ekranında; açıp inceleyebilirsiniz');

    fireEvent.click(gelecekBtn);
    expect(onSec).toHaveBeenCalledWith(4);
  });

  it('bitmiş buton tıklanınca onSec(2) çağrılır ve aktif ekranda aria-current="step" vardır', () => {
    const onSec = vi.fn();
    render(<EkranSeridi ekranlar={ORNEK_EKRANLAR} gozdeki={null} onSec={onSec} />);

    const simdiBtn = screen.getByRole('button', { name: 'Look' });
    expect(simdiBtn).toHaveAttribute('aria-current', 'step');

    const hikayeBtn = screen.getByRole('button', { name: 'Hikâye' });
    fireEvent.click(hikayeBtn);
    expect(onSec).toHaveBeenCalledWith(2);
  });

  it('gozdeki ekrana ters renk sınıfı (gozde) ekler', () => {
    render(<EkranSeridi ekranlar={ORNEK_EKRANLAR} gozdeki={2} onSec={vi.fn()} />);
    expect(screen.getByRole('button', { name: 'Hikâye' })).toHaveClass('gozde');
  });
});
