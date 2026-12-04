// kod.py (_kod_motor.remotion_props) ile ayni alanlar.
export type KodProps = {
  film: string;
  shot_id: string;
  baslik: string;
  aciklama: string;
  etiket: string;
  sablon: string;
  width: number;
  height: number;
  fps: number;
  frames: number;
  colors: {bg: string; accent: string; fg: string; muted: string};
};

export const ornekProps: KodProps = {
  film: 'FilmFactory',
  shot_id: 'sc01_sh01',
  baslik: 'Baslik',
  aciklama: '',
  etiket: 'SAHNE 01',
  sablon: 'baslik',
  width: 1920,
  height: 1080,
  fps: 24,
  frames: 96,
  colors: {bg: '#0F1115', accent: '#38BDF8', fg: '#F5F7FA', muted: '#9AA4B2'},
};
