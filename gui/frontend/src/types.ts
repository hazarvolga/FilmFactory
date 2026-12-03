export interface AspectSpecs {
  keyframe_res: string;
  keyframe_taslak_res: string;
  keyframe_orta_res?: string;
  master_res: string;
  master_preset: string;
  preview_res: string;
}

export interface ProjectSummary {
  slug: string;
  title: string;
  display_title?: string;
  aspect: '21:9' | '16:9' | '9:16';
  aspect_specs: AspectSpecs;
  fps: number;
  territory: string[];
  h3_lisans_kabul: boolean;
  shot_count: number;
  take_count: number;
  selected_takes_count: number;
  current_stage: string;
  skipped_stages: string[];
  gpu_hours_total: number;
  brief_gate_error: string;
  h3_gate_error: string;
  disk_bytes?: number;
  updated_at?: number;
}

export interface ContinuitySuggestion {
  title_tr: string;
  desc_tr: string;
  desc_en: string;
}

export interface ProjectDiskInfo {
  toplam_bayt: number;
  temizlenebilir_bayt: number;
  korunacak_bayt: number;
  final_var: boolean;
  final_dosyalar: string[];
  temizlenecek_yollar: string[];
}

export interface TelemetryData {
  ts: string;
  ram: {
    total_gb: number;
    used_gb: number;
    available_gb: number;
    mlx_serve_rss_gb: number;
    mlx_serve_pid: number | null;
    h3_preflight_ok: boolean;
    h3_warning: string | null;
  };
  mlx_serve: {
    url: string;
    online: boolean;
    model_count: number;
    models: { id: string; state: string; capabilities: string[] }[];
    ace_step_fsq_available: boolean;
  };
  gpu: {
    busy: boolean;
    external_sd_cli_running: boolean;
    external_process: string | null;
    active_job_id: string | null;
    active_job_label: string | null;
    active_kind?: 'mlx' | 'gpu' | null;
    waiters?: number;
    elapsed_s: number;
  };
}

export interface GuiStage {
  id: string;
  index: number;
  name: string;
  status: string;
  meta: string;
}

export interface ProjectState {
  slug: string;
  title: string;
  aspect: '21:9' | '16:9' | '9:16';
  aspect_specs: AspectSpecs;
  fps: number;
  territory: string[];
  h3_lisans_kabul: boolean;
  gui_stages: GuiStage[];
  skipped_stages: string[];
  gpu_hours_total: number;
  brief_gate_error: string;
  h3_gate_error: string;
  disk_bytes?: number;
  updated_at?: number;
}

export interface KeyframeCandidate {
  rel_path: string;
  name: string;
  active: boolean;
}

export interface Sahne3DParams {
  kamera?: 'orbit' | 'dolly' | 'crane' | 'push_in' | 'low_angle';
  ortam?: 'gece_sis' | 'studyo_karanlik' | 'altin_saat' | 'gun_isigi';
  suru_sayisi?: number;
  anim_klip?: 'auto' | 'walk' | 'run' | 'idle';
  kadraj?: 'standart' | 'yuksek_yapi';
  /** Plan boyunca ışığın geçeceği ortam (yalnız yüksek yapı kadrajında). */
  ortam_son?: 'gece_sis' | 'studyo_karanlik' | 'altin_saat' | 'gun_isigi';
  /** Animasyonun plan başındaki saniyesi; boşsa animasyon 0'dan döner. */
  anim_baslangic_s?: number;
  /** Ana nesne rengi: Türkçe/ASCII ad (ör. 'turuncu') ya da #rgb/#rrggbb. */
  nesne_renk?: string;
  /** Işık saçma, 0..5. */
  emisyon?: number;
  hareket?: 'sabit' | 'yukselme' | 'alcalma' | 'yorunge';
  /** Hareket mesafesi (metre), 0.01..50, varsayılan 1.5. */
  hareket_mesafe?: number;
}

export interface ShotYazi {
  baslik: string;
  alt: string;
  konum: 'sol' | 'sag';
}

