import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { LookDnaPanel } from './LookDnaPanel';

function makeState(kilitli: boolean) {
  return {
    var: true,
    kilitli,
    uyarilar: [],
    dna: {
      yonetmen_dili: { kamera_mizaci: 'locked frames', alan_derinligi: '' },
      dp_lens_kilidi: { en_boy_orani: '2.39:1', odak_araligi_mm: [35] },
      isik_profili: { ana_yon: '', kontrast_duzeyi: '', sicaklik_tanim: '', pratik_kaynaklar: [] },
      degismez_tokenlar: '',
      yasak_estetik: '',
    },
    sablon: {},
  };
}

describe('LookDnaPanel kilit açma akışı', () => {
  afterEach(() => { vi.restoreAllMocks(); });

  it('kilitliyken gerekçe boşsa Kilidi aç kapalıdır; gerekçe yazılıp tıklandığında POST /look-dna/unlock atar ve alanları açar', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith('/look-dna/unlock') && init?.method === 'POST') {
        return new Response(JSON.stringify(makeState(false)), { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      return new Response(JSON.stringify(makeState(true)), { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    const notify = vi.fn();
    render(<LookDnaPanel slug="deneme" notify={notify} />);

    const btn = await screen.findByRole('button', { name: 'Kilidi aç' });
    expect(btn).toBeDisabled();

    fireEvent.change(screen.getByLabelText('Kilidi açma gerekçesi'), { target: { value: 'Lens revizyonu' } });
    expect(btn).not.toBeDisabled();
    fireEvent.click(btn);

    await waitFor(() => expect(screen.getByRole('button', { name: 'Kaydet' })).toBeInTheDocument());
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/projects/deneme/look-dna/unlock',
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ neden: 'Lens revizyonu' }) }),
    );
    expect(notify).toHaveBeenCalledWith('Look DNA kilidi açıldı; değerler düzenlenebilir.');
  });
});
