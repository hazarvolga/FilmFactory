import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { BriefForm } from './BriefForm';

const SABLON = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak):\n- Süre hedefi:\n';
const UZUN = Array.from({ length: 17 }, (_, i) => `${i + 1}. sc01_sh${i} · Plan: bir olay`).join('\n');

function kur(anlatim: string) {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, text: async () => '{}' }) as Response));
  render(<BriefForm slug="film" briefMd={SABLON} anlatim={anlatim} savedAnlatim={anlatim} onChange={() => {}} onAnlatim={() => {}} notify={vi.fn()} />);
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('Anlatım kartı sadeliği', () => {
  it('açıklama tek kısa satır; ayrıntı bilgi ipucunda', () => {
    kur('kısa');
    expect(screen.getByText(/Fikir, sinopsis, plan listesi ya da tam senaryo/)).toBeInTheDocument();
    expect(screen.queryByText(/Yeni olay uydurulmaz/)).toBeNull();
    expect(screen.getByRole('button', { name: /Anlatım kutusu hakkında/ })).toBeInTheDocument();
  });

  it('uzun metin 6 satırda sınırlı; Tamamını göster genişletir, Küçült geri alır', async () => {
    kur(UZUN);
    const kutu = screen.getByLabelText('Filmin anlatımı');
    expect(kutu).toHaveAttribute('rows', '6');
    await userEvent.click(screen.getByRole('button', { name: 'Tamamını göster' }));
    expect(Number(kutu.getAttribute('rows'))).toBeGreaterThan(6);
    await userEvent.click(screen.getByRole('button', { name: 'Küçült' }));
    expect(kutu).toHaveAttribute('rows', '6');
  });

  it('sekme içinde (chrome=false) kart başlığı yok ve metin kutusu 10 satır', () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, text: async () => '{}' }) as Response));
    render(<BriefForm slug="film" briefMd={SABLON} anlatim="kısa" savedAnlatim="kısa" onChange={() => {}} onAnlatim={() => {}} notify={vi.fn()} chrome={false} section="anlatim" />);
    expect(screen.queryByText('1. Filminizi anlatın')).toBeNull();
    expect(screen.getByLabelText('Filmin anlatımı')).toHaveAttribute('rows', '10');
  });

  it('kısa metinde genişletme düğmesi yok', () => {
    kur('Tek cümlelik fikir.');
    expect(screen.queryByRole('button', { name: 'Tamamını göster' })).toBeNull();
  });
});
