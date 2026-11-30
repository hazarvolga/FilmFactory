import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { BriefForm } from './BriefForm';

const SABLON = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak):\n- Süre hedefi:\n';

function Sarmal({ baslangic = '' }: { baslangic?: string }) {
  return <BriefFormKapsa baslangic={baslangic} />;
}
import { useState } from 'react';
function BriefFormKapsa({ baslangic }: { baslangic: string }) {
  const [metin, setMetin] = useState(baslangic);
  return <BriefForm slug="film" briefMd={SABLON} anlatim={metin} onChange={() => {}} onAnlatim={setMetin} notify={vi.fn()} />;
}

describe('BriefForm anlatım otomatik kaydı', () => {
  it('yazmayı bırakınca anlatımı diske yazar (pilot onu okur)', async () => {
    const cagrilar: { url: string; method: string; body: unknown }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      cagrilar.push({ url, method: init?.method || 'GET', body: init?.body ? JSON.parse(String(init.body)) : undefined });
      return { ok: true, status: 200, text: async () => '{}' } as Response;
    }));
    render(<Sarmal />);
    await userEvent.type(screen.getByLabelText('Filmin anlatımı'), 'Yavru kedi fareyi kovalar.');
    await waitFor(() => expect(cagrilar.some((c) => c.method === 'PUT' && /brief\/anlatim$/.test(c.url))).toBe(true), { timeout: 2000 });
    const put = cagrilar.filter((c) => c.method === 'PUT').at(-1);
    expect(put?.body).toEqual({ metin: 'Yavru kedi fareyi kovalar.' });
  });

  it('boş ya da değişmemiş anlatımı yazmaz', async () => {
    const f = vi.fn(async () => ({ ok: true, status: 200, text: async () => '{}' } as Response));
    vi.stubGlobal('fetch', f);
    render(<Sarmal baslangic="Zaten kayıtlı." />);
    await new Promise((r) => setTimeout(r, 900));
    expect(f).not.toHaveBeenCalled();
  });
});

describe('BriefForm slug değişimi (P2-7)', () => {
  it('slug değişince eski filmin anlatımını yeni slug\'a PUT etmez', async () => {
    const f = vi.fn(async () => ({ ok: true, status: 200, text: async () => '{}' } as Response));
    vi.stubGlobal('fetch', f);
    const props = { briefMd: SABLON, onChange: () => {}, onAnlatim: () => {}, notify: vi.fn(), savedAnlatim: '' };
    const { rerender } = render(<BriefForm slug="eski" anlatim="" {...props} />);
    rerender(<BriefForm slug="yeni" anlatim="Eski filmin metni." {...props} />);
    await new Promise((r) => setTimeout(r, 1200));
    expect((f.mock.calls as unknown[][]).filter((c) => String(c[0]).includes('/yeni/'))).toHaveLength(0);
  });
});

describe('BriefForm sıkışık zorunlu alanlar', () => {
  const TEMEL = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak):\n- Süre hedefi:\n- Platform ve en-boy oranı:\n';
  const kur = () => render(
    <BriefForm slug="film" briefMd={TEMEL} anlatim="" section="temel" onChange={() => {}} onAnlatim={() => {}} notify={vi.fn()} />,
  );

  it('açıklama satırı yer kaplamaz; bilgi düğmesiyle açılır', async () => {
    kur();
    expect(screen.queryByText(/Bağlayıcı değil/)).toBeNull();
    await userEvent.click(screen.getByRole('button', { name: 'Süre hedefi açıklaması' }));
    expect(screen.getByRole('tooltip').textContent).toMatch(/Bağlayıcı değil/);
  });

  it('alan etiketi kutuya bağlı kalır ve seçenekler görünür', () => {
    kur();
    expect(screen.getByRole('textbox', { name: /^Süre hedefi/ }).tagName).toBe('INPUT');
    expect(screen.getByRole('button', { name: '10 sn' })).toBeTruthy();
  });

  it('Amaç tek satır yükseklikte başlar', () => {
    kur();
    expect(screen.getByRole('textbox', { name: /^Amaç/ }).getAttribute('rows')).toBe('1');
  });
});
