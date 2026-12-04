import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { PilotYaniti } from './api';
import { KararOdasi } from './KararOdasi';

const NEDEN = 'Bellek yetmiyor: boş 15.2 GB (en az 24 GB); MLX-Serve 11.7 GB. RAM / Modelleri Boşalt ile boşaltıp yeniden deneyin.';

const YANIT = {
  pilot: {
    durum: 'bekliyor', adim: 'cekim', karar: null, sor: [], gecmis: [], uyarilar: [], teslim: null,
    son_hata: null, bekleme_nedeni: NEDEN,
  },
  omurga: {
    adimlar: [
      { id: 'temel', ad: 'Temel bilgiler', durum: 'gecti', ekran: 1 },
      { id: 'cekim', ad: 'Çekim', durum: 'bekliyor', ekran: 7 },
    ],
    siradaki: 'cekim',
    kip: 'otomatik',
  },
  ekranlar: { '1': 'Başlangıç', '7': 'Çekim' },
  karar_verisi: null,
} as unknown as PilotYaniti;

afterEach(() => { vi.restoreAllMocks(); });

/** Paket1 G5: bellek yetmeyince pilot 'bekliyor' durumundadır; eski Karar Odası bunu teslim ya da hata sanmaz. */
describe('KararOdasi bellek beklemesi', () => {
  it('bekleme nedenini gösterir, Teslim hazır demez, Yeniden dene ve Durdur sunar', async () => {
    vi.stubGlobal('fetch', vi.fn<typeof fetch>(async (input) => {
      const url = String(input);
      if (url === '/api/queue') return new Response(JSON.stringify({ items: [], pending_minutes: 0 }));
      if (url === '/api/jobs') return new Response(JSON.stringify({ jobs: [] }));
      return new Response(JSON.stringify(YANIT), { headers: { 'Content-Type': 'application/json' } });
    }));
    render(<KararOdasi slug="test-001" />);
    fireEvent.click(await screen.findByRole('tab', { name: 'Kararlar' }));
    expect(await screen.findByRole('button', { name: 'Yeniden dene' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Durdur' })).toBeInTheDocument();
    expect(screen.queryByText('Teslim hazır')).toBeNull();
    expect(screen.getAllByText(NEDEN).length).toBeGreaterThan(0);
  });
});
