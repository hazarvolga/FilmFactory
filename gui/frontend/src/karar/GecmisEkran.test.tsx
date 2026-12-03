import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { KayitSatiri, OmurgaAdim } from './api';
import { GecmisEkran } from './GecmisEkran';

const HIKAYE_ADIMLARI: OmurgaAdim[] = [
  { id: 'anlatim', ad: 'Brief', durum: 'gecti', ekran: 2 },
  { id: 'sinopsis', ad: 'Sinopsis', durum: 'onayli', ekran: 2 },
  { id: 'sahneler', ad: 'Sahneler', durum: 'gecti', ekran: 2 },
];

describe('GecmisEkran', () => {
  it('ekran başlığı, açıklaması, adım durumları ve Pilota dön / Değiştir butonlarını çizer', () => {
    const onDon = vi.fn();
    const onDegistir = vi.fn();
    const gecmis: KayitSatiri[] = [
      { adim: 'sinopsis', ad: 'Sinopsis', soz: 'Uygun', kaynak: 'yonetmen' },
    ];
    const uyarilar: KayitSatiri[] = [
      { adim: 'sahneler', metin: '1 sahne kısa' },
    ];

    render(
      <GecmisEkran
        no={2}
        ad="Hikâye"
        adimlar={HIKAYE_ADIMLARI}
        gecmis={gecmis}
        uyarilar={uyarilar}
        onDon={onDon}
        onDegistir={onDegistir}
      />,
    );

    expect(screen.getByRole('heading', { name: 'Hikâye' })).toBeInTheDocument();
    expect(
      screen.getByText(
        'Bu ekran tamamlandı. Değiştirirseniz sonraki adımlar bayat olur ve pilot buradan yeniden ilerler.',
      ),
    ).toBeInTheDocument();

    expect(screen.getByText('Tamam')).toBeInTheDocument();
    expect(screen.getByText('Kararınız: Uygun')).toBeInTheDocument();
    expect(screen.getByText('1 sahne kısa')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Pilota dön' }));
    expect(onDon).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole('button', { name: 'Değiştir' }));
    expect(onDegistir).toHaveBeenCalledWith('anlatim');
  });
});
