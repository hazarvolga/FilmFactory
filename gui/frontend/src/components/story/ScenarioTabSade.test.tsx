import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { Story } from '../../lib/story';
import { ScenarioTab } from './ScenarioTab';

const sahne = (no: number, ses = { ortam: '', muzik: '', efekt: '' }) =>
  ({ id: `s${no}`, no, baslik: `Sahne ${no}`, olay: 'Bir olay.', detay: true, ses, planlar: [`p${no}`] });

function kur(sahneler: unknown[], tur?: string) {
  const story = {
    anlatim: { var: true, karakter: 10 }, sinopsis: { durum: 'yok', model: '', zaman: '', onay: null, karakter: 0 },
    senaryo: { durum: 'taslak', sahne: sahneler.length, detayli: sahneler.length, model: '', zaman: '', onay: null, kaynak: '' },
    anlatim_tur: tur ? { tur } : undefined,
    sinopsis_metin: '', sahneler, yeni_oneriler: [],
  } as unknown as Story;
  render(<ScenarioTab slug="f" story={story} apply={vi.fn()} notify={vi.fn()} onAddEntity={vi.fn()} />);
}

describe('ScenarioTab kompakt sahne kartı', () => {
  it('boş ses alanları kapalı bölümde: "Ses notu ekle"', () => {
    kur([sahne(1), sahne(2)]);
    const ozetler = screen.getAllByText('Ses notu ekle');
    expect(ozetler).toHaveLength(2);
    expect(ozetler[0].closest('details')).not.toHaveAttribute('open');
  });

  it('ses notu dolu sahnede bölüm açık ve etiketi "Ses notu"', () => {
    kur([sahne(1, { ortam: 'rüzgâr', muzik: '', efekt: '' })]);
    const ozet = screen.getByText('Ses notu');
    expect(ozet.closest('details')).toHaveAttribute('open');
    expect(screen.getByDisplayValue('rüzgâr')).toBeInTheDocument();
  });
});

describe('ScenarioTab sinopsis kapısı girdi türüne bakar', () => {
  it('plan_listesi girdisinde sinopsis onayı istenmez, düğme etkin', () => {
    kur([], 'plan_listesi');
    expect(screen.getByRole('button', { name: 'Sahne listesini yaz' })).toBeEnabled();
    expect(screen.queryByText(/sinopsisi onaylayın/)).toBeNull();
  });

  it('düz anlatım girdisinde sinopsis onayı istenir, düğme pasif', () => {
    kur([], 'fikir');
    expect(screen.getByRole('button', { name: 'Sahne listesini yaz' })).toBeDisabled();
    expect(screen.getByText(/sinopsisi onaylayın/)).toBeInTheDocument();
  });
});
