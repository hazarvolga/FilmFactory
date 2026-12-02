import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { KodCanliOnizleme } from './KodCanliOnizleme';

describe('KodCanliOnizleme', () => {
  it('sandbox="allow-scripts" kullanır (allow-same-origin içermez) ve sürgüde postMessage seek gönderir', () => {
    render(<KodCanliOnizleme slug="demo" shotId="sh01" durationS={2} fps={24} />);

    const iframe = screen.getByTitle('sh01 canlı kod önizleme') as HTMLIFrameElement;
    expect(iframe.getAttribute('sandbox')).toBe('allow-scripts');
    expect(iframe.getAttribute('sandbox')).not.toContain('allow-same-origin');
    expect(iframe.getAttribute('src')).toContain('/api/projects/demo/shots/sh01/kod-onizleme');

    const postMessage = vi.fn();
    Object.defineProperty(iframe, 'contentWindow', { value: { postMessage }, configurable: true });

    const slider = screen.getByLabelText('Önizleme karesi');
    fireEvent.change(slider, { target: { value: '12' } });
    expect(postMessage).toHaveBeenCalledWith({ type: 'seek', frame: 12 }, '*');
  });
});
