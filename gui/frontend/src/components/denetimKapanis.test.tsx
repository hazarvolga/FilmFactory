import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { apiFetch } from '../api';
import { BriefForm } from './BriefForm';
import { StoryPanel } from './StoryPanel';

afterEach(() => { vi.unstubAllGlobals(); });

const yanit = (govde: unknown) => ({ ok: true, status: 200, statusText: '', text: async () => JSON.stringify(govde) }) as Response;
const hikaye = (metin: string) => ({
  anlatim: { var: true, karakter: 10 }, sinopsis: { durum: 'taslak', model: '', zaman: '', onay: null, karakter: metin.length },
  senaryo: { durum: 'yok', sahne: 0, detayli: 0, model: '', zaman: '', onay: null, kaynak: '' },
  sinopsis_metin: metin, sahneler: [], yeni_oneriler: [],
});

describe('StoryPanel: arka plan yenilemesi kaydedilmemiş sinopsisi ezmez', () => {
  it('kullanıcı düzenlerken refreshTick gelirse metin korunur; düzenleme yoksa sunucu metni gelir', async () => {
    let sunucu = 'İlk taslak.';
    vi.stubGlobal('fetch', vi.fn(async () => yanit(hikaye(sunucu))));
    const ortak = { slug: 'f', anlatim: 'x', notify: vi.fn(), trigger: 0, onAddEntity: vi.fn(), onGoContinuity: vi.fn(), tabIstegi: { tab: 'sinopsis' as const, n: 1 } };
    const { rerender } = render(<StoryPanel {...ortak} refreshTick={0} />);
    const alan = await screen.findByLabelText('Sinopsis');
    await waitFor(() => expect(alan).toHaveValue('İlk taslak.'));
    await userEvent.type(alan, ' Benim eklemem.');
    sunucu = 'Sunucudan yeni metin.';
    rerender(<StoryPanel {...ortak} refreshTick={1} />);
    await act(async () => { await Promise.resolve(); });
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalledTimes(2));
    expect(screen.getByLabelText('Sinopsis')).toHaveValue('İlk taslak. Benim eklemem.');
  });
});

const SABLON = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak):\n';

describe('BriefForm: anlatım kaydı tek uçuşlu', () => {
  it('uçuştayken gelen ikinci kayıt aynı anda PUT atmaz; bittikten sonra son metin bir kez yazılır', async () => {
    const puts: string[] = [];
    let bitir: () => void = () => undefined;
    vi.stubGlobal('fetch', vi.fn(async (_u: string, init?: RequestInit) => {
      if (init?.method === 'PUT') {
        puts.push(JSON.parse(String(init.body)).metin);
        if (puts.length === 1) await new Promise<void>((r) => { bitir = r; });
      }
      return yanit({ ok: true });
    }));
    const { rerender } = render(<BriefForm slug="f" briefMd={SABLON} anlatim="bir" savedAnlatim="" onChange={() => {}} onAnlatim={() => {}} notify={vi.fn()} />);
    await userEvent.click(screen.getByRole('button', { name: 'Kaydet' }));
    // Kayıt sürerken metin değişir: gecikmeli otomatik kayıt tetiklenir ama ikinci PUT uçuş bitene dek bekler.
    rerender(<BriefForm slug="f" briefMd={SABLON} anlatim="bir iki" savedAnlatim="" onChange={() => {}} onAnlatim={() => {}} notify={vi.fn()} />);
    await act(async () => { await new Promise((r) => setTimeout(r, 900)); });
    expect(puts).toEqual(['bir']);
    await act(async () => { bitir(); });
    await waitFor(() => expect(puts).toEqual(['bir', 'bir iki']));
  });
});

describe('apiFetch başlıkları', () => {
  it('çağıranın başlığı verilince varsayılan Content-Type silinmez', async () => {
    const f = vi.fn(async () => yanit({}));
    vi.stubGlobal('fetch', f);
    await apiFetch('/x', { method: 'POST', headers: { 'X-Ek': '1' }, body: '{}' });
    const h = (f.mock.calls[0] as unknown as [string, RequestInit])[1].headers as Headers;
    expect(h.get('Content-Type')).toBe('application/json');
    expect(h.get('X-Ek')).toBe('1');
  });
});
