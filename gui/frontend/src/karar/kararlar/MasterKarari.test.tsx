import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { MasterKarari } from './MasterKarari';

const ORNEK_VERI = {
  master: '09_master/preview_look0.mp4',
  olcum: { lufs: -14.1, look: 0 },
  codecler: ['hevc10', 'prores', 'h264'],
  boyutlar: ['1920x1080', '2560x1440', '3840x2160'],
};

describe('MasterKarari', () => {
  it('başlangıçta seçim ve ana buton kapalıdır; video ended sonrası açılır ve varsayılan hevc10 + en büyük boyutla gönderir', () => {
    const onKarar = vi.fn();
    const { container } = render(
      <MasterKarari
        slug="test-001"
        veri={ORNEK_VERI}
        gonderiliyor={false}
        onKarar={onKarar}
        onKurguyaDon={vi.fn()}
      />,
    );

    const anaButon = screen.getByRole('button', {
      name: 'Bu formatta teslim et',
    });
    expect(anaButon).toBeDisabled();
    expect(
      screen.getByText('Format seçimi izledikten sonra açılır.'),
    ).toBeInTheDocument();

    const video = container.querySelector('video');
    expect(video).not.toBeNull();
    expect(video).toHaveAttribute(
      'src',
      '/api/media/test-001/09_master/preview_look0.mp4',
    );

    const proresBtn = screen.getByRole('radio', { name: 'Apple ProRes 422 HQ' });
    expect(proresBtn).toBeDisabled();

    fireEvent.ended(video!);

    expect(screen.getByText('İzlendi ✓')).toBeInTheDocument();
    expect(proresBtn).toBeEnabled();
    expect(anaButon).toBeEnabled();

    fireEvent.click(anaButon);
    expect(onKarar).toHaveBeenCalledTimes(1);
    expect(onKarar).toHaveBeenCalledWith({
      karar: 'master_teslim',
      codec: 'hevc10',
      boyut: '3840x2160',
    });
  });

  it('ProRes seçilince gönderilen codec prores olur', () => {
    const onKarar = vi.fn();
    const { container } = render(
      <MasterKarari
        slug="test-001"
        veri={ORNEK_VERI}
        gonderiliyor={false}
        onKarar={onKarar}
        onKurguyaDon={vi.fn()}
      />,
    );

    const video = container.querySelector('video')!;
    fireEvent.ended(video);

    fireEvent.click(screen.getByRole('radio', { name: 'Apple ProRes 422 HQ' }));
    fireEvent.click(
      screen.getByRole('button', { name: 'Bu formatta teslim et' }),
    );

    expect(onKarar).toHaveBeenCalledWith({
      karar: 'master_teslim',
      codec: 'prores',
      boyut: '3840x2160',
    });
  });

  it('veri.master yoksa "Master önizlemesi bulunamadı" görünür ve buton kapalı kalır', () => {
    const { container } = render(
      <MasterKarari
        slug="test-001"
        veri={{
          codecler: ['hevc10', 'prores'],
          boyutlar: ['1920x1080', '3840x2160'],
        }}
        gonderiliyor={false}
        onKarar={vi.fn()}
        onKurguyaDon={vi.fn()}
      />,
    );

    expect(container.querySelector('video')).toBeNull();
    expect(
      screen.getByText('Master önizlemesi bulunamadı'),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('button', { name: 'Bu formatta teslim et' }),
    ).toBeDisabled();
  });

  it('iç içe master_olcum nesnesini [object Object] veya null basmadan gösterir', () => {
    const { container } = render(
      <MasterKarari
        slug="test-001"
        veri={{
          master: '09_master/preview_look0.mp4',
          olcum: {
            ad: 'master_olcum',
            durum: 'gecti',
            neden: 'LOOK=0, -14 LUFS',
            oneri: null,
            olcum: { sure: 60, lufs: -14.1 },
          },
          codecler: ['hevc10'],
          boyutlar: ['3840x2160'],
        }}
        gonderiliyor={false}
        onKarar={vi.fn()}
        onKurguyaDon={vi.fn()}
      />,
    );

    expect(screen.getByText('LOOK=0, -14 LUFS')).toBeInTheDocument();
    expect(screen.getByText('-14.1')).toBeInTheDocument();
    expect(screen.getByText('60')).toBeInTheDocument();
    expect(container.textContent).not.toContain('[object Object]');
    expect(screen.queryByText('null')).toBeNull();
  });
});
