import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { ProjeKapiNotu } from './ProjeKapiNotu';

describe('ProjeKapiNotu', () => {
  it('brief eksigini hata sinifi olmadan uyari olarak gosterir', () => {
    render(<ProjeKapiNotu proje={{ brief_gate_error: 'brief eksik', h3_gate_error: '' }} />);
    const not = screen.getByText('brief eksik');
    expect(not.className).toContain('uyari-metin');
    expect(not.className).not.toContain('bad');
  });

  it('H3 lisans engelini hata sinifiyla gosterir', () => {
    render(<ProjeKapiNotu proje={{ brief_gate_error: '', h3_gate_error: 'lisans kabul edilmedi' }} />);
    expect(screen.getByText('lisans kabul edilmedi').className).toContain('bad');
  });

  it('sorun yoksa bir sey cizmez', () => {
    const { container } = render(<ProjeKapiNotu proje={{ brief_gate_error: '', h3_gate_error: '' }} />);
    expect(container).toBeEmptyDOMElement();
  });
});
