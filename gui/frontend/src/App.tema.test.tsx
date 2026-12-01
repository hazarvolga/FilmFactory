import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from './App';

class SahteEventSource {
  addEventListener() {}
  close() {}
}

function kabuk(): HTMLElement {
  const el = document.querySelector('.app-shell');
  if (!el) throw new Error('app-shell yok');
  return el as HTMLElement;
}

beforeEach(() => {
  window.localStorage.clear();
  window.location.hash = '';
  vi.stubGlobal('EventSource', SahteEventSource);
  vi.stubGlobal('fetch', vi.fn(async (input: string | URL) => {
    const url = String(input);
    const govde = url.endsWith('/api/projects') ? { projects: [] } : url.endsWith('/api/jobs') ? { jobs: [] }
      : url.endsWith('/api/system/doctor') ? { ok: true, items: [], ace_step_capabilities: { metin: true, cover: true, repaint: true, missing_fsq_reason: null } }
      : url.endsWith('/api/queue') ? { items: [] }
      : null;
    if (govde === null) return { ok: false, status: 404, text: async () => '{}' } as Response;
    return { ok: true, status: 200, text: async () => JSON.stringify(govde) } as Response;
  }));
});

afterEach(() => {
  document.body.classList.remove('tema-yeni');
  vi.unstubAllGlobals();
  window.localStorage.clear();
  window.location.hash = '';
});

describe('arayüz teması: kabuk sınıfı ve Kurulum anahtarı', () => {
  it('varsayılanda kabuk tema-yeni sınıfını taşır', async () => {
    render(<App />);
    await screen.findByRole('button', { name: 'Yeni' });
    expect(kabuk().classList.contains('tema-yeni')).toBe(true);
  });

  it('eski tercihinde tema-yeni sınıfı yoktur', async () => {
    window.localStorage.setItem('filmfactory.tema', 'eski');
    render(<App />);
    await screen.findByRole('button', { name: 'Eski' });
    expect(kabuk().classList.contains('tema-yeni')).toBe(false);
    expect(screen.getByRole('button', { name: 'Eski' }).getAttribute('aria-pressed')).toBe('true');
  });

  it('Kurulum anahtarı sınıfı yeniden yüklemeden değiştirir ve tercihi yazar', async () => {
    render(<App />);
    await userEvent.click(await screen.findByRole('button', { name: 'Eski' }));
    expect(kabuk().classList.contains('tema-yeni')).toBe(false);
    expect(window.localStorage.getItem('filmfactory.tema')).toBe('eski');
    expect(screen.getByRole('button', { name: 'Eski' }).getAttribute('aria-pressed')).toBe('true');
    await userEvent.click(screen.getByRole('button', { name: 'Yeni' }));
    expect(kabuk().classList.contains('tema-yeni')).toBe(true);
    expect(window.localStorage.getItem('filmfactory.tema')).toBe('yeni');
  });

  it('body de tema sınıfını taşır (portal ile body altına giden açılır listeler için)', async () => {
    render(<App />);
    await userEvent.click(await screen.findByRole('button', { name: 'Eski' }));
    expect(document.body.classList.contains('tema-yeni')).toBe(false);
    await userEvent.click(screen.getByRole('button', { name: 'Yeni' }));
    expect(document.body.classList.contains('tema-yeni')).toBe(true);
  });

  it('varsayılanda body tema-yeni sınıfını taşır, eski tercihinde taşımaz', async () => {
    const { unmount } = render(<App />);
    await screen.findByRole('button', { name: 'Yeni' });
    expect(document.body.classList.contains('tema-yeni')).toBe(true);
    unmount();
    window.localStorage.setItem('filmfactory.tema', 'eski');
    render(<App />);
    await screen.findByRole('button', { name: 'Eski' });
    expect(document.body.classList.contains('tema-yeni')).toBe(false);
  });

  it('kaldırılınca body sınıfı temizlenir', async () => {
    const { unmount } = render(<App />);
    await screen.findByRole('button', { name: 'Yeni' });
    expect(document.body.classList.contains('tema-yeni')).toBe(true);
    unmount();
    expect(document.body.classList.contains('tema-yeni')).toBe(false);
  });
});
