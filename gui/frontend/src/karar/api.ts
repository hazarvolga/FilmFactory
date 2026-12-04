export { mediaUrl } from '../api';

import type { ProjectAspect } from '../lib/brief';
import type { SosyalUygulama } from '../lib/story';

export type PilotDurum =
  | 'bosta'
  | 'calisiyor'
  | 'karar_bekliyor'
  | 'bekliyor'
  | 'duraklatildi'
  | 'hata'
  | 'bitti';

export type OlayAdi =
  | 'basla'
  | 'duraklat'
  | 'devam'
  | 'durdur'
  | 'geri_sar'
  | 'karar_ver'
  | 'kip_sec';

export type KararKipi = 'otomatik' | 'yonetmen';

export interface KayitSatiri {
  adim: string;
  ad?: string;
  soz?: string;
  kaynak?: 'yonetmen' | 'otomatik';
  metin?: string;
}

export interface Pilot {
  durum: PilotDurum;
  adim: string | null;
  karar: string | null;
  sor: string[];
  gecmis: KayitSatiri[];
  uyarilar: KayitSatiri[];
  teslim: { codec: string; boyut: string } | null;
  son_hata: string | null;
  /** Hata olmayan bekleme nedeni (Paket1 G5: H3 için boş RAM yetmiyor); durum 'bekliyor' iken dolu. */
  bekleme_nedeni?: string | null;
  is?: { id?: string; gpu?: boolean } | null;
}

export interface OmurgaAdim {
  id: string;
  ad: string;
  durum: string;
  ekran: number;
  neden?: string;
  girdiler?: string[];
}

export interface PilotYaniti {
  pilot: Pilot;
  omurga: {
    adimlar: OmurgaAdim[];
    siradaki: string | null;
    kip: KararKipi;
  };
  ekranlar: Record<string, string>;
  karar_verisi?: Record<string, unknown>;
}

export interface ProjeOzeti {
  slug: string;
  title?: string;
  display_title?: string;
  aspect?: string;
  fps?: number;
  shot_count?: number;
  take_count?: number;
  selected_takes_count?: number;
  current_stage?: string;
  brief_gate_error?: string;
  h3_gate_error?: string;
  disk_bytes?: number;
  updated_at?: number;
}

export interface BriefVerisi {
  slug: string;
  brief_md: string;
  anlatim: string;
  content_line_count: number;
  territory: string[];
  h3_lisans_kabul: boolean;
  h3_gerekli: boolean;
  aspect: string;
  fps: number;
  brief_gate_error?: string | null;
  h3_gate_error?: string | null;
}

export interface BriefKaydetYaniti {
  brief?: BriefVerisi;
  sosyal_uygulama?: SosyalUygulama;
}

export interface ProjeDiskBilgisi {
  toplam_bayt: number;
  temizlenebilir_bayt: number;
  korunacak_bayt: number;
  final_var: boolean;
}

export interface ProjeTemizleYaniti {
  ok: boolean;
  mode: 'ara_dosyalar' | 'tum_proje';
  permanent: boolean;
  temizlenen_bayt?: number;
  silinen_bayt?: number;
  kazanilan_bayt?: number;
  toplam_bayt?: number;
}

export interface SaglikYaniti {
  status: 'ok' | 'degraded' | 'error';
  sinema_version: string;
  doctor_ok: boolean;
  ffmpeg_ok: boolean;
  ffmpeg?: string | null;
  issues?: string[];
  film_root?: string;
}

export interface TelemetriYaniti {
  ts?: string;
  ram: {
    total_gb: number;
    used_gb: number;
    available_gb: number;
    mlx_serve_rss_gb: number;
    mlx_serve_pid?: number | null;
    h3_preflight_ok: boolean;
    light_preflight_ok?: boolean;
    h3_warning?: string | null;
  };
  mlx_serve: {
    url: string;
    online: boolean;
    model_count: number;
    models: { id: string; state: string; capabilities?: string[] }[];
    ace_step_fsq_available?: boolean;
  };
  gpu: {
    busy: boolean;
    active_job_label?: string | null;
    external_process?: string | null;
  };
}