export interface ShotItem {
  id: string;
  scene: number | null;
  priority: string;
  engine: string;
  kod_sablon?: 'pafta' | 'baslik' | 'veri' | 'jenerik' | 'mimari' | 'sahne3d';
  /** Kayıtlı açık şablon seçimi; null ise şablon otomatik seçilir. */
  kod_sablon_acik?: 'pafta' | 'baslik' | 'veri' | 'jenerik' | 'mimari' | 'sahne3d' | null;
  kod_sablon_otomatik?: boolean;
  kod_sablonlar?: string[];
  mimari?: MimariParams;
  sahne3d?: Sahne3DParams;
  blender_plan?: { durum: string; varliklar: { ad: string; glb: boolean }[]; kare_uygun: boolean; onizleme?: string[] };
  yazi?: ShotYazi | null;
  latest_kod_mp4?: string | null;
  kod_take_count?: number;
  /** engine=blender planının en yeni gerçek (boş olmayan) take'i ve sayısı. */
  latest_blender_mp4?: string | null;
  blender_take_count?: number;
  size: string;
  angle: string;
  move: string;
  /** Önceki plana geçiş: "kesme" | "dissolve" | boş (otomatik). */
  gecis?: string;
  duration_s: number;
  purpose: string;
  emotion: string;
  start_state: string;
  action: string;
  lighting: string;
  location?: string;
  props?: string[];
  characters?: string[];
  time?: string;
  keyframe: string | null;
  keyframe_size?: string | null;
  keyframe_kontrol?: '' | 'gerekli';
  keyframe_denetim?: Record<string, { gecti: boolean; uyum: number; maddeler: { ad: string; uygun: boolean; gozlem: string }[] }>;
  keyframe_layer?: 'taslak' | 'orta' | 'kilit' | null;
  candidates: KeyframeCandidate[];
  gates: {
    bakis_yonu: boolean;
    anatomi: boolean;
    fizik: boolean;
  };
  /** Eye-check record in onaylar.json; null when the shot has no keyframe. */
  approval_status?: 'ok' | 'eksik' | 'bayat' | null;
}

export interface GateIssue {
  ad: string;
  sorun: string;
}

/** Gate state from `sinema.py onay liste --json` plus what actually blocks this film. */
export interface Approvals {
  hat_surumu: string | null;
  zorunlu: boolean;
  kapilar: GateIssue[];
  closed_gates: GateIssue[];
  warnings: GateIssue[];
  keyframe: Record<string, 'ok' | 'eksik' | 'bayat'>;
  gramer: string[];
  kaynak?: {
    storyboard?: string;
    tema?: Record<string, string>;
    keyframe?: Record<string, string>;
    niyet?: Record<string, string>;
  };
}

export interface ContinuityOptions {
  locations: string[];
  objects: string[];
  characters: string[];
}

export interface StoryboardData {
  slug: string;
  aspect: '21:9' | '16:9' | '9:16';
  aspect_specs: AspectSpecs;
  fps: number;
  shots: ShotItem[];
  continuity_options?: ContinuityOptions;
  boards: { name: string; rel_path: string }[];
  animatics: { name: string; rel_path: string; mtime?: number }[];
  /** Gate record merged in by the backend (`apply_to_storyboard`). */
  approvals?: Approvals;
  /** A drag-and-drop order change can be undone (a shotlist backup exists). */
  undo_available?: boolean;
  /** Epoch seconds of the last order change made from the GUI, or null. */
  order_changed_at?: number | null;
}

export interface MusicCandidate {
  rel_path: string;
  name: string;
  exists: boolean;
  selected: boolean;
  puan: number | null;
  sure: number | null;
  bpm: number | null;
  tempo_sapma_pct: number | null;
  hit_hata_ms: number[] | null;
  ton: string | null;
  ton_uyumu: boolean | null;
  lufs: number | null;
  lra: number | null;
  tp: number | null;
  vo_band_orani: number | null;
  seed: number | null;
}

export interface CueItem {
  id: string;
  tema?: string;
  sahne: string;
  gorev: string;
  prompt?: string;
  palet?: string;
  giris: number;
  cikis: number;
  bpm: number | null;
  meter: string;
  keyscale: string;
  hit: { t: number; oncelik: number; not: string }[];
  vo: [number, number][];
  secili: string | null;
  maket: string | null;
  adaylar: MusicCandidate[];
}

export interface MusicData {
  slug: string;
  fsq_available: boolean;
  mx_tam_rel: string | null;
  mx_sculpted_rel: string | null;
  score_plan_present: boolean;
  cues: CueItem[];
}

