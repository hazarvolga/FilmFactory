import { describe, expect, it } from 'vitest';
import { parseBrief, serializeBrief } from './brief';
import { dramaturjiPaketi, parsePlanSayisi, parseSureSn, setBriefLine, tempoDurumu, turSecimi } from './briefTemel';
import { hikayeBaglamSatiri } from './hikayeAdim';

const MD = '# Brief: T\n\n- Amaç (bu film ne işe yarayacak): x\n- Süre hedefi: 1 dk\n- Platform ve en-boy oranı: 16:9\n- Özel: korunur\n';

describe('parseSureSn', () => {
  it('serbest metni saniyeye çevirir', () => {
    expect(parseSureSn('1 dk')).toBe(60);
    expect(parseSureSn('60 sn')).toBe(60);
    expect(parseSureSn('1:30')).toBe(90);
    expect(parseSureSn('1 dk 30 sn')).toBe(90);
    expect(parseSureSn('1,5 dk')).toBe(90);
    expect(parseSureSn('1-2 dk')).toBe(90);
    expect(parseSureSn('45')).toBe(45);
  });
  it('okunamazsa null', () => {
    expect(parseSureSn('')).toBeNull();
    expect(parseSureSn('uzun film')).toBeNull();
    expect(parseSureSn('0 sn')).toBeNull();
  });
});

describe('tempoDurumu', () => {
  it('2 ve 8 sn dahil tutarlı; dışı değil; okunamayan null', () => {
    expect(tempoDurumu('60 sn', '30')?.tutarli).toBe(true);
    expect(tempoDurumu('64 sn', '8')?.tutarli).toBe(true);
    expect(tempoDurumu('60 sn', '31')?.tutarli).toBe(false);
    expect(tempoDurumu('72 sn', '8')?.tutarli).toBe(false);
    expect(tempoDurumu('x', '8')).toBeNull();
    expect(tempoDurumu('1 dk', '')).toBeNull();
    expect(parsePlanSayisi('~17 plan')).toBe(17);
    expect(parsePlanSayisi('0')).toBeNull();
  });
});

describe('setBriefLine ve round-trip', () => {
  it('yeni satırı doğru yere ekler, diğer satırları bire bir korur', () => {
    let md = setBriefLine(MD, 'tur', 'Fragman');
    md = setBriefLine(md, 'yayin', 'TikTok');
    md = setBriefLine(md, 'plan', '17');
    const satirlar = md.split('\n');
    expect(satirlar.indexOf('- Tür: Fragman')).toBeLessThan(satirlar.findIndex((l) => l.startsWith('- Amaç')));
    expect(satirlar.indexOf('- Yayın hedefi: TikTok')).toBe(satirlar.indexOf('- Tür: Fragman') + 1);
    expect(satirlar.indexOf('- Tahmini plan sayısı: 17')).toBe(satirlar.findIndex((l) => l.startsWith('- Süre hedefi')) + 1);
    MD.split('\n').forEach((l) => expect(satirlar).toContain(l));
    const rows = parseBrief(md);
    expect(rows.find((r) => r.key === 'tur')?.value).toBe('Fragman');
    expect(rows.find((r) => r.key === 'yayin')?.value).toBe('TikTok');
    expect(rows.find((r) => r.key === 'plan')?.value).toBe('17');
    expect(rows.find((r) => r.label === 'Özel')?.key).toBe('');
  });
  it('var olan satırı günceller, boş değer yeni satır açmaz, serializeBrief yeni anahtarları korur', () => {
    const md = setBriefLine(MD, 'tur', 'Reklam');
    expect(setBriefLine(md, 'tur', 'Klip')).toContain('- Tür: Klip');
    expect(setBriefLine(md, 'tur', 'Klip').match(/- Tür:/g)).toHaveLength(1);
    expect(setBriefLine(MD, 'plan', '  ')).toBe(MD);
    expect(serializeBrief(md, {})).toBe(md);
  });
  it('Tür satırı yoksa varsayılan Kısa film gösterilir, bilinmeyen metin için boş', () => {
    expect(turSecimi(MD)).toBe('Kısa film');
    expect(turSecimi(`${MD}- Tür: belgesel`)).toBe('Belgesel');
    expect(turSecimi(`${MD}- Tür: Müzik videosu`)).toBe('');
  });
  it('dramaturji paketi türe göre', () => {
    expect(dramaturjiPaketi('Reklam')).toBe('reklam-av');
    expect(dramaturjiPaketi('Sosyal medya')).toBe('dikey-9-16');
    expect(dramaturjiPaketi('Klip')).toBe('film-3-perde');
    expect(dramaturjiPaketi('')).toBe('film-3-perde');
  });
  it('bağlam satırı', () => {
    expect(hikayeBaglamSatiri(`${MD}- Tür: Fragman`, '21:9')).toBe('Tür: Fragman · 60 sn · 16:9');
    expect(hikayeBaglamSatiri('- Süre hedefi:\n', '')).toBe('Tür: Kısa film');
  });
});
