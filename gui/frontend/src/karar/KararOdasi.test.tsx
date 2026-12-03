import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { KararOdasi } from './KararOdasi';

describe('KararOdasi', () => {
  it('slug null iken "Proje seçilmedi" ve ana sayfa bağlantısı gösterir', () => {
    render(<KararOdasi slug={null} />);

    expect(screen.getByText(/Proje seçilmedi/i)).toBeInTheDocument();
    const baglanti = screen.getByRole('link');
    expect(baglanti).toHaveAttribute('href', '/');
  });

  it('slug verildiğinde başlık, ekran şeridi, sahne ve alt bilgi iskeletini çizer', () => {
    render(<KararOdasi slug="test-001" />);

    expect(screen.getByText('test-001')).toBeInTheDocument();
    expect(screen.getByRole('navigation', { name: 'Ekranlar' })).toBeInTheDocument();
    expect(screen.getByRole('main')).toBeInTheDocument();
    expect(screen.getByRole('contentinfo')).toBeInTheDocument();
  });
});
