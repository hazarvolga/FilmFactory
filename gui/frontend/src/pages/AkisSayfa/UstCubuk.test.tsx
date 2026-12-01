import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import type { ProjectState } from '../../types';
import { filmBicimi, filmBolge, filmGpu, UstCubuk } from './UstCubuk';

const durum = (ek: object) => ek as unknown as ProjectState;

describe('filmBicimi', () => {
  it('en-boy ve fps varsa ikisini birleştirir', () => {
    expect(filmBicimi(durum({ aspect: '16:9', fps: 24 }))).toBe('16:9 · 24 fps');
  });

  it('eksik alan "undefined" yazdırmaz; yalnız tanımlı parçalar birleşir', () => {
    expect(filmBicimi(durum({ aspect: '21:9' }))).toBe('21:9');
    expect(filmBicimi(durum({ fps: 25 }))).toBe('25 fps');
  });

  it('hiçbir parça yoksa ya da durum yoksa null', () => {
    expect(filmBicimi(durum({}))).toBeNull();
    expect(filmBicimi(null)).toBeNull();
    expect(filmBicimi(undefined)).toBeNull();
  });
});

describe('filmBolge', () => {
  it('bölgeleri virgülle birleştirir; boş listede eski şeritteki gibi YOK', () => {
    expect(filmBolge(durum({ territory: ['TR', 'AZ'] }))).toBe('TR, AZ');
    expect(filmBolge(durum({ territory: [] }))).toBe('YOK');
  });

  it('boş ya da dize olmayan öğeleri atlar', () => {
    expect(filmBolge(durum({ territory: ['TR', '', null, 3] }))).toBe('TR');
  });

  it('alan yoksa, dizi değilse ya da durum yoksa null', () => {
    expect(filmBolge(durum({}))).toBeNull();
    expect(filmBolge(durum({ territory: 'TR' }))).toBeNull();
    expect(filmBolge(null)).toBeNull();
    expect(filmBolge(undefined)).toBeNull();
  });
});

describe('filmGpu', () => {
  it('toplam GPU saatini iki basamakla yazar', () => {
    expect(filmGpu(durum({ gpu_hours_total: 1.256 }))).toBe('1.26 sa');
    expect(filmGpu(durum({ gpu_hours_total: 0 }))).toBe('0.00 sa');
  });

  it('sayı değilse ya da durum yoksa null', () => {
    expect(filmGpu(durum({}))).toBeNull();
    expect(filmGpu(durum({ gpu_hours_total: Number.NaN }))).toBeNull();
    expect(filmGpu(durum({ gpu_hours_total: '2' }))).toBeNull();
    expect(filmGpu(null)).toBeNull();
  });
});

describe('UstCubuk film künyesi', () => {
  const ciz = (ps: ProjectState | null) => render(
    <UstCubuk simdiAd={null} baslik="Film" bicim={filmBicimi(ps)} bolge={filmBolge(ps)} gpu={filmGpu(ps)} />,
  );

  it('Bölge ve GPU saatini gösterir', () => {
    ciz(durum({ aspect: '16:9', fps: 24, territory: ['TR'], gpu_hours_total: 2.5 }));
    expect(screen.getByTestId('akis-ust-bolge')).toHaveTextContent('Bölge TR');
    expect(screen.getByTestId('akis-ust-gpu')).toHaveTextContent('GPU 2.50 sa');
  });

  it('eksik alanlar atlanır, hiçbir yerde "undefined" yazmaz', () => {
    const { container } = ciz(durum({ aspect: '16:9' }));
    expect(screen.queryByTestId('akis-ust-bolge')).toBeNull();
    expect(screen.queryByTestId('akis-ust-gpu')).toBeNull();
    expect(container.textContent).not.toMatch(/undefined|NaN/);
  });

  it('teslim standardı rozeti (ayrıntılı görünümde) ve eski görünüm bağlantısı yok', () => {
    ciz(null);
    expect(screen.getByTestId('akis-ust-standart')).toHaveTextContent('Rec.709 (bt709 · tv) · LOOK=0 · -14 LUFS');
    expect(screen.getByTestId('akis-ust-standart')).toHaveClass('detail-only');
    expect(screen.queryByRole('link')).toBeNull();
  });
});
