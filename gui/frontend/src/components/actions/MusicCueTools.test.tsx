import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { CueItem } from '../../types';
import { secimYap } from '../../test-utils/select';
import { MusicCueTools } from './MusicCueTools';

const CUE = {
  id: '1M1', sahne: 's1', gorev: 'g', giris: 0, cikis: 8, bpm: null, meter: '4/4', keyscale: '', hit: [], vo: [],
  secili: null, maket: null,
  adaylar: [{ name: 'aday_s403.wav', rel_path: '06_ses/muzik/cues/1M1/aday_s403.wav', exists: true }],
} as unknown as CueItem;

afterEach(() => { vi.restoreAllMocks(); });

/** Paket1 G2: repaint önce denetlenir (dry-run belirteci); iş yalnız "Baslat" ile ve belirteçle başlar. */
describe('MusicCueTools repaint onayı', () => {
  it('Repaint yalnız dry-run ister, Baslat belirteçle gerçek isteği gönderir', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (_u, init) => {
      const body = JSON.parse(String(init?.body ?? '{}'));
      const yanit = body.dry_run
        ? { dry_run: true, ok: true, confirm_token: 'tok-r', tahmin: 'ACE-Step repaint · 2-4 sn' }
        : { ok: true, job_id: 'j-r' };
      return new Response(JSON.stringify(yanit), { status: 200, headers: { 'Content-Type': 'application/json' } });
    });
    render(<MusicCueTools slug="demo" cue={CUE} notify={vi.fn()} onMusic={vi.fn()} />);

    await secimYap(userEvent, screen.getByLabelText('Repaint adayi'), '06_ses/muzik/cues/1M1/aday_s403.wav');
    await userEvent.type(screen.getByLabelText('Baslangic saniyesi'), '2');
    await userEvent.type(screen.getByLabelText('Bitis saniyesi'), '4');
    await userEvent.click(screen.getByRole('button', { name: 'Repaint' }));

    const pencere = await screen.findByRole('dialog', { name: 'Repaint onayi' });
    expect(pencere.textContent).toContain('ACE-Step repaint · 2-4 sn');
    const govdeler = () => fetchMock.mock.calls
      .filter(([u]) => String(u).endsWith('/repaint'))
      .map(([, i]) => JSON.parse(String(i?.body ?? '{}')));
    expect(govdeler()).toEqual([{ dosya: '06_ses/muzik/cues/1M1/aday_s403.wav', bas: 2, son: 4, prompt: '', dry_run: true }]);

    await userEvent.click(screen.getByRole('button', { name: 'Baslat' }));
    await waitFor(() => expect(govdeler()).toHaveLength(2));
    expect(govdeler()[1]).toMatchObject({ bas: 2, son: 4, dry_run: false, confirm_token: 'tok-r' });
  });
});
