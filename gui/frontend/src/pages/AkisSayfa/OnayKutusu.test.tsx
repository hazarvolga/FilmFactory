import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { SayfaAdim } from '../../lib/akisSayfa';
import { onayGerekli } from '../../lib/akisSayfa';
import { OnayKutusu } from './OnayKutusu';

const adim = (id: string, durum: SayfaAdim['durum'] = 'bekleniyor', ek: Partial<SayfaAdim> = {}): SayfaAdim => ({
  id, ad: id === 'senaryo' ? 'Senaryo' : 'Ton ve stil', aciklama: '', durum, ozet: `${id} özeti`,
  bagli_adimlar: [], sert_kapi: false, kilit: 'sirali', hedef: {}, eylem: 'x', onay: true, ...ek,
});

function stub(cevap: { ok?: boolean; status?: number; govde?: unknown } = {}) {
  const f = vi.fn(async (_u: string | URL, _i?: RequestInit) => {
    const ok = cevap.ok ?? true;
    return { ok, status: cevap.status ?? (ok ? 200 : 500), statusText: '', text: async () => JSON.stringify(cevap.govde ?? {}) } as Response;
  });
  vi.stubGlobal('fetch', f);
  return f;
}
const govde = (f: ReturnType<typeof stub>) => JSON.parse(String(f.mock.calls[0][1]?.body));

afterEach(() => vi.unstubAllGlobals());