export interface IsOzeti {
  job_id: string;
  subcommand?: string;
  command_label: string;
  slug?: string | null;
  status: 'running' | 'done' | 'error' | 'stopped';
  started_at: string;
  is_gpu?: boolean;
}

export interface KuyrukVerisi {
  items: { id?: string; durum?: string; shot?: string }[];
  pending_minutes: number;
}

export interface DoctorMaddesi {
  seviye: string;
  ad: string;
  detay: string;
  ok: boolean;
  ne_icin?: string;
}

export interface DoctorYaniti {
  ok: boolean;
  items: DoctorMaddesi[];
  raw_error?: string;
  ace_step_capabilities?: {
    metin?: boolean;
    cover?: boolean;
    repaint?: boolean;
    missing_fsq_reason?: string | null;
  };
}

export interface ModelSecenegi {
  id: string;
  label: string;
  size_gb?: number;
  loaded?: boolean;
  installed?: boolean;
  fits?: boolean;
  note?: string;
  verified?: boolean;
}

export interface ModelRolu {
  role: string;
  title: string;
  help: string;
  current: string | null;
  options: ModelSecenegi[];
}

export interface ModellerYaniti {
  roles: ModelRolu[];
  free_gb: number;
  server_online: boolean;
  cache_only: string[];
}

export interface MlxBosaltYaniti {
  ok: boolean;
  count?: number;
  unloaded?: string[];
  mlx_rss_before_gb?: number;
  mlx_rss_after_gb?: number;
  mlx_rss_freed_gb?: number;
  bellek_serbest_birakilmadi?: boolean;
  bellek_ipucu?: string;
  telemetry?: TelemetriYaniti;
}

export interface KalitePolitikasi {
  prova_katman: 'taslak' | 'orta' | 'kilit';
  prova_adim: 4 | 6 | 8;
  final_katman: 'orta' | 'kilit';
  final_adim: 6 | 8;
}

export interface BulutSaglayici {
  id: string;
  name: string;
  role: string;
  env_var: string;
  docs_url: string;
  pricing_hint: string;
  auth_type: 'api_key' | 'cli_oauth';
  configured: boolean;
  source: 'saved' | 'env' | 'cli' | 'none';
  masked_key: string;
}

export interface BulutApilerYaniti {
  providers: BulutSaglayici[];
  store_path: string;
}

export interface McpIstemci {
  id: string;
  name: string;
  kind: 'json' | 'toml';
  path: string;
  file_exists: boolean;
  configured: boolean;
}

export interface McpDurumYaniti {
  server_exists: boolean;
  server_path: string;
  sdk_installed: boolean;
  api_url: string;
  clients: McpIstemci[];
  tools: { name: string; desc: string }[];
  json_snippet: string;
  toml_snippet: string;
  updated?: string[];
}

export class ApiHatasi extends Error {
  readonly status: number;
  readonly detail: string | null;

  constructor(status: number, detail: string | null) {
    super(detail || `HTTP ${status}`);
    this.name = 'ApiHatasi';
    this.status = status;
    this.detail = detail;
  }
}

async function yanitOku<T>(resp: Response): Promise<T> {
  if (resp.ok) {
    return (await resp.json()) as T;
  }
  let detail: string | null = null;
  try {
    const veri = (await resp.json()) as { detail?: unknown };
    if (typeof veri?.detail === 'string' && veri.detail.trim()) {
      detail = veri.detail.trim();
    }
  } catch {
    // JSON olmayan hata govdesi: status metni ile devam edilir.
  }
  throw new ApiHatasi(resp.status, detail);
}

export async function pilotOku(slug: string): Promise<PilotYaniti> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/pilot`);
  return yanitOku<PilotYaniti>(resp);
}

export async function olayGonder(
  slug: string,
  ad: OlayAdi,
  veri?: Record<string, unknown>,
): Promise<PilotYaniti> {
  const govde = veri !== undefined ? { ad, veri } : { ad };
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/pilot/olay`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(govde),
  });
  return yanitOku<PilotYaniti>(resp);
}

