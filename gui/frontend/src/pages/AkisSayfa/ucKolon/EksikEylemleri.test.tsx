import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const { apiFetch } = vi.hoisted(() => ({ apiFetch: vi.fn() }));
vi.mock('../../../api', async (asil) => ({ ...(await asil<typeof import('../../../api')>()), apiFetch }));

import { ApiError } from '../../../api';
import type { DailiesData, PickupListesi } from '../../../types';
import { EksikEylemleri } from './EksikEylemleri';

const DAILIES = { groups: [{ shot_id: 'A', selected_take: null, takes: [{ take: 'A1', karar: 'YEDEK' }, { take: 'A2', karar: '' }] }] } as unknown as DailiesData;
const PICKUP = { pickups: [], gecerli_durumlar: ['acik'], gecerli_coverage_turleri: ['insert', 'reaction', 'alternate_angle'], gecerli_oncelikler: ['blocker', 'onemli'] } as PickupListesi;

function kur(dailies = DAILIES, pickup: PickupListesi | undefined = PICKUP, ek: { pickupHata?: string; yok?: boolean } = {}) {
  const p = { notify: vi.fn(), onBitti: vi.fn() };
  render(<EksikEylemleri slug="f" planId="A" dailies={dailies} pickup={ek.yok ? undefined : pickup} pickupHata={ek.pickupHata} {...p} />);
  return p;
}