export interface WaveformData {
  rel_path: string | null;
  duration_s: number;
  bpm: number;
  beats_s: number[];
  bars_s: number[];
  energy_curve: number[];
  sections: { start: number; end: number; energy: string }[];
  hit_points: { t: number; oncelik: number; not: string }[];
  vo_windows: [number, number][];
}

export interface SfxItem {
  id: string; not_tr: string; prompt: string; rol: 'effects' | 'ambience' | string; sure: number | null; gain_db: number | null;
  yerlesim: { at: number; sure: number }[]; kaynak: string; out: string; rel_path: string | null;
  olay?: { take: string; shot: string; bas: number; bit: number } | null;
}

export interface SoundTimelineLayer {
  rol: string; ad: string; at: number; sure: number | null; gain_db: number | null; kaynak: string; var: boolean; rel_path: string | null; not?: string;
}
export interface SoundTimeline { katmanlar: SoundTimelineLayer[]; toplam_sn: number }

export interface AudioData {
  slug: string;
  sound: { items: Record<string, unknown>[] };
  sfx_items: SfxItem[];
  timeline: SoundTimeline;
  mix_plan: {
    sure?: number;
    katmanlar?: { bus: string; file: string; at: number; gain_db?: number }[];
    bus_durum?: Record<string, { gain_db?: number; mute?: boolean; solo?: boolean }>;
  };
  mix_renders: { name: string; rel_path: string }[];
  latest_mix_rel: string | null;
  stems: { name: string; rel_path: string }[];
  vo_files: { name: string; rel_path: string }[];
}

export interface DailiesTake {
  take: string;
  shot: string;
  katman: string;
  genislik: string;
  yukseklik: string;
  seed: string;
  sure_sn: string;
  kapi: string;
  gurultu: string;
  orta_akis: string;
  karar: string;
  not: string;
  mp4_rel: string | null;
  sheet_rel: string | null;
}

export interface DailiesGroup {
  shot_id: string;
  purpose: string;
  priority: string;
  selected_take: string | null;
  takes: DailiesTake[];
}

export interface DailiesData {
  slug: string;
  total_takes: number;
  dur_active: boolean;
  groups: DailiesGroup[];
}

/** Pickup (ek çekim) kaydı: `05_kurgu/pickup_kuyrugu.json`, `GET /pickup`. */
export interface PickupKaydi {
  pickup_id: string; kaynak_shot: string; coverage_turu: string; gerekce: string; oncelik: string; hedef_sure_s: number; durum: string;
}

export interface PickupListesi {
  pickups: PickupKaydi[]; gecerli_durumlar: string[]; gecerli_coverage_turleri: string[]; gecerli_oncelikler: string[];
}

export interface QueueItem {
  id: number;
  ad: string;
  komut: string[];
  tahmin_dk: number;
  durum: string;
  eklenme?: string;
  sure_dk?: number;
  not?: string;
}

export interface QueueData {
  items: QueueItem[];
  pending_minutes: number;
  dur_flag_active: boolean;
  latest_report_name: string | null;
  latest_report_md: string;
}

export interface JobSummary {
  job_id: string;
  subcommand: string;
  command_label: string;
  slug: string | null;
  is_gpu: boolean;
  status: 'running' | 'done' | 'error' | 'stopped';
  exit_code: number | null;
  started_at: string;
  ended_at: string | null;
  line_count: number;
}

export interface DoctorResult {
  ok: boolean;
  /** doctor komutu sıfır dışı çıktıysa stderr (sunucu `raw_error`); başarılıysa boş. */
  raw_error?: string;
  items: { seviye: string; ad: string; ok: boolean; detay: string; ne_icin: string }[];
  ace_step_capabilities: {
    metin: boolean;
    cover: boolean;
    repaint: boolean;
    missing_fsq_reason: string | null;
  };
}

export interface MasterData {
  slug: string;
  aspect: '21:9' | '16:9' | '9:16';
  default_size: string;
  default_preset: string;
  default_engine: string;
  default_codec: string;
  look: number;
  color_standard: string;
  target_lufs: number;
  clips_4k: { name: string; rel_path: string; mtime?: number; size_mb?: number }[];
  masters: { name: string; rel_path: string; mtime?: number; size_mb?: number }[];
  rough_cuts?: { name: string; rel_path: string; mtime?: number; size_mb?: number }[];
  license_report_exists: boolean;
  license_report_md: string;
  draft_take_count?: number;
  draft_takes_warning?: string | null;
}

