import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { UretimDurum } from '../../../lib/uretimDurum';
import { KilitKapisi } from './KilitKapisi';

type Cevap = { status?: number; govde: unknown };
type Istek = { method: string; url: string; govde: unknown };

/** Gerçek `apiFetch` sahte `fetch` üstünde: yöntem, yol ve gövde kaydedilir. */
function sahteFetch(cevap: (url: string, method: string) => Cevap | Promise<Cevap> = () => ({ govde: {} })) {
  const istekler: Istek[] = [];
  const f = vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const method = init?.method ?? 'GET';
    istekler.push({ method, url, govde: init?.body ? JSON.parse(String(init.body)) : undefined });
    const c = await cevap(url, method);
    const st = c.status ?? 200;
    return { ok: st < 400, status: st, statusText: '', text: async () => JSON.stringify(c.govde) } as Response;
  });
  vi.stubGlobal('fetch', f);
  return istekler;
}

const kilit = (durum: string, ek: object = {}) => ({ durum, zaman: null, not: null, kaynak: null, ...ek });
const udYap = (k1: object | null, k2: object | null = kilit('yok')) =>
  ({ muzik_modu: 'music_first', muzik_modu_kayitli: false, kilit_1: k1, kilit_2: k2, hatalar: [] }) as unknown as UretimDurum;

function ciz(tur: 1 | 2, ud: UretimDurum | null, udHata: string | null = null) {
  const onUdYenile = vi.fn();
  const notify = vi.fn();
  const r = render(<KilitKapisi tur={tur} slug="f" durum={null} ud={ud} udHata={udHata} onUdYenile={onUdYenile} notify={notify} />);
  const ad = tur === 1 ? 'KİLİT 1 · Ön prodüksiyon onayı' : 'KİLİT 2 · Picture lock';
  return { ...r, onUdYenile, notify, panel: screen.getByRole('region', { name: ad }) };
}
const yazanlar = (ist: Istek[]) => ist.filter((i) => i.method !== 'GET');