export async function saglikOku(): Promise<SaglikYaniti> {
  const resp = await fetch('/api/health');
  return yanitOku<SaglikYaniti>(resp);
}

export async function telemetriOku(): Promise<TelemetriYaniti> {
  const resp = await fetch('/api/system/telemetry');
  return yanitOku<TelemetriYaniti>(resp);
}

export async function kuyrukOku(): Promise<KuyrukVerisi> {
  const resp = await fetch('/api/queue');
  return yanitOku<KuyrukVerisi>(resp);
}

export async function isleriOku(): Promise<IsOzeti[]> {
  const resp = await fetch('/api/jobs');
  const veri = await yanitOku<{ jobs?: IsOzeti[] }>(resp);
  return Array.isArray(veri.jobs) ? veri.jobs : [];
}

export function isGunluguneAboneOl(
  jobId: string,
  onOlay: (ev: { type?: string; line?: string }) => void,
): () => void {
  const es = new EventSource(`/api/jobs/${encodeURIComponent(jobId)}/stream`);
  es.onmessage = (msg) => {
    try {
      const ev = JSON.parse(msg.data) as { type?: string; line?: string };
      onOlay(ev);
      if (ev.type === 'done' || ev.type === 'error') {
        es.close();
      }
    } catch {
      // bozuk satir yoksayilir
    }
  };
  es.onerror = () => {
    es.close();
  };
  return () => es.close();
}

export async function projeleriOku(): Promise<ProjeOzeti[]> {
  const resp = await fetch('/api/projects');
  const veri = await yanitOku<{ projects?: ProjeOzeti[] }>(resp);
  return Array.isArray(veri.projects) ? veri.projects : [];
}

export async function projeOlustur(
  slug: string,
  title: string,
  kip?: KararKipi,
): Promise<{ ok: boolean; slug: string }> {
  const resp = await fetch('/api/projects', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ slug, title }),
  });
  const res = await yanitOku<{ ok: boolean; slug: string }>(resp);
  if (kip) {
    await olayGonder(res.slug, 'kip_sec', { kip });
  }
  return res;
}

export async function briefOku(slug: string): Promise<BriefVerisi> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/brief`);
  return yanitOku<BriefVerisi>(resp);
}

export async function briefKaydet(
  slug: string,
  govde: { brief_md: string; territory: string[]; h3_lisans_kabul: boolean },
): Promise<BriefKaydetYaniti> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/brief`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(govde),
  });
  return yanitOku<BriefKaydetYaniti>(resp);
}

export async function formatKaydet(slug: string, aspect: ProjectAspect): Promise<{ aspect: ProjectAspect }> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/aspect`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ aspect }),
  });
  return yanitOku(resp);
}

export interface OneriKaynagi { hash: string; zaman: string; tur?: string }
export interface SenaryodanOneri {
  fields: Record<string, string>;
  dayanaklar?: Record<string, string>;
  uyarilar?: string[];
  kaynak?: OneriKaynagi | null;
}

/** Anlatımdan brief alanı taslağı (yerel model). Brief kaydedilmez; anlatım Hikâye ekranında zaten kayıtlı olduğundan yeniden yazılmaz. */
export async function briefTaslakIste(slug: string, cumle: string): Promise<{ fields: Record<string, string> }> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/brief/draft`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ cumle, kaydet: false }),
  });
  return yanitOku(resp);
}

/** Senaryodan ton, kurgu, yasak vb. önerisi. Brief'e hiçbir şey yazılmaz; yalnız öneri izi (oneri_kaynak.json) kaydedilir. */
export async function senaryodanOneriIste(slug: string): Promise<SenaryodanOneri> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/brief/draft-from-script`, { method: 'POST' });
  return yanitOku(resp);
}

/** GET /story'den yalnız öneri tazeliği için gereken iki alan. */
export async function oneriTazeligiOku(slug: string): Promise<{ senaryo_hash?: string; oneri_kaynak?: OneriKaynagi | null }> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/story`);
  return yanitOku(resp);
}