const yazmaYok = () => apiFetch.mock.calls.filter(([u]) => /\/shoot\/|\/oto\//.test(String(u)));

describe('EksikEylemleri', () => {
  beforeEach(() => { apiFetch.mockReset(); apiFetch.mockResolvedValue({ dailies: DAILIES }); });

  it('"Yeniden çek" önce onay metnini gösterir; onaylanınca yalnız vote PATCH\'leri gider', async () => {
    const p = kur();
    await userEvent.click(screen.getByRole('button', { name: 'Yeniden çek' }));
    expect(screen.getByText('2 take RED olarak işaretlenecek. Çekim başlamaz.')).toBeInTheDocument();
    expect(screen.getByText('A1 (YEDEK) → RED')).toBeInTheDocument();
    expect(screen.getByText('A2 (oysuz) → RED')).toBeInTheDocument();
    expect(apiFetch).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    await waitFor(() => expect(p.onBitti).toHaveBeenCalledTimes(1));
    expect(apiFetch.mock.calls.map(([u, i]) => [u, (i as RequestInit).method, (i as RequestInit).body])).toEqual([
      ['/api/projects/f/dailies/A1/vote', 'PATCH', '{"karar":"RED"}'],
      ['/api/projects/f/dailies/A2/vote', 'PATCH', '{"karar":"RED"}'],
    ]);
    expect(yazmaYok()).toHaveLength(0);
  });

  it('seçili take\'i olan planda "Yeniden çek" devre dışı ve nedeni yazar', () => {
    kur({ groups: [{ shot_id: 'A', selected_take: 'A1', takes: [{ take: 'A1', karar: 'SECILDI' }] }] } as unknown as DailiesData);
    expect(screen.getByRole('button', { name: 'Yeniden çek' })).toBeDisabled();
    expect(screen.getByText(/seçili take'i var/)).toBeInTheDocument();
  });

  it('"Ek çekim iste": gerekçe boşken gönderilemez; gönderim POST pickup alanlarını taşır', async () => {
    const p = kur();
    apiFetch.mockResolvedValue({ pickup: { pickup_id: 'p1' } });
    await userEvent.click(screen.getByRole('button', { name: 'Ek çekim iste' }));
    const gonder = screen.getByRole('button', { name: 'Ek çekimi kuyruğa ekle' });
    expect(gonder).toBeDisabled();
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Kapsama türü' }), 'reaction');
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Öncelik' }), 'blocker');
    expect(screen.getByRole('option', { name: 'Başka açı' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: 'Engelleyici' })).toBeInTheDocument();
    await userEvent.type(screen.getByRole('textbox', { name: 'Gerekçe' }), 'tepki planı yok');
    await userEvent.click(gonder);
    await waitFor(() => expect(p.onBitti).toHaveBeenCalled());
    const [url, init] = apiFetch.mock.calls[0];
    expect(url).toBe('/api/projects/f/pickup');
    expect(JSON.parse((init as RequestInit).body as string)).toEqual({ kaynak_shot: 'A', coverage_turu: 'reaction', gerekce: 'tepki planı yok', oncelik: 'blocker', hedef_sure_s: 3 });
    expect(yazmaYok()).toHaveLength(0);
  });

  it('422 yanıtında notify sunucu metniyle çağrılır', async () => {
    const p = kur();
    apiFetch.mockRejectedValue(new ApiError(422, 'gerekce bos olamaz'));
    await userEvent.click(screen.getByRole('button', { name: 'Ek çekim iste' }));
    await userEvent.type(screen.getByRole('textbox', { name: 'Gerekçe' }), 'x');
    await userEvent.click(screen.getByRole('button', { name: 'Ek çekimi kuyruğa ekle' }));
    await waitFor(() => expect(p.notify).toHaveBeenCalledWith('gerekce bos olamaz', 'hata'));
    expect(p.onBitti).not.toHaveBeenCalled();
  });

  it('seed önerisi yalnız tıklanınca istenir ve gösterilir', async () => {
    kur();
    expect(apiFetch).not.toHaveBeenCalled();
    apiFetch.mockResolvedValue({ plan: { degisen_alan: 'seed', yeni: 77 } });
    await userEvent.click(screen.getByRole('button', { name: 'Seed önerisi' }));
    expect(await screen.findByText(/öneri: seed 77/)).toBeInTheDocument();
  });

  it('kısmi hata: ilerleme görünür, sonuç kaç take yazıldığını ve hangisinin kaldığını söyler, yine de tazelenir', async () => {
    const p = kur();
    apiFetch.mockReset();
    apiFetch.mockResolvedValueOnce({ dailies: DAILIES }).mockRejectedValueOnce(new ApiError(409, 'take kilitli'));
    await userEvent.click(screen.getByRole('button', { name: 'Yeniden çek' }));
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    await waitFor(() => expect(p.onBitti).toHaveBeenCalledTimes(1));
    expect(p.notify).toHaveBeenCalledWith('1/2 take RED işaretlendi; yazılamayan: A2 (take kilitli).', 'hata');
  });

  it('sunucu seçenek listesi vermediyse ek çekim formu açılmaz', () => {
    kur(DAILIES, { ...PICKUP, gecerli_coverage_turleri: [] });
    expect(screen.queryByRole('button', { name: 'Ek çekim iste' })).toBeNull();
    expect(screen.getByText('Ek çekim: sunucu kapsama türü ya da öncelik listesi vermedi.')).toBeInTheDocument();
  });

  it('pickup henüz yüklenmediyse "yükleniyor" (okunamadı değil); okuma hatasında sunucu nedeniyle "okunamadı"', () => {
    kur(DAILIES, undefined, { yok: true });
    expect(screen.getByRole('status')).toHaveTextContent('Ek çekim: kapsama türleri yükleniyor…');
    expect(screen.queryByText(/okunamadı/)).toBeNull();
    expect(screen.queryByRole('button', { name: 'Ek çekim iste' })).toBeNull();
  });

  it('pickup okunamadıysa nedeniyle uyarı; form açılmaz', () => {
    kur(DAILIES, undefined, { yok: true, pickupHata: '500' });
    expect(screen.getByRole('alert')).toHaveTextContent('Ek çekim: kapsama türleri okunamadı (500).');
    expect(screen.queryByRole('button', { name: 'Ek çekim iste' })).toBeNull();
  });

  it('Vazgeç ve yeni eylem çekmecenin ileti satırını temizler (notify(null)), uygulama bildirimi göndermez', async () => {
    const p = kur();
    await userEvent.click(screen.getByRole('button', { name: 'Yeniden çek' }));
    expect(p.notify).toHaveBeenLastCalledWith(null);
    p.notify.mockClear();
    await userEvent.click(screen.getByRole('button', { name: 'Vazgeç' }));
    expect(p.notify).toHaveBeenCalledWith(null);
    p.notify.mockClear();
    await userEvent.click(screen.getByRole('button', { name: 'Ek çekim iste' }));
    expect(p.notify).toHaveBeenCalledWith(null);
    p.notify.mockClear();
    await userEvent.click(screen.getByRole('button', { name: 'Vazgeç' }));
    expect(p.notify).toHaveBeenCalledWith(null);
    expect(apiFetch).not.toHaveBeenCalled();
  });
});