describe('KilitKapisi', () => {
  afterEach(() => { vi.unstubAllGlobals(); });

  it('K2: not boşken (ya da yalnız boşluk) "Picture lock ver" devre dışı ve nedeni görünür; çizim ve yeniden çizim hiçbir istek göndermez', async () => {
    const ist = sahteFetch();
    const { panel, rerender } = ciz(2, udYap(kilit('ok'), kilit('yok')));
    const ver = within(panel).getByRole('button', { name: 'Picture lock ver' });
    expect(ver).toBeDisabled();
    expect(ver).toHaveAccessibleDescription('Not olmadan kilitlenmez: yönetmenin sözünü yazın.');
    await userEvent.type(within(panel).getByLabelText('Yönetmenin sözü'), '   ');
    expect(ver).toBeDisabled();
    rerender(<KilitKapisi tur={2} slug="f" durum={null} ud={udYap(kilit('ok'), kilit('yok'))} udHata={null} onUdYenile={vi.fn()} notify={vi.fn()} />);
    expect(ist).toEqual([]);
  });

  it('K2: notla tıklama tek POST /approvals/picture-lock {note}; istek sürerken düğmeler kilitli (çift gönderim yok); sonra uretim-durum yeniden okunur', async () => {
    let birak: () => void = () => undefined;
    const ist = sahteFetch(() => new Promise((r) => { birak = () => r({ govde: { ok: true } }); }));
    const { panel, onUdYenile } = ciz(2, udYap(kilit('ok'), kilit('yok')));
    await userEvent.type(within(panel).getByLabelText('Yönetmenin sözü'), ' Kesim tamam ');
    const ver = within(panel).getByRole('button', { name: 'Picture lock ver' });
    await userEvent.click(ver);
    expect(ver).toBeDisabled();
    expect(within(panel).getByRole('status')).toHaveTextContent('Gönderiliyor…');
    await userEvent.click(ver);
    birak();
    await waitFor(() => expect(onUdYenile).toHaveBeenCalledTimes(1));
    expect(yazanlar(ist)).toEqual([{ method: 'POST', url: '/api/projects/f/approvals/picture-lock', govde: { note: 'Kesim tamam' } }]);
    expect(within(panel).getByLabelText('Yönetmenin sözü')).toHaveValue('');
  });

  it('sunucu 409/422 metni kutunun içinde görünür (yalnız bildirim değil) ve durum yeniden okunur', async () => {
    sahteFetch(() => ({ status: 409, govde: { detail: 'edit.json klipleri boş: picture lock verilemez' } }));
    const { panel, notify, onUdYenile } = ciz(2, udYap(kilit('ok'), kilit('yok')));
    await userEvent.type(within(panel).getByLabelText('Yönetmenin sözü'), 'Kilitle');
    await userEvent.click(within(panel).getByRole('button', { name: 'Picture lock ver' }));
    expect(await within(panel).findByRole('alert')).toHaveTextContent('edit.json klipleri boş: picture lock verilemez');
    expect(notify).toHaveBeenCalledWith('edit.json klipleri boş: picture lock verilemez');
    expect(onUdYenile).toHaveBeenCalledTimes(1);
    expect(within(panel).getByLabelText('Yönetmenin sözü')).toHaveValue('Kilitle');
  });

  it('sunucunun kilit_uyarisi kutuda gösterilir', async () => {
    sahteFetch(() => ({ govde: { kilit_uyarisi: 'Onay kaydedildi ancak kilit geçmişi güncellenemedi' } }));
    const { panel } = ciz(1, udYap(kilit('yok')));
    await userEvent.type(within(panel).getByLabelText('Yönetmenin sözü'), 'Tahta tamam');
    await userEvent.click(within(panel).getByRole('button', { name: 'Ön prodüksiyonu onayla' }));
    expect(await within(panel).findByText(/kilit geçmişi güncellenemedi/)).toBeInTheDocument();
  });

  it('K2 kilitliyken "Picture lock\'u kaldır" önce neyin eskimiş görüneceğini sorar; Vazgeç yazmaz; onay tek DELETE gönderir', async () => {
    const ist = sahteFetch();
    const { panel, onUdYenile } = ciz(2, udYap(kilit('ok'), kilit('ok', { kaynak: 'yonetmen', zaman: '2026-12-01T10:00', not: 'Kesim tamam' })));
    expect(panel).toHaveTextContent('Kayıt: onaylı, kilitli · yönetmen · 2026-12-01T10:00');
    expect(panel).toHaveTextContent('Yönetmenin sözü: Kesim tamam');
    expect(within(panel).queryByRole('button', { name: 'Picture lock ver' })).toBeNull();
    await userEvent.click(within(panel).getByRole('button', { name: "Picture lock'u kaldır" }));
    const soru = within(panel).getByRole('alertdialog', { name: "Picture lock'u kaldır" });
    expect(soru).toHaveAccessibleDescription(/eskimiş görünür/);
    expect(soru).toHaveTextContent('Picture lock kaydı kaldırılacak. Dosyalar ve diğer onaylar silinmez.');
    expect(soru).toHaveTextContent('10 Skor, 11 Ses & miks, 12 Master ve 13 Teslim\'de çıktısı olan adımlar eskimiş görünür.');
    await userEvent.click(within(soru).getByRole('button', { name: 'Vazgeç' }));
    expect(ist).toEqual([]);
    await userEvent.click(within(panel).getByRole('button', { name: "Picture lock'u kaldır" }));
    await userEvent.click(within(panel).getByRole('button', { name: 'Evet, kilidi kaldır' }));
    await waitFor(() => expect(onUdYenile).toHaveBeenCalledTimes(1));
    expect(yazanlar(ist)).toEqual([{ method: 'DELETE', url: '/api/projects/f/approvals/picture-lock', govde: undefined }]);
  });

  it('K1 yokken "Ön prodüksiyonu onayla" POST /approvals/storyboard {note}', async () => {
    const ist = sahteFetch();
    const { panel } = ciz(1, udYap(kilit('yok')));
    expect(within(panel).queryByRole('button', { name: 'Onayı kaldır' })).toBeNull();
    await userEvent.type(within(panel).getByLabelText('Yönetmenin sözü'), 'Tahta tamam');
    await userEvent.click(within(panel).getByRole('button', { name: 'Ön prodüksiyonu onayla' }));
    await waitFor(() => expect(yazanlar(ist)).toEqual([{ method: 'POST', url: '/api/projects/f/approvals/storyboard', govde: { note: 'Tahta tamam' } }]));
  });

  it('K1 kaldırma sorusu pilotun yeniden onaylamayacağını ve çekmeyeceğini söyler; kısa {geri_alindi} yanıtında da durum yeniden okunur', async () => {
    const ist = sahteFetch(() => ({ govde: { geri_alindi: 'storyboard' } }));
    const { panel, onUdYenile } = ciz(1, udYap(kilit('ok', { kaynak: 'yonetmen' })));
    expect(panel).toHaveTextContent('Onayı kaldırırsanız otomatik pilot onayı kendiliğinden yeniden vermez ve siz yeniden onaylayana kadar çekim yapmaz.');
    await userEvent.click(within(panel).getByRole('button', { name: 'Onayı kaldır' }));
    const soru = within(panel).getByRole('alertdialog');
    expect(soru).toHaveTextContent('Storyboard onayı kaldırılacak. Dosyalar ve diğer onaylar (keyframe, niyet, senaryo…) silinmez.');
    expect(soru).not.toHaveTextContent(/onay silinmez/);
    expect(soru).toHaveTextContent('7 Çekim, 8 Dailies ve 9 Kurgu\'da çıktısı olan adımlar eskimiş görünür');
    expect(soru).toHaveTextContent('Otomatik pilot onayı yeniden vermez ve siz yeniden onaylayana kadar çekim başlatmaz.');
    await userEvent.click(within(soru).getByRole('button', { name: 'Evet, onayı kaldır' }));
    await waitFor(() => expect(onUdYenile).toHaveBeenCalledTimes(1));
    expect(yazanlar(ist)).toEqual([{ method: 'DELETE', url: '/api/projects/f/approvals/storyboard', govde: undefined }]);
  });

  it('K1 pilot önerisi (otomatik): "otomatik (pilot önerisi)", onaylama ve kaldırma ikisi de sunulur', () => {
    sahteFetch();
    const { panel } = ciz(1, udYap(kilit('otomatik', { kaynak: 'otomatik', zaman: '2026-12-01T09:00' })));
    expect(panel).toHaveTextContent('Kayıt: otomatik (pilot önerisi) · otomatik pilot · 2026-12-01T09:00');
    expect(panel).toHaveTextContent('Pilot ön-onayladı; yönetmen onayı bekleniyor.');
    expect(within(panel).getByRole('button', { name: 'Ön prodüksiyonu onayla' })).toBeInTheDocument();
    expect(within(panel).getByRole('button', { name: 'Onayı kaldır' })).toBeInTheDocument();
  });

  it.each([
    ['uç yok (null)', null, '404'],
    ['okuma hatası (eski veri dursa da)', udYap(kilit('ok')), 'ağ yok'],
    ['kilit alanı okunamadı', udYap(null), null],
    ['tanınmayan kilit durumu', udYap(kilit('garip')), null],
  ])('durum bilinmiyorsa (%s): "bilinmiyor", yazma düğmesi ve not kutusu yok; "Yeniden dene" yalnız okur', async (_ad, ud, hata) => {
    const ist = sahteFetch();
    const { panel, onUdYenile } = ciz(1, ud, hata);
    expect(panel).toHaveTextContent('Kayıt: bilinmiyor');
    expect(panel).toHaveTextContent('Kilit durumu bilinmiyor');
    expect(within(panel).queryByLabelText('Yönetmenin sözü')).toBeNull();
    expect(within(panel).getAllByRole('button').map((b) => b.textContent)).toEqual(['Yeniden dene']);
    await userEvent.click(within(panel).getByRole('button', { name: 'Yeniden dene' }));
    expect(onUdYenile).toHaveBeenCalledTimes(1);
    expect(ist).toEqual([]);
  });
});