export async function anlatimKaydet(
  slug: string,
  metin: string,
): Promise<Record<string, unknown>> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/brief/anlatim`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ metin }),
  });
  return yanitOku<Record<string, unknown>>(resp);
}

export async function projeDiskOku(slug: string): Promise<ProjeDiskBilgisi> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/disk`);
  return yanitOku<ProjeDiskBilgisi>(resp);
}

export async function projeTemizle(
  slug: string,
  govde: { mode: 'ara_dosyalar' | 'tum_proje'; confirm_slug: string; permanent: boolean },
): Promise<ProjeTemizleYaniti> {
  const resp = await fetch(`/api/projects/${encodeURIComponent(slug)}/cleanup`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(govde),
  });
  return yanitOku<ProjeTemizleYaniti>(resp);
}

export async function finderdaAc(slug: string, relPath = '.'): Promise<void> {
  const resp = await fetch('/api/system/reveal', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ slug, rel_path: relPath }),
  });
  await yanitOku<{ ok: boolean }>(resp);
}

export async function doctorOku(): Promise<DoctorYaniti> {
  const resp = await fetch('/api/system/doctor');
  return yanitOku<DoctorYaniti>(resp);
}

export async function modelleriOku(): Promise<ModellerYaniti> {
  const resp = await fetch('/api/models');
  return yanitOku<ModellerYaniti>(resp);
}

export async function modelleriKaydet(
  secimler: Record<string, string>,
): Promise<ModellerYaniti> {
  const resp = await fetch('/api/settings/models', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ secimler }),
  });
  return yanitOku<ModellerYaniti>(resp);
}

export async function mlxBosalt(): Promise<MlxBosaltYaniti> {
  const resp = await fetch('/api/system/mlx/unload', { method: 'POST' });
  return yanitOku<MlxBosaltYaniti>(resp);
}

export async function mlxBaslat(): Promise<{ ok: boolean; telemetry?: TelemetriYaniti }> {
  const resp = await fetch('/api/system/mlx/launch', { method: 'POST' });
  return yanitOku<{ ok: boolean; telemetry?: TelemetriYaniti }>(resp);
}

export async function kalitePolitikasiOku(): Promise<KalitePolitikasi> {
  const resp = await fetch('/api/system/quality-policy');
  return yanitOku<KalitePolitikasi>(resp);
}

export async function kalitePolitikasiKaydet(
  policy: KalitePolitikasi,
): Promise<KalitePolitikasi> {
  const resp = await fetch('/api/system/quality-policy', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(policy),
  });
  return yanitOku<KalitePolitikasi>(resp);
}

export async function bulutApileriOku(): Promise<BulutApilerYaniti> {
  const resp = await fetch('/api/system/cloud-apis');
  return yanitOku<BulutApilerYaniti>(resp);
}

export async function bulutApiKaydet(
  provider: string,
  apiKey: string,
): Promise<{ providers: BulutSaglayici[] }> {
  const resp = await fetch(`/api/system/cloud-apis/${encodeURIComponent(provider)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ api_key: apiKey }),
  });
  return yanitOku<{ providers: BulutSaglayici[] }>(resp);
}

export async function bulutApiSil(
  provider: string,
): Promise<{ providers: BulutSaglayici[] }> {
  const resp = await fetch(`/api/system/cloud-apis/${encodeURIComponent(provider)}`, {
    method: 'DELETE',
  });
  return yanitOku<{ providers: BulutSaglayici[] }>(resp);
}

export async function bulutApiTest(
  provider: string,
): Promise<{ ok: boolean; message: string }> {
  const resp = await fetch(`/api/system/cloud-apis/${encodeURIComponent(provider)}/test`, {
    method: 'POST',
  });
  return yanitOku<{ ok: boolean; message: string }>(resp);
}

export async function mcpDurumOku(): Promise<McpDurumYaniti> {
  const resp = await fetch('/api/system/mcp');
  return yanitOku<McpDurumYaniti>(resp);
}

export async function mcpKur(): Promise<McpDurumYaniti> {
  const resp = await fetch('/api/system/mcp/install', { method: 'POST' });
  return yanitOku<McpDurumYaniti>(resp);
}