/** Plan intent card (niyet karti), as `sinema.py niyet goster --json` returns it. */
export interface IntentCard {
  soz: string;
  plan_turu: string;
  asil_an: string;
  baslangic: string;
  bitis: string;
  ses_olayi: string;
  kesilemez: boolean;
  en?: Record<string, string>;
  kaynak?: Record<string, string>;
  duzeltmeler?: { soz: string }[];
  an?: { take: string; kare: number; sn: number };
}

export type IntentState = 'yok' | 'eksik' | 'onaysiz' | 'ok' | 'bayat' | '';

export interface IntentShot {
  id: string;
  card: IntentCard | null;
  question: string;
  state: IntentState;
  end_keyframe: string | null;
  end_prompt: string;
  end_candidates: string[];
  two_frame: boolean;
  fps: number;
  /** Zincir: bu plan bu ONCEKI planin secili take'inin son karesinden baslar. */
  chain_from?: string | null;
  prev_id?: string | null;
}

export interface IntentOverview {
  zorunlu: boolean;
  shots: IntentShot[];
  niyet_gate: GateIssue | null;
}

export interface EditClip {
  shot?: string;
  take?: string;
  giris?: number;
  cikis?: number;
  gecis?: 'cut' | 'dissolve' | 'fade' | string;
  gecis_sn?: number;
}

export interface EditAudioLayer {
  dosya?: string;
  at?: number;
  sure?: number;
  rol?: string;
  gain_db?: number;
  ad?: string;
  not?: string;
  muted?: boolean;
  kaynak?: string;
  fade_in?: number;
  fade_out?: number;
  trim?: number;
  olay?: Record<string, unknown>;
}

export interface EditClipMeta {
  shot: string;
  toplam_kare: number;
  thumb_rel_path: string | null;
  notes_tr: string;
}

export interface EditRecommendations {
  stil: string;
  stil_nedeni: string;
  stil_secenekleri: { id: string; ad: string }[];
  renk_notu: string;
  gecis_onerisi: string;
  sert_gecis_sayisi: number;
}

export interface EditOverview {
  slug?: string;
  edit_json: {
    fps?: number;
    baslik?: string;
    cozunurluk?: number[];
    klipler?: EditClip[];
    ses?: EditAudioLayer[];
    klip_sesi_db?: number | null;
  };
  clip_meta?: EditClipMeta[];
  oneriler?: EditRecommendations;
  hareket_ready: boolean;
  anlar_ready: boolean;
  overlay_shots?: string[];
  exports: { name: string; rel_path: string; ext: string; mtime?: number; miks_durum?: 'tamam' | 'bayat' | 'kayitsiz'; miks_neden?: string }[];
}

export interface OtoStep {
  id: string;
  ad: string;
  durak: number;
  sekme: string;
  durum: 'tamam' | 'hazir' | 'bekliyor' | 'calisiyor' | 'hata';
  kaynak: 'yonetmen' | 'otomatik' | null;
  ozet: string;
}

export interface OtoStatus {
  film: string;
  durum: 'hazir' | 'calisiyor' | 'duraklatildi' | 'tamam' | 'hata';
  aktif_durak: number;
  mevcut_asama: string;
  sonraki_adim: string | null;
  sonraki_sekme: string | null;
  ozet: string;
  otomatik_onay_sayisi: number;
  h3_lisans_gerekli: boolean;
  /** Filmde H3 ile üretilecek plan var mı (yoksa arayüz H3 ifade/seçeneklerini gizler); eski sunucuda yok = var say. */
  h3_plani_var?: boolean;
  adimlar: OtoStep[];
  uyarilar?: string[];
  son_hata: string | null;
  /** Rehberin "şimdi" adımı yönetmen kararı bekliyorsa (örn. Ton ve stil onayı); pilot onun yerine ilerlemez. */
  rehber_karar?: { adim: string; ad: string; ozet: string; onay_eylem: string; hedef: { sekme: string; alt?: string; hikaye_sekmesi?: string } };
}

/** kod 'mimari' (three.js) plan parametreleri; bos alanlar sablon varsayilanini kullanir. */
export interface MimariParams {
  kat?: number;
  kat_yuksekligi?: number;
  plan?: 'kare' | 'dikdortgen' | 'L';
  genislik?: number;
  derinlik?: number;
  modul?: number;
  hareket?: 'crane' | 'orbit' | 'dolly' | 'sabit';
  gecis?: boolean;
}
