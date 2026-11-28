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
