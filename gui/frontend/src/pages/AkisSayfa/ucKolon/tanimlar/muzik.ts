import { devamEylemi } from '../eylemler';
import type { KolonBaglami, KolonSatiri, KolonTanimi } from '../kolonTipleri';
import type { KolonVerisi } from '../useKolonVerisi';
import { dizi, izlenmiyor, kesimMetni, kesimOzeti, sayimSatiri, sn } from './ortak';

function solSatirlari(v: KolonVerisi): KolonSatiri[] {
  const satirlar: KolonSatiri[] = [];
  if (v.storyboard) {
    const shots = dizi(v.storyboard.shots);
    const sure = shots.reduce((t, s) => t + (Number(s.duration_s) || 0), 0);
    satirlar.push({ id: 'plan', etiket: 'Plan süreleri', deger: `${shots.length} plan · ${sn(sure)}`, durum: shots.length ? 'ok' : 'eksik', bolum: 'Animatik' });
    satirlar.push(sayimSatiri('tahta', 'Tahta', dizi(v.storyboard.boards).length, 'tahta', 'Tahta yok', 'Animatik'));
  }
  if (v.edit) {
    const k = kesimOzeti(v.edit);
    satirlar.push({ id: 'kesim', etiket: 'Kesim', deger: k.klip ? kesimMetni(v.edit) : 'kurguda klip yok', durum: k.klip ? 'ok' : 'bilgi', bolum: 'Skor' });
  }
  if (v.approvals) {
    const tema = Object.keys(v.approvals.kaynak?.tema ?? {}).length;
    satirlar.push({ id: 'tema', etiket: 'Tema onayı', deger: tema ? `${tema} tema onay kaydı` : 'tema onay kaydı yok', durum: tema ? 'ok' : 'bilgi', bolum: 'Skor' });
  }
  return [...satirlar, izlenmiyor('mod', 'Müzik modu', 'müzik modu kaydı henüz yok', 'Skor')];
}

function sagSatirlari(v: KolonVerisi): KolonSatiri[] {
  const satirlar: KolonSatiri[] = [];
  if (v.music) {
    const cues = dizi(v.music.cues);
    satirlar.push({ id: 'mx', etiket: 'MX_tam', deger: v.music.mx_tam_rel ? 'hazır' : 'MX_tam yok', durum: v.music.mx_tam_rel ? 'ok' : 'eksik' });
    satirlar.push({ id: 'cue', etiket: 'Cue', deger: `${cues.filter((c) => c.secili).length}/${cues.length} cue seçili`, durum: cues.length && cues.every((c) => c.secili) ? 'ok' : 'bilgi' });
    satirlar.push({ id: 'maket', etiket: 'Maket', deger: `${cues.filter((c) => c.maket).length} maketli cue`, durum: 'bilgi' });
  }
  if (v.storyboard) satirlar.push(sayimSatiri('animatik', 'Animatik', dizi(v.storyboard.animatics).length, 'dosya', 'Animatik yok'));
  return satirlar;
}

/** Müzik (Faz 3'te Animatik ve Skor): sol plan süreleri, tahta, kesim, tema; sağ Ses için MX_tam ve cue'lar. */
export function muzikKolonlari(v: KolonVerisi, b: KolonBaglami): KolonTanimi {
  return {
    sol: { baslik: 'Kesim, planlar ve tema', satirlar: solSatirlari(v), bos: 'Bu adımın girdisi henüz okunmadı.' },
    sag: { baslik: 'Ses için', satirlar: sagSatirlari(v), bos: 'Bu adımdan henüz çıktı yok.' },
    eylem: devamEylemi(b.ileri),
  };
}
