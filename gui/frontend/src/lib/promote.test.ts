import { describe, expect, it } from 'vitest';
import { PROMOTE_ALL_BODY, buildPromoteBody } from './promote';

describe('buildPromoteBody', () => {
  it('seçim boşken null döner (boş gövde asla gönderilmez)', () => {
    expect(buildPromoteBody([])).toBeNull();
    expect(buildPromoteBody(['  ', ''])).toBeNull();
  });
  it('seçilen adları tekilleştirip adlar olarak gönderir', () => {
    expect(buildPromoteBody(['Kaptan', 'Kaptan', ' Liman '])).toEqual({ adlar: ['Kaptan', 'Liman'] });
  });
  it('"Hepsini terfi et" açıkça tumu=true gönderir', () => {
    expect(PROMOTE_ALL_BODY).toEqual({ tumu: true });
  });
});
