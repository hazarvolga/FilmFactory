import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { BaslikSeviyesi, ViewTitle } from './ViewTitle';

describe('ViewTitle', () => {
  it('tek başına sayfada h1, akış sayfasına gömülüyken h2 (sayfada tek h1)', () => {
    const { unmount } = render(<ViewTitle>Kurgu</ViewTitle>);
    expect(screen.getByRole('heading', { level: 1, name: 'Kurgu' })).toBeInTheDocument();
    unmount();
    render(<BaslikSeviyesi.Provider value={2}><ViewTitle>Kurgu</ViewTitle></BaslikSeviyesi.Provider>);
    expect(screen.getByRole('heading', { level: 2, name: 'Kurgu' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { level: 1 })).toBeNull();
  });
});