describe('OnayKutusu', () => {
  it('mount ve yeniden çizimde hiç istek atmaz; özet ve uyarı görünür', () => {
    const f = stub();
    const { rerender } = render(<OnayKutusu slug="f" adim={adim('gorsel_kurallar')} onOnaylandi={() => undefined} />);
    rerender(<OnayKutusu slug="f" adim={adim('senaryo')} onOnaylandi={() => undefined} />);
    rerender(<OnayKutusu slug="f" adim={adim('gorsel_kurallar')} onOnaylandi={() => undefined} />);
    expect(f).not.toHaveBeenCalled();
    expect(screen.getByText(/Yönetmen kararı/)).toBeTruthy();
    expect(screen.getByText(/Neyi onaylıyorsunuz/)).toBeTruthy();
    expect(screen.getByRole('status').textContent).toBe('Not yok: onay notsuz kaydedilir.');
  });

  it('not boşken onay yine yapılır (not_ boş) ve onOnaylandi çağrılır', async () => {
    const f = stub();
    const bitti = vi.fn();
    render(<OnayKutusu slug="f" adim={adim('gorsel_kurallar')} onOnaylandi={bitti} />);
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    await waitFor(() => expect(bitti).toHaveBeenCalledTimes(1));
    expect(String(f.mock.calls[0][0])).toBe('/api/projects/f/akis/onay');
    expect(govde(f)).toEqual({ adim: 'gorsel_kurallar', not_: '' });
  });

  it('not yazılınca uyarı kalkar, gövdede kırpılmış metin gider', async () => {
    const f = stub();
    render(<OnayKutusu slug="f" adim={adim('gorsel_kurallar')} onOnaylandi={() => undefined} />);
    await userEvent.type(screen.getByLabelText('Yönetmen notu (isteğe bağlı)'), '  tamam  ');
    expect(screen.queryByRole('status')).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(1));
    expect(govde(f).not_).toBe('tamam');
  });

  it('çift tıklamada tek istek', async () => {
    let bitir: (r: Response) => void = () => undefined;
    const f = vi.fn(() => new Promise<Response>((r) => { bitir = r; }));
    vi.stubGlobal('fetch', f);
    render(<OnayKutusu slug="f" adim={adim('gorsel_kurallar')} onOnaylandi={() => undefined} />);
    const d = screen.getByRole('button', { name: 'Onayla' });
    await userEvent.dblClick(d);
    expect(f).toHaveBeenCalledTimes(1);
    expect((d as HTMLButtonElement).disabled).toBe(true);
    bitir({ ok: true, status: 200, statusText: '', text: async () => '{}' } as Response);
    await waitFor(() => expect((d as HTMLButtonElement).disabled).toBe(false));
  });

  it('422 iletisi görünür, düğme yeniden kullanılabilir', async () => {
    stub({ ok: false, status: 422, govde: { detail: [{ msg: 'x' }] } });
    const bitti = vi.fn();
    render(<OnayKutusu slug="f" adim={adim('gorsel_kurallar')} onOnaylandi={bitti} />);
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    const uyari = await screen.findByRole('alert');
    expect(uyari.textContent).not.toContain('[object Object]');
    expect(uyari.textContent?.length).toBeGreaterThan(5);
    expect((screen.getByRole('button', { name: 'Onayla' }) as HTMLButtonElement).disabled).toBe(false);
    expect(bitti).not.toHaveBeenCalled();
  });

  it('düz metin hata iletisi gösterilir', async () => {
    stub({ ok: false, status: 409, govde: { detail: 'Senaryo yok' } });
    render(<OnayKutusu slug="f" adim={adim('senaryo')} onOnaylandi={() => undefined} />);
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    expect((await screen.findByRole('alert')).textContent).toContain('Senaryo yok');
  });

  it('senaryo story onay ucuna gider', async () => {
    const f = stub();
    render(<OnayKutusu slug="f" adim={adim('senaryo')} onOnaylandi={() => undefined} />);
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(1));
    expect(String(f.mock.calls[0][0])).toBe('/api/projects/f/story/senaryo/approve');
    expect(govde(f)).toEqual({ not_: '' });
  });

  it('sırada adımda düğme pasif, neden yazılı', async () => {
    const f = stub();
    const simdi = { ...adim('gorsel_kurallar'), ad: 'Ton ve stil' };
    render(<OnayKutusu slug="f" adim={adim('senaryo', 'sirada')} simdi={simdi} onOnaylandi={() => undefined} />);
    const d = screen.getByRole('button', { name: 'Onayla' }) as HTMLButtonElement;
    expect(d.disabled).toBe(true);
    expect(screen.getByText('Önce: Ton ve stil')).toBeTruthy();
    await userEvent.click(d);
    expect(f).not.toHaveBeenCalled();
  });

  it('onayGerekli yalnız gorsel_kurallar ve senaryo için', () => {
    expect(onayGerekli(adim('gorsel_kurallar'))).toBe(true);
    expect(onayGerekli(adim('senaryo'))).toBe(true);
    expect(onayGerekli(adim('sahneler'))).toBe(false);
    expect(onayGerekli(adim('gorsel_kurallar', 'bekleniyor', { onay: false }))).toBe(false);
  });

  it('yapıldı adımda onaylı durum görünür, Onayla düğmesi ve Not yok yok; yeniden onay yalnız tıklamayla', async () => {
    const f = stub();
    render(<OnayKutusu slug="f" adim={adim('senaryo', 'yapildi')} onOnaylandi={() => undefined} />);
    expect(screen.getByRole('status').textContent).toBe('Onaylandı. Bu karar kayıtlı.');
    expect(screen.queryByRole('button', { name: 'Onayla' })).toBeNull();
    expect(screen.queryByText(/Not yok/)).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Yeniden onayla…' }));
    expect(screen.getByText('Yeniden onay önceki notun yerine geçer.')).toBeTruthy();
    expect(screen.getByLabelText('Yönetmen notu (isteğe bağlı)')).toBeTruthy();
    expect(f).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(1));
  });

  it('eskimiş ve bekleyen adım onaylanabilir kalır', () => {
    const { unmount } = render(<OnayKutusu slug="f" adim={adim('senaryo', 'eskimis')} onOnaylandi={() => undefined} />);
    expect((screen.getByRole('button', { name: 'Onayla' }) as HTMLButtonElement).disabled).toBe(false);
    unmount();
    render(<OnayKutusu slug="f" adim={adim('senaryo', 'bekleniyor')} onOnaylandi={() => undefined} />);
    expect((screen.getByRole('button', { name: 'Onayla' }) as HTMLButtonElement).disabled).toBe(false);
  });

  it('kilidi açık sırada adımda onay yapılabilir', async () => {
    const f = stub();
    render(<OnayKutusu slug="f" adim={adim('senaryo', 'sirada', { kilit: 'acik' })} simdi={adim('gorsel_kurallar')} onOnaylandi={() => undefined} />);
    const d = screen.getByRole('button', { name: 'Onayla' }) as HTMLButtonElement;
    expect(d.disabled).toBe(false);
    expect(screen.queryByText(/Önce:/)).toBeNull();
    await userEvent.click(d);
    await waitFor(() => expect(f).toHaveBeenCalledTimes(1));
  });

  it('yalnız boşluktan oluşan not için Not yok görünür ve gövde boş gider', async () => {
    const f = stub();
    render(<OnayKutusu slug="f" adim={adim('gorsel_kurallar')} onOnaylandi={() => undefined} />);
    await userEvent.type(screen.getByLabelText('Yönetmen notu (isteğe bağlı)'), '   ');
    expect(screen.getByRole('status').textContent).toBe('Not yok: onay notsuz kaydedilir.');
    await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(1));
    expect(govde(f).not_).toBe('');
  });

  describe('Onayı geri al', () => {
    const geriAl = () => screen.getByRole('button', { name: 'Onayı geri al' });
    const goster = (id: string, durum: SayfaAdim['durum'], bitti: () => void = () => undefined) =>
      render(<OnayKutusu slug="f" adim={adim(id, durum)} onOnaylandi={bitti} />);

    it('yalnız onaylı gorsel_kurallar adımında görünür', () => {
      stub();
      const { unmount } = goster('gorsel_kurallar', 'yapildi');
      expect(geriAl()).toBeTruthy();
      unmount();
      const b = goster('gorsel_kurallar', 'bekleniyor');
      expect(screen.queryByRole('button', { name: 'Onayı geri al' })).toBeNull();
      b.unmount();
      goster('senaryo', 'yapildi');
      expect(screen.queryByRole('button', { name: 'Onayı geri al' })).toBeNull();
    });

    it('ilk tıklama istek göndermez ve soruyu açar; Vazgeç kapatır, yine istek yok', async () => {
      const f = stub();
      goster('gorsel_kurallar', 'yapildi');
      await userEvent.click(geriAl());
      expect(screen.getByText('Onay geri alınsın mı? Adım yeniden sizden beklenecek.')).toBeTruthy();
      expect(f).not.toHaveBeenCalled();
      await userEvent.click(screen.getByRole('button', { name: 'Vazgeç' }));
      expect(screen.queryByText(/Onay geri alınsın mı/)).toBeNull();
      expect(f).not.toHaveBeenCalled();
    });

    it('Evet tek DELETE gönderir (uçuştayken pasif) ve onOnaylandi çağrılır', async () => {
      let bitir: (r: Response) => void = () => undefined;
      const f = vi.fn((_u: string | URL, _i?: RequestInit) => new Promise<Response>((r) => { bitir = r; }));
      vi.stubGlobal('fetch', f);
      const bitti = vi.fn();
      goster('gorsel_kurallar', 'yapildi', bitti);
      await userEvent.click(geriAl());
      const evet = screen.getByRole('button', { name: 'Evet, geri al' });
      await userEvent.click(evet);
      await userEvent.click(evet);
      expect(f).toHaveBeenCalledTimes(1);
      expect(String(f.mock.calls[0][0])).toBe('/api/projects/f/akis/onay/gorsel_kurallar');
      expect(f.mock.calls[0][1]?.method).toBe('DELETE');
      expect((evet as HTMLButtonElement).disabled).toBe(true);
      bitir({ ok: true, status: 200, statusText: '', text: async () => '{}' } as Response);
      await waitFor(() => expect(bitti).toHaveBeenCalledTimes(1));
    });

    it('hata role=alert ile görünür, onOnaylandi çağrılmaz', async () => {
      stub({ ok: false, status: 500, govde: { detail: 'Disk dolu' } });
      const bitti = vi.fn();
      goster('gorsel_kurallar', 'yapildi', bitti);
      await userEvent.click(geriAl());
      await userEvent.click(screen.getByRole('button', { name: 'Evet, geri al' }));
      expect((await screen.findByRole('alert')).textContent).toBeTruthy();
      expect(bitti).not.toHaveBeenCalled();
    });
  });
});

