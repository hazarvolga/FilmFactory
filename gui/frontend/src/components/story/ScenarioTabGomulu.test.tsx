import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import type { Story } from '../../lib/story';
import { ScenarioTab } from './ScenarioTab';

const story = {
  anlatim: { var: true, karakter: 10 }, sinopsis: { durum: 'onayli', model: '', zaman: '', onay: null, karakter: 0 },
  senaryo: { durum: 'taslak', sahne: 1, detayli: 1, model: '', zaman: '', onay: null, kaynak: '' },
  sinopsis_metin: '', sahneler: [{ id: 's1', no: 1, baslik: 'Sahne 1', olay: 'Bir olay.', detay: true, ses: { ortam: '', muzik: '', efekt: '' }, planlar: ['p1'] }], yeni_oneriler: [],
} as unknown as Story;

const kur = (gomulu?: boolean) => render(<ScenarioTab slug="f" story={story} apply={vi.fn()} notify={vi.fn()} onAddEntity={vi.fn()} gomulu={gomulu} />);

describe('ScenarioTab gömülü kipi', () => {
  it('varsayılan: onay bloğu ve not alanı görünür', () => {
    kur();
    expect(screen.getByRole('button', { name: 'Senaryoyu onayla' })).toBeInTheDocument();
    expect(screen.getByLabelText('Senaryo onay notu')).toBeInTheDocument();
  });

  it('gömülü: tek onay arayüzü sayfanın OnayKutusu; burada onay bloğu yok', () => {
    kur(true);
    expect(screen.queryByRole('button', { name: 'Senaryoyu onayla' })).toBeNull();
    expect(screen.queryByLabelText('Senaryo onay notu')).toBeNull();
  });
});
