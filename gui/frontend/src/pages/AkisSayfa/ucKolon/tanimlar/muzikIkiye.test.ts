import { describe, expect, it } from 'vitest';
import type { UretimDurum } from '../../../../lib/uretimDurum';
import { udYap } from '../../onUcAdim/testVerisi';
import type { KolonBaglami, KolonSatiri } from '../kolonTipleri';
import type { KolonVerisi } from '../useKolonVerisi';
import { animatikKolonlari, skorKolonlari } from './muzikIkiye';

const v = (x: object) => x as unknown as KolonVerisi;
const B = (ud: UretimDurum | null, ileri = { id: 'ses', ad: '11 Ses & miks' }): KolonBaglami => ({ ileri, hatalar: {}, ud });
const bul = (s: KolonSatiri[], id: string) => s.find((x) => x.id === id);
const kilit2 = (durum: 'yok' | 'ok' | 'bayat') => ({ kilit_2: { durum, zaman: null, not: null, kaynak: null } });

describe('skorKolonlari', () => {
  it('Picture-First + kilit_2 yok → ilk sol satır uyarı; eylem kapanmaz (yumuşak)', () => {
    const t = skorKolonlari({}, B(udYap({ muzik_modu: 'picture_first', ...kilit2('yok') })));
    expect(t.sol.satirlar[0]).toMatchObject({ id: 'pf', durum: 'uyari', deger: 'kesim kilitlenmeden skor bestelenmez' });
    expect(t.eylem).toMatchObject({ metin: 'Devam → 11 Ses & miks', devreDisi: false, tur: 'devam' });
  });

  it('Music-First ya da picture lock ok → uyarı yok', () => {
    expect(bul(skorKolonlari({}, B(udYap())).sol.satirlar, 'pf')).toBeUndefined();
    expect(bul(skorKolonlari({}, B(udYap({ muzik_modu: 'picture_first', ...kilit2('ok') }))).sol.satirlar, 'pf')).toBeUndefined();
  });

  it('müzik modu ve tema_bayat uretim-durum\'dan; alınamadıysa "bilinmiyor" (yer tutucu yok)', () => {
    const t = skorKolonlari(v({ approvals: { kaynak: { tema: { A: {} } } } }), B(udYap({ muzik_modu_kayitli: true, tema_bayat: ['A'] })));
    expect(bul(t.sol.satirlar, 'mod')).toMatchObject({ deger: 'Music-First' });
    expect(bul(t.sol.satirlar, 'tema')).toMatchObject({ deger: 'bayat: A', durum: 'uyari' });
    const yok = skorKolonlari(v({ approvals: { kaynak: { tema: { A: {} } } } }), B(null));
    expect(bul(yok.sol.satirlar, 'mod')?.deger).toMatch(/^bilinmiyor/);
    expect(bul(yok.sol.satirlar, 'tema')).toMatchObject({ deger: '1 tema onay kaydı', durum: 'ok' });
    expect(JSON.stringify(yok)).not.toMatch(/izlenmiyor/);
  });

  it('sağ: MX_tam yoksa eksik; seçili cue sayısı', () => {
    const t = skorKolonlari(v({ music: { mx_tam_rel: null, cues: [{ id: 'c1', secili: 'x', maket: null }, { id: 'c2', secili: null, maket: 'm' }] } }), B(udYap()));
    expect(bul(t.sag.satirlar, 'mx')).toMatchObject({ durum: 'eksik' });
    expect(bul(t.sag.satirlar, 'cue')).toMatchObject({ deger: '1/2 cue seçili' });
  });
});

describe('animatikKolonlari', () => {
  it('sağ: animatik dosyaları ve maketli cue; eylem Devam → KİLİT 1', () => {
    const t = animatikKolonlari(v({ storyboard: { shots: [{ id: 'a', duration_s: 3 }], boards: [{}], animatics: [] }, music: { cues: [{ id: 'c', maket: 'm' }] } }),
      B(udYap(), { id: 'kilit-1', ad: 'KİLİT 1' }));
    expect(bul(t.sag.satirlar, 'animatik')).toMatchObject({ deger: 'Animatik yok', durum: 'eksik' });
    expect(bul(t.sag.satirlar, 'maket')).toMatchObject({ deger: '1 maketli cue' });
    expect(bul(t.sol.satirlar, 'plan')).toMatchObject({ deger: '1 plan · 3 sn' });
    expect(t.eylem).toMatchObject({ metin: 'Devam → KİLİT 1', hedefId: 'kilit-1', devreDisi: false });
  });
});
