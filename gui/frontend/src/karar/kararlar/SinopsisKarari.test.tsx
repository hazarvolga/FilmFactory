import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { SinopsisKarari } from './SinopsisKarari';

const ORNEK_VERI = {
  metin: 'Gece çökmüş, savaşın eşiğindeyiz. Kaptan haritaya bakıyor.',
};

describe('SinopsisKarari', () => {
  it('ana buton not boşken etkindir ve tıklanınca boş notla istek gönderir', () => {
    const onKarar = vi.fn();
    render(
      <SinopsisKarari veri={ORNEK_VERI} gonderiliyor={false} onKarar={onKarar} onYenidenYaz={vi.fn()} />,
    );
    const anaButon = screen.getByRole('button', { name: 'Sinopsisi onayla ve mastera kadar ilerle' });
    expect(anaButon).toBeEnabled();
    fireEvent.click(anaButon);
    expect(onKarar).toHaveBeenCalledWith({ karar: 'sinopsis', not: '' });
  });

  it('yalnız boşluk notu etkin bırakır, not yazılınca onKarar çağrılır', () => {
    const onKarar = vi.fn();
    render(
      <SinopsisKarari
        veri={ORNEK_VERI}
        gonderiliyor={false}
        onKarar={onKarar}
        onYenidenYaz={vi.fn()}
      />,
    );

    const anaButon = screen.getByRole('button', {
      name: 'Sinopsisi onayla ve mastera kadar ilerle',
    });
    const notAlani = screen.getByPlaceholderText(
      'Notunuz (isteğe bağlı)',
    );

    expect(anaButon).toBeEnabled();

    fireEvent.change(notAlani, { target: { value: '   \t  ' } });
    expect(anaButon).toBeEnabled();

    fireEvent.change(notAlani, { target: { value: 'Uygun' } });
    expect(anaButon).toBeEnabled();

    fireEvent.click(anaButon);
    expect(onKarar).toHaveBeenCalledTimes(1);
    expect(onKarar).toHaveBeenCalledWith({ karar: 'sinopsis', not: 'Uygun' });
  });

  it('metin düzenlenmişse onKarar metin alanıyla çağrılır', () => {
    const onKarar = vi.fn();
    render(
      <SinopsisKarari
        veri={ORNEK_VERI}
        gonderiliyor={false}
        onKarar={onKarar}
        onYenidenYaz={vi.fn()}
      />,
    );

    const metinAlani = screen.getByLabelText('Sinopsis metni');
    fireEvent.change(metinAlani, { target: { value: 'Güncellenmiş sinopsis.' } });

    const notAlani = screen.getByPlaceholderText(
      'Notunuz (isteğe bağlı)',
    );
    fireEvent.change(notAlani, { target: { value: 'Düzenledim' } });

    fireEvent.click(
      screen.getByRole('button', {
        name: 'Sinopsisi onayla ve mastera kadar ilerle',
      }),
    );

    expect(onKarar).toHaveBeenCalledWith({
      karar: 'sinopsis',
      not: 'Düzenledim',
      metin: 'Güncellenmiş sinopsis.',
    });
  });

  it('gonderiliyor true iken buton kapalıdır', () => {
    const onKarar = vi.fn();
    const { rerender } = render(
      <SinopsisKarari
        veri={ORNEK_VERI}
        gonderiliyor={false}
        onKarar={onKarar}
        onYenidenYaz={vi.fn()}
      />,
    );

    const notAlani = screen.getByPlaceholderText(
      'Notunuz (isteğe bağlı)',
    );
    fireEvent.change(notAlani, { target: { value: 'Uygun' } });

    rerender(
      <SinopsisKarari
        veri={ORNEK_VERI}
        gonderiliyor={true}
        onKarar={onKarar}
        onYenidenYaz={vi.fn()}
      />,
    );

    const anaButon = screen.getByRole('button', {
      name: 'Sinopsisi onayla ve mastera kadar ilerle',
    });
    expect(anaButon).toBeDisabled();
    fireEvent.click(anaButon);
    expect(onKarar).not.toHaveBeenCalled();
  });

  it('aynı veri ile yeniden çizimde yazılan not korunur', () => {
    const { rerender } = render(
      <SinopsisKarari
        veri={{ metin: ORNEK_VERI.metin }}
        gonderiliyor={false}
        onKarar={vi.fn()}
        onYenidenYaz={vi.fn()}
      />,
    );

    const notAlani = screen.getByPlaceholderText(
      'Notunuz (isteğe bağlı)',
    );
    fireEvent.change(notAlani, { target: { value: 'Kalsın' } });

    rerender(
      <SinopsisKarari
        veri={{ metin: ORNEK_VERI.metin }}
        gonderiliyor={false}
        onKarar={vi.fn()}
        onYenidenYaz={vi.fn()}
      />,
    );

    expect(notAlani).toHaveValue('Kalsın');
  });
});
