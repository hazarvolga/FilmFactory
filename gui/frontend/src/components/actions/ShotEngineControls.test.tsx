import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { StoryboardData } from '../../types';
import { ShotEngineControls } from './ShotEngineControls';
import { secimYap } from '../../test-utils/select';

const { subscribeJobLogsMock } = vi.hoisted(() => ({
  subscribeJobLogsMock: vi.fn(),
}));

vi.mock('../../api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api')>();
  return {
    ...actual,
    subscribeJobLogs: subscribeJobLogsMock,
  };
});

function makeStoryboard(): StoryboardData {
  return {
    slug: 'demo-film',
    aspect: '9:16',
    aspect_specs: {
      keyframe_res: '768x1344',
      keyframe_taslak_res: '384x640',
      master_res: '1080x1920',
      master_preset: 'vertical',
      preview_res: '540x960',
    },
    fps: 24,
    shots: [],
    boards: [],
    animatics: [],
  };
}

afterEach(() => {
  vi.unstubAllGlobals();
  subscribeJobLogsMock.mockReset();
});

describe('ShotEngineControls', () => {
  it('sahne3d PATCH hatasında unhandled rejection fırlatmadan notify çağırır', async () => {
    const notify = vi.fn();
    const onUpdated = vi.fn();
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({
        ok: false,
        status: 500,
        statusText: 'Internal Server Error',
        text: async () => JSON.stringify({ detail: 'Sunucu 3B parametreyi reddetti' }),
      }) as Response),
    );

    render(
      <ShotEngineControls
        slug="demo-film"
        shotId="sc01_sh01"
        engine="kod"
        kodSablon="sahne3d"
        sahne3d={{ kamera: 'orbit', ortam: 'gece_sis', suru_sayisi: 1 }}
        showTemplateSelect
        notify={notify}
        onUpdated={onUpdated}
      />,
    );

    const kameraSelect = screen.getByLabelText('sc01_sh01 3B kamera');
    await secimYap(userEvent, kameraSelect, 'dolly');

    await waitFor(() => {
      expect(notify).toHaveBeenCalledWith('Sunucu 3B parametreyi reddetti');
    });
    expect(onUpdated).not.toHaveBeenCalled();
  });

  it('geçersiz anim_baslangic_s değerinde API çağırmaz ve notify ile uyarır', async () => {
    const notify = vi.fn();
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);

    render(
      <ShotEngineControls
        slug="demo-film"
        shotId="sc01_sh01"
        engine="kod"
        kodSablon="sahne3d"
        sahne3d={{ kamera: 'orbit' }}
        showTemplateSelect
        notify={notify}
        onUpdated={vi.fn()}
      />,
    );

    const animInput = screen.getByLabelText('sc01_sh01 animasyon başlangıç saniyesi');
    fireEvent.change(animInput, { target: { value: '9999' } });
    fireEvent.blur(animInput);

    await waitFor(() => {
      expect(notify).toHaveBeenCalled();
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('duration_s ve yazi alanlarını PATCH /shots/:id/meta ile kaydeder ve yazi: true ile kod/render tetikler', async () => {
    const notify = vi.fn();
    const onUpdated = vi.fn();
    const unsub = vi.fn();
    subscribeJobLogsMock.mockReturnValue(unsub);

    const calls: { url: string; method: string; body: Record<string, unknown> }[] = [];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: string | URL, init?: RequestInit) => {
        const url = String(input);
        const body = init?.body ? JSON.parse(String(init.body)) : {};
        calls.push({ url, method: init?.method || 'GET', body });
        if (url.endsWith('/kod/render')) {
          return {
            ok: true,
            status: 200,
            text: async () => JSON.stringify(body.dry_run ? { dry_run: true, confirm_token: 'tok-yazi' } : { job_id: 'job-yazi-1' }),
          } as Response;
        }
        return {
          ok: true,
          status: 200,
          text: async () => JSON.stringify({ storyboard: makeStoryboard() }),
        } as Response;
      }),
    );

    const { rerender, unmount } = render(
      <ShotEngineControls
        slug="demo-film"
        shotId="sc01_sh01"
        engine="h3"
        durationS={3.5}
        yazi={null}
        showTemplateSelect
        notify={notify}
        onUpdated={onUpdated}
      />,
    );

    // 1) duration_s update
    const durInput = screen.getByLabelText('sc01_sh01 plan süresi (sn)');
    await userEvent.clear(durInput);
    await userEvent.type(durInput, '5.5');
    fireEvent.blur(durInput);

    await waitFor(() => {
      expect(calls).toContainEqual({
        url: '/api/projects/demo-film/shots/sc01_sh01/meta',
        method: 'PATCH',
        body: { duration_s: 5.5 },
      });
    });

    // 2) yazi save
    const baslikInput = screen.getByLabelText('sc01_sh01 yazı başlığı');
    const altInput = screen.getByLabelText('sc01_sh01 alt yazı');
    const konumSelect = screen.getByLabelText('sc01_sh01 yazı konumu');

    await userEvent.type(baslikInput, 'MERIDIAN TOWER');
    await userEvent.type(altInput, '48 Kat · Karma Yapı');
    await secimYap(userEvent, konumSelect, 'sag');
    await userEvent.click(screen.getByRole('button', { name: /Yazıyı kaydet/i }));

    await waitFor(() => {
      expect(calls).toContainEqual({
        url: '/api/projects/demo-film/shots/sc01_sh01/meta',
        method: 'PATCH',
        body: {
          yazi: {
            baslik: 'MERIDIAN TOWER',
            alt: '48 Kat · Karma Yapı',
            konum: 'sag',
          },
        },
      });
    });

    // 3) rerender with yazi set and trigger yazi render
    rerender(
      <ShotEngineControls
        slug="demo-film"
        shotId="sc01_sh01"
        engine="h3"
        durationS={5.5}
        yazi={{ baslik: 'MERIDIAN TOWER', alt: '48 Kat · Karma Yapı', konum: 'sag' }}
        showTemplateSelect
        notify={notify}
        onUpdated={onUpdated}
      />,
    );

    const yaziRenderBtn = screen.getByRole('button', { name: /Yazı bindirmesi üret/i });
    await userEvent.click(yaziRenderBtn);
    // Paket1 G1: önce denetim (dry-run), iş onay penceresindeki "Başlat" ile başlar
    await userEvent.click(await screen.findByRole('button', { name: 'Başlat' }));

    await waitFor(() => {
      expect(calls).toContainEqual({
        url: '/api/projects/demo-film/kod/render',
        method: 'POST',
        body: {
          plan: 'sc01_sh01',
          yazi: true,
          dry_run: false,
          confirm_token: 'tok-yazi',
        },
      });
    });
    expect(subscribeJobLogsMock).toHaveBeenCalledWith('job-yazi-1', expect.any(Function));

    // 4) unmount closes SSE stream
    unmount();
    expect(unsub).toHaveBeenCalledTimes(1);
  });

  it('Blender seçeneği motoru "blender" olarak kaydeder ve H3/Kod düğmeleri seçili görünmez', async () => {
    const notify = vi.fn();
    const onUpdated = vi.fn();
    const f = vi.fn(async (_u: string | URL, _i?: RequestInit) => ({
      ok: true, status: 200, statusText: 'OK', text: async () => JSON.stringify({ storyboard: {} }),
    }) as Response);
    vi.stubGlobal('fetch', f);
    render(<ShotEngineControls slug="demo-film" shotId="sc01_sh01" engine="blender" notify={notify} onUpdated={onUpdated} />);
    expect(screen.getByRole('button', { name: 'Blender ile üret' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'AI ile üret' })).toHaveAttribute('aria-pressed', 'false');
    expect(screen.getByRole('button', { name: 'Kodla üret' })).toHaveAttribute('aria-pressed', 'false');
    await userEvent.click(screen.getByRole('button', { name: 'Kodla üret' }));
    await userEvent.click(screen.getByRole('button', { name: 'Blender ile üret' }));   // zaten seçili: istek göndermez
    const govdeler = f.mock.calls.filter(([, i]) => i?.method === 'PATCH').map(([, i]) => JSON.parse(String(i?.body)));
    expect(govdeler).toEqual([{ engine: 'kod' }]);
  });
  it('Blender planında süre kendi düğmesiyle kaydedilir; yazı alanları gösterilmez, "Yazı başlığı boş olamaz" çıkmaz', async () => {
    const notify = vi.fn();
    const onUpdated = vi.fn();
    const f = vi.fn(async (_u: string | URL, _i?: RequestInit) => ({
      ok: true, status: 200, statusText: 'OK', text: async () => JSON.stringify({ storyboard: {} }),
    }) as Response);
    vi.stubGlobal('fetch', f);
    render(<ShotEngineControls slug="demo-film" shotId="sc01_sh02" engine="blender" durationS={5} notify={notify} onUpdated={onUpdated} />);
    expect(screen.queryByLabelText('sc01_sh02 yazı başlığı')).toBeNull();
    expect(screen.queryByRole('button', { name: /Yazıyı kaydet/i })).toBeNull();
    const sure = screen.getByLabelText('sc01_sh02 plan süresi (sn)');
    await userEvent.clear(sure);
    await userEvent.type(sure, '5.25');
    await userEvent.click(screen.getByRole('button', { name: 'sc01_sh02 plan süresini kaydet' }));   // blur + düğme: tek istek
    await waitFor(() => expect(onUpdated).toHaveBeenCalled());
    const govdeler = f.mock.calls.filter(([, i]) => i?.method === 'PATCH').map(([, i]) => JSON.parse(String(i?.body)));
    expect(govdeler).toEqual([{ duration_s: 5.25 }]);
    expect(notify).toHaveBeenCalledWith('sc01_sh02 plan süresi 5.25 sn olarak kaydedildi.');
    expect(notify).not.toHaveBeenCalledWith(expect.stringMatching(/Yazı başlığı boş/));
  });

  it('Enter süreyi kaydeder; AI planında yazı alanları ve boş başlık uyarısı eskisi gibi çalışır', async () => {
    const notify = vi.fn();
    const f = vi.fn(async (_u: string | URL, _i?: RequestInit) => ({
      ok: true, status: 200, statusText: 'OK', text: async () => JSON.stringify({ storyboard: {} }),
    }) as Response);
    vi.stubGlobal('fetch', f);
    render(<ShotEngineControls slug="demo-film" shotId="sc01_sh01" engine="h3" durationS={5} notify={notify} onUpdated={vi.fn()} />);
    const sure = screen.getByLabelText('sc01_sh01 plan süresi (sn)');
    await userEvent.clear(sure);
    await userEvent.type(sure, '6{Enter}');
    await waitFor(() => expect(f).toHaveBeenCalled());
    expect(JSON.parse(String(f.mock.calls[0][1]?.body))).toEqual({ duration_s: 6 });
    expect(screen.getByLabelText('sc01_sh01 yazı başlığı')).toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: /Yazıyı kaydet/i }));
    expect(notify).toHaveBeenCalledWith('Yazı başlığı boş olamaz.');
  });
});
