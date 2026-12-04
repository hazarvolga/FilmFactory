import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CekimKuyrukView } from './CekimKuyrukView';
import type { ProjectState } from '../types';

const STATE = { slug: 'demo', title: 'Demo', aspect: '16:9', aspect_specs: { keyframe_res: '1344x768', master_res: '3840x2160' }, fps: 24, territory: ['TR'],
  h3_lisans_kabul: false, gui_stages: [], skipped_stages: [], gpu_hours_total: 0, brief_gate_error: '', h3_gate_error: '' } as unknown as ProjectState;

type Cagri = { url: string; body: Record<string, unknown> };

function kur(motorlar: string[], ozel: (url: string, body: Record<string, unknown>) => unknown | undefined) {
  const sb = { slug: 'demo', aspect: '16:9', aspect_specs: STATE.aspect_specs, fps: 24, boards: [], animatics: [],
    continuity_options: { locations: [], objects: [], characters: [] },
    shots: motorlar.map((m, i) => ({ id: `sc01_sh0${i + 1}`, engine: m, purpose: `Plan ${i + 1}`, candidates: [], props: [], characters: [], location: '' })) };
  const cagrilar: Cagri[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL, init?: RequestInit) => {
    const url = String(input);
    const body = init?.body ? JSON.parse(String(init.body)) : {};
    if (init?.method === 'POST') cagrilar.push({ url, body });
    const cevap = (b: unknown) => ({ ok: true, status: 200, text: async () => JSON.stringify(b) }) as Response;
    const o = ozel(url, body);
    if (o !== undefined) return cevap(o);
    if (url.endsWith('/storyboard')) return cevap(sb);
    if (url.endsWith('/dailies')) return cevap({ groups: [] });
    if (url.includes('/api/queue')) return cevap({ items: [], pending_minutes: 0 });
    if (url.includes('quality-policy')) return cevap({ prova_katman: 'kilit', prova_adim: 8 });
    if (url.includes('cloud-apis')) return cevap({ providers: [] });
    return cevap({});
  }));
  render(<CekimKuyrukView slug="demo" projectState={STATE} telemetry={null} notify={vi.fn()} />);
  return cagrilar;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('Çekim sayfası: onaylı işler (Paket1)', () => {
  it('Tüm kod planları önce denetlenir, Başlat belirteçle gerçek render ister', async () => {
    const cagrilar = kur(['kod'], (url, body) => (url.endsWith('/kod/render')
      ? (body.dry_run ? { dry_run: true, ok: true, confirm_token: 'tok-k', estimate: 'CPU / HTML Canvas · GPU kullanmaz · 1080p' } : { ok: true, job_id: 'j-k' })
      : undefined));
    fireEvent.click(await screen.findByRole('button', { name: /Tüm Kod Planlarını Üret/ }));
    await screen.findByRole('dialog', { name: /onayi/ });
    const kod = () => cagrilar.filter((c) => c.url.endsWith('/kod/render')).map((c) => c.body);
    expect(kod()).toEqual([{ dry_run: true }]);
    fireEvent.click(screen.getByRole('button', { name: 'Başlat' }));
    await waitFor(() => expect(kod()).toHaveLength(2));
    expect(kod()[1]).toEqual({ dry_run: false, confirm_token: 'tok-k' });
  });

  it('Bulutla Çek önce ücret uyarısını gösterir, Başlat belirteçle ücretli işi başlatır', async () => {
    const cagrilar = kur(['h3'], (url, body) => {
      if (url.includes('cloud-apis')) return { providers: [{ id: 'google_ai', name: 'Gemini', configured: true }] };
      if (url.endsWith('/shoot/cloud')) {
        return body.dry_run
          ? { dry_run: true, ok: true, confirm_token: 'tok-b', provider: 'google_ai', shot_id: null, plan_sayisi: 1, ucretli: true, uyari: 'Bu iş bulut sağlayıcısında ücretlendirilir.' }
          : { ok: true, job_id: 'j-b' };
      }
      return undefined;
    });
    fireEvent.click(await screen.findByRole('button', { name: 'Bulutla Çek' }));
    const pencere = await screen.findByRole('dialog', { name: /onayi/ });
    expect(pencere.textContent).toContain('ücretlendirilir');
    expect(pencere.textContent).toContain('1 plan');
    const bulut = () => cagrilar.filter((c) => c.url.endsWith('/shoot/cloud')).map((c) => c.body);
    expect(bulut()).toEqual([{ provider: 'google_ai', shot_id: null, dry_run: true }]);
    fireEvent.click(screen.getByRole('button', { name: 'Başlat' }));
    await waitFor(() => expect(bulut()).toHaveLength(2));
    expect(bulut()[1]).toEqual({ provider: 'google_ai', shot_id: null, dry_run: false, confirm_token: 'tok-b' });
  });
});
