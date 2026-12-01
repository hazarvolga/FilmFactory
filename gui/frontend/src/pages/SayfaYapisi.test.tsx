import { render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { KurulumPage } from './KurulumPage';
import { PanoPage } from './PanoPage';
import { ProjelerPage } from './ProjelerPage';
import type { ProjectSummary } from '../types';

// Eski tema DOM kilidi: yeni yerleşim yalnız tema.css ile yapılır, bu yüzden
// .page > header.view-header > div(h1 + p) + div.actions-row yapısı kaymamalı.

const FILM = {
  slug: 'a', title: 'A', aspect: '16:9', fps: 24, shot_count: 1, take_count: 2, selected_takes_count: 1,
  current_stage: 'brief', brief_gate_error: '', h3_gate_error: '', disk_bytes: 1000,
} as unknown as ProjectSummary;

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, text: async () => JSON.stringify({ items: [] }) }) as Response));
});
afterEach(() => { vi.unstubAllGlobals(); });

function basligiDogrula(container: HTMLElement, baslik?: string): HTMLElement {
  const sayfa = container.firstElementChild as HTMLElement;
  expect(sayfa.tagName).toBe('DIV');
  expect(sayfa.className).toBe('page');
  const header = sayfa.firstElementChild as HTMLElement;
  expect(header.tagName).toBe('HEADER');
  expect(header.className).toBe('view-header');
  expect([...header.children].map((c) => `${c.tagName}.${c.className}`)).toEqual(['DIV.', 'DIV.actions-row']);
  const metin = header.children[0];
  expect([...metin.children].map((c) => `${c.tagName}.${c.className}`)).toEqual(['H1.view-title', 'P.view-subtitle']);
  if (baslik !== undefined) expect(metin.children[0].textContent).toBe(baslik);
  else expect(metin.children[0].textContent?.trim()).not.toBe('');
  return header.children[1] as HTMLElement;
}

describe('sayfa başlığı DOM yapısı (eski tema kilidi)', () => {
  it('Pano', async () => {
    const { container } = render(
      <PanoPage projects={[FILM]} jobs={[]} telemetry={null} onOpenFilm={vi.fn()} onNewFilm={vi.fn()}
        onAllProjects={vi.fn()} onProjectsChanged={vi.fn()} notify={vi.fn()} />,
    );
    await screen.findByText(/bekliyor/);
    const eylem = basligiDogrula(container, 'Pano');
    expect(eylem.getAttribute('style')).toBeNull();
    expect([...eylem.children].map((c) => c.textContent)).toEqual(['Yeni film']);
    expect(container.querySelector('.page > header + .cards-3')).not.toBeNull();
  });

  it('Projeler: eylem satırı satır içi stilini korur', () => {
    const { container } = render(
      <ProjelerPage projects={[FILM]} onOpenFilm={vi.fn()} onNewFilm={vi.fn()} onProjectsChanged={vi.fn()} notify={vi.fn()} />,
    );
    const eylem = basligiDogrula(container, 'Projeler');
    expect(eylem.getAttribute('style')).toBe('gap: 8px; flex-wrap: wrap;');
    expect([...eylem.children].map((c) => c.className)).toEqual(['film-search-wrap', 'view-toggle', 'btn btn-primary']);
    expect(container.querySelector('.page > header + .film-grid')).not.toBeNull();
  });

  it('Kurulum: tema anahtarı eylem satırının içinde iç içe grup', async () => {
    const { container } = render(
      <KurulumPage telemetry={null} notify={vi.fn()} onDone={vi.fn()} tema="yeni" onTema={vi.fn()} />,
    );
    await screen.findByRole('tablist', { name: 'Kurulum bölümleri' });
    const eylem = basligiDogrula(container);
    expect(eylem.getAttribute('style')).toBeNull();
    const grup = eylem.children[0] as HTMLElement;
    expect(grup.className).toBe('actions-row');
    expect(grup.getAttribute('role')).toBe('group');
    expect(grup.getAttribute('aria-label')).toBe('Arayüz teması');
    expect([...eylem.children].slice(1).map((c) => c.textContent)).toEqual(['Yeniden tara', 'Panoya geç']);
    expect([...(container.querySelector('.page') as HTMLElement).children].map((c) => c.className))
      .toEqual(['view-header', 'cards-4', 'kurulum-tabs', 'kurulum-tab-body']);
  });
});
