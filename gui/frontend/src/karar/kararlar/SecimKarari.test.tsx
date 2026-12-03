import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { SecimKarari } from './SecimKarari';

describe('SecimKarari', () => {
  it('look_oneri: Look DNA listesini gösterir, not boşken etkin, yazılınca kilit_notu gönderir', () => {
    const onKarar = vi.fn();
    render(
      <SecimKarari
        slug="test-001"
        karar="look_oneri"
        veri={{
          look_dna: {
            kamera_mizaci: 'sabit, gerilimi artıran',
            yasakli_terimler: ['arri', 'neon glow'],
            bos_alan: null,
          },
        }}
        gonderiliyor={false}
        onKarar={onKarar}
      />,
    );

    expect(screen.getByText('sabit, gerilimi artıran')).toBeInTheDocument();
    expect(screen.getByText('arri, neon glow')).toBeInTheDocument();

    const kilitle = screen.getByRole('button', { name: 'Kilitle' });
    expect(kilitle).toBeEnabled();

    const notAlani = screen.getByLabelText('Kilit notu');
    fireEvent.change(notAlani, { target: { value: 'Look uygun' } });
    expect(kilitle).toBeEnabled();

    fireEvent.click(kilitle);
    expect(onKarar).toHaveBeenCalledWith({
      karar: 'look_oneri',
      kilit_notu: 'Look uygun',
    });
  });

  it('Kilitle not boşken etkindir ve tıklanınca boş notla istek gönderir', () => {
    const onKarar = vi.fn();
    render(<SecimKarari slug="t" karar="look_oneri" veri={{ look_dna: { a: 'b' } }} gonderiliyor={false} onKarar={onKarar} />);
    const kilitle = screen.getByRole('button', { name: 'Kilitle' });
    expect(kilitle).toBeEnabled();
    fireEvent.click(kilitle);
    expect(onKarar).toHaveBeenCalledWith({ karar: 'look_oneri', kilit_notu: '' });
  });

  it('keyframes: aday görsellerini mediaUrl ile gösterir, sorunları yazar ve seçili adayı gönderir', () => {
    const onKarar = vi.fn();
    render(
      <SecimKarari
        slug="test-001"
        karar="keyframes"
        veri={{
          adaylar: [
            {
              shot: 'sc01_sh01',
              yol: '03_previz/keyframes/sc01_sh01__a.png',
              secili: true,
              sorunlar: ['kadraj planla uyuşmuyor'],
            },
            {
              shot: 'sc01_sh01',
              yol: '03_previz/keyframes/sc01_sh01__b.png',
              secili: false,
              sorunlar: [],
            },
          ],
        }}
        gonderiliyor={false}
        onKarar={onKarar}
      />,
    );

    const imgA = screen.getByAltText('sc01_sh01__a.png');
    expect(imgA).toHaveAttribute(
      'src',
      '/api/media/test-001/03_previz/keyframes/sc01_sh01__a.png',
    );
    expect(screen.getByText('kadraj planla uyuşmuyor')).toBeInTheDocument();

    const radyolar = screen.getAllByRole('radio');
    fireEvent.click(radyolar[1]);
    fireEvent.click(
      screen.getByRole('button', { name: 'Seçili kareyle devam et' }),
    );

    expect(onKarar).toHaveBeenCalledWith({
      karar: 'keyframes',
      aday: '03_previz/keyframes/sc01_sh01__b.png',
      shot: 'sc01_sh01',
    });
  });

  it('cekim: katman etiketlerini, GPU uyarısını ve tahminini gösterir, seçili katmanı gönderir', () => {
    const onKarar = vi.fn();
    render(
      <SecimKarari
        slug="test-001"
        karar="cekim"
        veri={{
          katmanlar: ['orta', 'kilit'],
          gpu_butcesi_dk: 240,
          gpu_tahmin_dk: { orta: 18, kilit: 45 },
        }}
        gonderiliyor={false}
        onKarar={onKarar}
      />,
    );

    expect(
      screen.getByText(/GPU kullanır\. Başka bir çekim çalışıyorsa sıra bekler\./),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('radio', { name: 'Orta (960×544)' }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('radio', { name: 'Kilit (1344×768)' }),
    ).toBeInTheDocument();
    expect(screen.getByText('18 dk')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('radio', { name: 'Kilit (1344×768)' }));
    expect(screen.getByText('45 dk')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Çekimi başlat' }));

    expect(onKarar).toHaveBeenCalledWith({
      karar: 'cekim',
      katman: 'kilit',
    });
  });

  it('dailies: "İzledim" öncesi SECILDI/YEDEK/RED kapalı, tıklanınca açılır ve gönderir', () => {
    const onKarar = vi.fn();
    render(
      <SecimKarari
        slug="test-001"
        karar="dailies"
        veri={{
          takeler: [
            {
              take: 'sc01_sh01_t01',
              yol: '04_cekim/takes/sc01_sh01_t01.mp4',
              shot: 'sc01_sh01',
              kapi: 'GECTI',
              katman: 'orta',
            },
          ],
        }}
        gonderiliyor={false}
        onKarar={onKarar}
      />,
    );

    const secildiBtn = screen.getByRole('button', { name: 'SECILDI' });
    const yedekBtn = screen.getByRole('button', { name: 'YEDEK' });
    const redBtn = screen.getByRole('button', { name: 'RED' });

    expect(secildiBtn).toBeDisabled();
    expect(yedekBtn).toBeDisabled();
    expect(redBtn).toBeDisabled();

    fireEvent.click(screen.getByRole('button', { name: 'İzledim' }));

    expect(secildiBtn).toBeEnabled();
    expect(yedekBtn).toBeEnabled();
    expect(redBtn).toBeEnabled();

    fireEvent.click(secildiBtn);
    expect(onKarar).toHaveBeenCalledWith({
      karar: 'dailies',
      take: 'sc01_sh01_t01',
      durum: 'SECILDI',
    });
  });
});
