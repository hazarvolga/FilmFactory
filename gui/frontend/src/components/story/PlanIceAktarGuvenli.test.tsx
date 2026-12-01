import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { PlanIceAktar } from './PlanIceAktar';

const ONIZLEME = { yazildi: false, planlar: ['p1', 'p2'], sahneler: 2, atlanan: [], yedek: '' };
const YAZILDI = { yazildi: true, planlar: ['p1', 'p2'], sahneler: 2, atlanan: [], yedek: 'yedek.bak' };

function kur(aktarildi: boolean, cevaplar: unknown[] = []) {
  const f = vi.fn(async () => ({ ok: true, status: 200, statusText: '', text: async () => JSON.stringify(cevaplar.shift() ?? {}) }) as Response);
  vi.stubGlobal('fetch', f);
  render(<PlanIceAktar slug="f" beforeRun={async () => {}} notify={vi.fn()} onWritten={vi.fn()} aktarildi={aktarildi} />);
  return f;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('PlanIceAktar güvenli yeniden aktarım', () => {
  it('aktarım yapılmadıysa ana düğme açıkta, üzerine yaz seçeneği varsayılan kapalı', () => {
    kur(false);
    expect(screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ }).closest('details')).toBeNull();
    expect(screen.getByRole('checkbox')).not.toBeChecked();
  });

  it('aktarıldıysa durum satırı gösterilir; yeniden aktarım kapalı bölümde, ikincil', () => {
    kur(true);
    expect(screen.getByText(/Plan ve sahneler aktarıldı/)).toBeInTheDocument();
    const dugme = screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ });
    const bolum = dugme.closest('details');
    expect(bolum).not.toBeNull();
    expect(bolum).not.toHaveAttribute('open');
    expect(dugme).not.toHaveClass('btn-primary');
    expect(screen.getByText(/Yeniden aktar/)).toBeInTheDocument();
  });

  it('yazma başarılı olunca üzerine yaz kutusu kendiliğinden kapanır', async () => {
    kur(false, [ONIZLEME, YAZILDI]);
    await userEvent.click(screen.getByRole('checkbox'));
    expect(screen.getByRole('checkbox')).toBeChecked();
    await userEvent.click(screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ }));
    await userEvent.click(await screen.findByRole('button', { name: /Onayla ve yaz/ }));
    await screen.findByText(/Atlanan satır yok|Onayla/).catch(() => undefined);
    await vi.waitFor(() => expect(screen.getByRole('checkbox')).not.toBeChecked());
  });

  it('plan yok ama sahne varsa onay düğmesi görünür', async () => {
    kur(false, [{ ...ONIZLEME, planlar: [], sahneler: 2 }]);
    await userEvent.click(screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ }));
    expect(await screen.findByRole('button', { name: /Onayla ve yaz/ })).toBeInTheDocument();
    expect(screen.queryByText(/Aktarılacak yeni plan ya da sahne yok/)).toBeNull();
  });

  it('plan ve sahne yoksa açıklama gösterilir, düğme yok, atlanan nedeni listelenir', async () => {
    kur(false, [{ ...ONIZLEME, planlar: [], sahneler: 0, atlanan: [{ id: 'p1', neden: 'zaten aktarılmış' }] }]);
    await userEvent.click(screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ }));
    expect(await screen.findByText('Aktarılacak yeni plan ya da sahne yok.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Onayla ve yaz/ })).toBeNull();
    expect(screen.getByText(/zaten aktarılmış/, { selector: 'li' })).toBeInTheDocument();
  });

  it('atlanan satır yoksa "Her şey zaten aktarılmış." eklenir', async () => {
    kur(false, [{ ...ONIZLEME, planlar: [], sahneler: 0, atlanan: [] }]);
    await userEvent.click(screen.getByRole('button', { name: /Plan ve sahneleri oluştur/ }));
    expect(await screen.findByText('Aktarılacak yeni plan ya da sahne yok. Her şey zaten aktarılmış.')).toBeInTheDocument();
  });
});
