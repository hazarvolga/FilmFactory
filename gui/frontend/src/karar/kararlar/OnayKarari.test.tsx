import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { OnayKarari } from './OnayKarari';
import { kararBileseni } from './index';

describe('OnayKarari', () => {
  it('not boşken veya yalnız boşlukken Onayla kapalı, not yazılınca onKarar çağrılır', () => {
    const onKarar = vi.fn();
    render(
      <OnayKarari
        karar="karar_a"
        ad="Karar A: hikâye, look ve kimlikler"
        veri={{ ozet: 'Tüm ön hazırlık adımları tamamlandı.' }}
        gonderiliyor={false}
        onKarar={onKarar}
      />,
    );

    expect(
      screen.getByText('Karar A: hikâye, look ve kimlikler'),
    ).toBeInTheDocument();
    expect(
      screen.getByText('Tüm ön hazırlık adımları tamamlandı.'),
    ).toBeInTheDocument();

    const onaylaBtn = screen.getByRole('button', { name: 'Onayla' });
    expect(onaylaBtn).toBeDisabled();

    const notAlani = screen.getByLabelText('Onay notu');
    fireEvent.change(notAlani, { target: { value: '   ' } });
    expect(onaylaBtn).toBeDisabled();

    fireEvent.change(notAlani, { target: { value: 'Onaylıyorum' } });
    expect(onaylaBtn).toBeEnabled();

    fireEvent.click(onaylaBtn);
    expect(onKarar).toHaveBeenCalledWith({
      karar: 'karar_a',
      not: 'Onaylıyorum',
    });
  });

  it('gonderiliyor true iken Onayla kapalı kalır', () => {
    render(
      <OnayKarari
        karar="k1"
        ad="K1: storyboard kilidi"
        veri={{ ozet: 'Storyboard hazır.' }}
        gonderiliyor={true}
        onKarar={vi.fn()}
      />,
    );

    fireEvent.change(screen.getByLabelText('Onay notu'), {
      target: { value: 'Tamam' },
    });
    expect(screen.getByRole('button', { name: 'Onayla' })).toBeDisabled();
  });
});

describe('kararBileseni', () => {
  it('karar türlerini doğru bileşen adına eşler', () => {
    expect(kararBileseni('sinopsis')).toBe('sinopsis');
    expect(kararBileseni('master_teslim')).toBe('master');
    expect(kararBileseni('look_oneri')).toBe('secim');
    expect(kararBileseni('keyframes')).toBe('secim');
    expect(kararBileseni('cekim')).toBe('secim');
    expect(kararBileseni('dailies')).toBe('secim');
    expect(kararBileseni('karar_a')).toBe('onay');
    expect(kararBileseni('niyet')).toBe('onay');
    expect(kararBileseni('k1')).toBe('onay');
    expect(kararBileseni('k2')).toBe('onay');
    expect(kararBileseni('k3')).toBe('onay');
  });
});
