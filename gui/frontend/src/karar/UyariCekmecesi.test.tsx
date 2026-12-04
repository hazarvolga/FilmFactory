import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { KayitSatiri } from './api';
import { UyariCekmecesi } from './UyariCekmecesi';

describe('UyariCekmecesi', () => {
  it('2 uyarı ve 1 otomatik karar için buton metnini ve "Pilot:" önekini gösterir', () => {
    const uyarilar: KayitSatiri[] = [
      { adim: 'goz_denetimi', metin: 'Göz denetimi kaydı yok' },
      { adim: 'baglanti', metin: '1 yaratıcı gramer uyarısı' },
    ];
    const gecmis: KayitSatiri[] = [
      { adim: 'k2', ad: 'K2: kurgu kilidi', kaynak: 'otomatik' },
    ];

    render(<UyariCekmecesi uyarilar={uyarilar} gecmis={gecmis} />);

    const acButon = screen.getByRole('button', {
      name: 'Uyarılar (2) ve karar günlüğü',
    });
    expect(acButon).toBeInTheDocument();

    fireEvent.click(acButon);

    expect(screen.getByText('Teknik uyarılar')).toBeInTheDocument();
    expect(screen.getByText('Göz denetimi kaydı yok')).toBeInTheDocument();
    expect(screen.getByText('1 yaratıcı gramer uyarısı')).toBeInTheDocument();
    expect(screen.getByText('Karar günlüğü')).toBeInTheDocument();
    expect(screen.getByText(/Pilot: K2: kurgu kilidi/)).toBeInTheDocument();
  });

  it('uyarı yoksa buton metninde sayı göstermez', () => {
    render(<UyariCekmecesi uyarilar={[]} gecmis={[]} />);
    expect(
      screen.getByRole('button', { name: 'Uyarılar ve karar günlüğü' }),
    ).toBeInTheDocument();
  });
});