// Eski sekme rehber şeridinden (RehberSeridi) taşınan iki koruma.
describe('OnayKutusu: kaydedilmemiş form ve şablon kural korumaları', () => {
  it('gömülü formda kaydedilmemiş değişiklik varken onay kilitlenir ve neden yazılır', async () => {
    const f = stub();
    const { rerender } = render(<OnayKutusu slug="f" adim={adim('gorsel_kurallar')} kirli onOnaylandi={() => undefined} />);
    expect(screen.getByTestId('onay-kirli')).toHaveTextContent('Önce kaydedin');
    const dugme = screen.getByRole('button', { name: 'Onayla' });
    expect(dugme).toBeDisabled();
    await userEvent.click(dugme);
    expect(f).not.toHaveBeenCalled();
    rerender(<OnayKutusu slug="f" adim={adim('gorsel_kurallar')} kirli={false} onOnaylandi={() => undefined} />);
    expect(screen.queryByTestId('onay-kirli')).toBeNull();
    expect(screen.getByRole('button', { name: 'Onayla' })).toBeEnabled();
  });

  it('özet "şablon" diyorsa onay sorulur; vazgeçilirse istek gitmez, kabul edilirse gider', async () => {
    const f = stub();
    const soru = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
    try {
      render(<OnayKutusu slug="f" adim={adim('gorsel_kurallar', 'bekleniyor', { ozet: 'Kurallar şablon' })} onOnaylandi={() => undefined} />);
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      expect(soru).toHaveBeenCalledWith('Kurallar hâlâ şablon. Yine de onaylansın mı?');
      expect(f).not.toHaveBeenCalled();
      await userEvent.click(screen.getByRole('button', { name: 'Onayla' }));
      await waitFor(() => expect(f).toHaveBeenCalledTimes(1));
    } finally {
      soru.mockRestore();
    }
  });
});
