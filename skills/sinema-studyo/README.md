# Sinema Stüdyo (`sinema-studyo`)

![Agent Skills](https://img.shields.io/badge/Agent%20Skills-SKILL.md-blue)
![Platform](https://img.shields.io/badge/macOS-Apple%20Silicon-black)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776ab)
![License](https://img.shields.io/badge/Code%20License-MIT-green)

**Senaryodan 4K teslime kadar, Mac'inde yerel çalışan tek parça bir AI film stüdyosu.**
Yönetmen beyni, süreklilik, çekim motorları, kurgu, renk, besteci, ses ve teslim departmanları tek bir
skill ve tek bir komut satırı (`sinema.py`) altında. Claude Code, Codex, OpenCode ve Google Antigravity
ile değişmeden çalışır (açık Agent Skills / `SKILL.md` standardı).

```mermaid
flowchart LR
  A["Brief + bölge kapısı"] --> B["Bible + continuity.json + skor felsefesi"]
  B --> C["Senaryo"] --> D["Storyboard tahtası + animatic"]
  D --> E["Çekim: H3 / LTX / ComfyUI"] --> F["Kurgu: FCPXML/EDL"]
  F --> G["Besteci: cue sheet → tempo → tema → ACE-Step"]
  G --> H["Ses: TTS, VO, foley, miks, stem"] --> I["4K conform, renk, jenerik, AI etiketi, lisans raporu"]
  I --> J["Dağıtım: dublaj + SRT, 9:16 kesimler, afiş, basın kiti"] --> K["Arşiv: yeniden üretim"]
  F -. "inceleme notları" .-> E
```

## Neden?

AI video araçları tek tek klip üretir; film ise süreklilik, kurgu, ses, müzik ve hak disiplini ister.
Bu paket her departmanı onay kapılarıyla bağlar ve ajanın "üret, göster, onay al" döngüsünde kalmasını sağlar.

Öne çıkanlar:

* **Besteci departmanı (yalnız ACE-Step):** Notaları ve zamanlamayı ajan yazar, sesi ACE-Step giydirir. Kesmelerden cue
  sheet, hit point'leri ölçü başına oturtan tempo haritası, kesin zamanlı maket (WAV + MIDI), ACE-Step cover/repaint,
  ölçülebilir müzik QC (tempo, hit hatası, ton, tema benzerliği, LUFS, diyalog bandı) ve zaman çizelgesine yerleştirme.
* **Ücretsiz ve yerel önce:** MiniMax H3, FLUX, ACE-Step, Stable Audio, Chatterbox (Türkçe dahil 23 dil), Kokoro, MuseTalk.
* **Sert lisans kapıları:** H3 bölge kilidi kod düzeyinde; ticari olmayan model tespiti; ses klonlama rıza kontrolü;
  otomatik `LICENSE_REPORT.md`.
* **Görsel masası:** karakter kartı ve mekân plakasından referanslı keyframe (Qwen-Image-Edit), bölge dışını birebir
  koruyan bölgesel düzeltme ve detay geçişi, monitör/TV ekranları için köşe sabitlemeli ekran katmanı.
* **Kurgucu:** sekansları an havuzuna böler, anları duyguyla etiketler, müziğin vuruşuna hızlanan ve hikâyeden kopmayan
  fragman ve ritim kurgusu kurar (itme, sarsıntı, flaş, glitch, karartma darbesi).
* **Dağıtım:** yerel dublaj (Chatterbox, orijinal sesle) + süre sığdırma + SRT + MuseTalk dudak eşleme; plan başına
  ağırlık merkezli 9:16 / 4:5 / 1:1 çerçeveleme ve 6/15/30 sn kısa kesimler; afiş ve basın kiti.
* **Yapım ofisi:** zaman kodlu yönetmen notlarını plan ve cue'ya bağlayan inceleme turu (Resolve marker EDL içe/dışa),
  gece GPU kuyruğu ve sabah raporu, sha256 manifestli yeniden üretilebilir arşiv.
* **DaVinci köprüsü:** FCPXML 1.8 (rol etiketli diyalog/müzik/efekt şeritleri) + CMX3600 EDL, nötr 4K 10-bit conform,
  `.cube` LUT, gerçek DX/MX/FX/AMB stem'leri.

## Gereksinimler

* **Zorunlu:** Python 3.10+, `ffmpeg` / `ffprobe` (`brew install ffmpeg python`).
* **Önerilen:** `numpy` (besteci, vuruş, görsel masası, dinamik kurgu), `mflux` (Qwen-Image-Edit; `uv tool install mflux`), [MLX-Serve](http://127.0.0.1:11234) ile FLUX, ACE-Step 1.5, Stable Audio, Kokoro.
* **Opsiyonel:** VideoTurko + MiniMax H3 (yerel video), `mlx-audio` (Chatterbox), `mlx-whisper` (transkripsiyon), MuseTalk 1.5 (dudak senkronu),
  `realesrgan-ncnn-vulkan`, `rife-ncnn-vulkan`, LTX-2/mlx-video veya ComfyUI, DaVinci Resolve.

Eksikleri tek komutla gör: `python3 scripts/sinema.py doctor`.

## Kurulum

```bash
git clone <repo> sinema-studyo && cd sinema-studyo
./install.sh --hedef claude,codex,opencode,antigravity   # klasörleri oluşturarak dört ajana kur
./install.sh --link                                       # geliştirme: kopya yerine sembolik bağ
./install.sh --dry-run                                    # nereye kurulacağını göster
```

| Ajan | Klasör |
|---|---|
| Claude Code | `~/.claude/skills/sinema-studyo` |
| Codex | `~/.agents/skills/sinema-studyo` |
| OpenCode | `~/.config/opencode/skills/sinema-studyo` (ayrıca `~/.claude` ve `~/.agents`'ı okur) |
| Antigravity | `~/.gemini/config/skills/sinema-studyo`, CLI: `~/.gemini/antigravity-cli/skills/sinema-studyo` |

Kurulum `~/.config/sinema-studyo/config.json` dosyasını `config.example.json`'dan oluşturur. Film kökünü,
VideoTurko yolunu, TTS sağlayıcısını ve motor köklerini buradan ayarla. Ortam değişkenleri önceliklidir:
`SINEMA_FILMLER`, `VT_ROOT`, `MLX_SERVE_URL`, `SINEMA_CONFIG`, `GOOGLE_TTS_API_KEY`.

## Hızlı başlangıç

Ajana doğal dille yaz:

> *"Sinema stüdyo ile 60 saniyelik bir kısa film yapalım. Yalnız Türkiye'de gösterilecek, gece, yalnızlık, konuşmasız; müzik solo çello ağırlıklı olsun."*

Ajan brief'i ve bölgeyi netleştirir, onayından sonra klasörü kurar, her GPU işinden önce `--dry-run` ve süre tahmini gösterir.

Elle kullanım:

```bash
S=~/.claude/skills/sinema-studyo/scripts
python3 $S/sinema.py baslat kisa-film --baslik "Kısa Film"
python3 $S/sinema.py storyboard tahta Filmler/kisa-film
python3 $S/sinema.py cekim Filmler/kisa-film --dry-run
python3 $S/sinema.py kurgu Filmler/kisa-film
python3 $S/sinema.py besteci spot Filmler/kisa-film
python3 $S/sinema.py besteci tempo Filmler/kisa-film
python3 $S/sinema.py besteci maket Filmler/kisa-film --cue 1M1
python3 $S/sinema.py besteci uret Filmler/kisa-film --cue 1M1 --dry-run
python3 $S/sinema.py ses tts --metin "Her şey bir kararla başlar." --dil tr --out Filmler/kisa-film/06_ses/vo/VO1.wav
python3 $S/sinema.py miks plan Filmler/kisa-film
python3 $S/sinema.py lisans Filmler/kisa-film
python3 $S/sinema.py durum Filmler/kisa-film
python3 $S/sinema.py dublaj hazirla Filmler/kisa-film          # sonra çeviriler, uret, srt, surum
python3 $S/sinema.py sosyal kisa Filmler/kisa-film --sure 15 --oran 9:16
python3 $S/sinema.py afis afis Filmler/kisa-film --baslik "GECE" --plan sc02_sh03
python3 $S/sinema.py kuyruk calistir --bitis 08:00
python3 $S/sinema.py arsiv paketle Filmler/kisa-film --medya secili --zip
```

Tüm komutlar: `python3 $S/sinema.py yardim`. Her betik `--help` ile ayrıntı verir.

## Paket içeriği

| Yol | Açıklama |
|---|---|
| `SKILL.md` | Stüdyo yönergesi: departmanlar, aşamalar ve onay kapıları, motor ve lisans kuralları |
| `scripts/sinema.py` | Tek giriş noktası (24 komut) |
| `scripts/_ortak.py` | Yol, ayar, take-log ve edit.json yardımcıları |
| `scripts/besteci.py` | Film müziği departmanı |
| `scripts/ses.py`, `mix.py` | Seslendirme, VO tedavisi, dudak senkronu, miks, stem, LUFS |
| `scripts/cekim_kuyrugu.py`, `motor.py` | H3 kuyruğu ve profil tabanlı diğer motorlar |
| `scripts/gorsel.py`, `dinamik.py` | Görsel masası; an havuzu ve dinamik kurgu |
| `scripts/storyboard.py`, `frames.py` | Storyboard tahtası, animatic, pafta, dikiş |
| `scripts/kurgu_cikar.py`, `beats.py`, `color.py`, `finish.py` | Kurgu/conform, vuruş, renk, bitirme |
| `scripts/mlx_medya.py` | MLX-Serve: FLUX, ACE-Step, Stable Audio, Kokoro |
| `scripts/film_baslat.py`, `durum.py`, `lisans_raporu.py`, `doctor.py` | Yapım ofisi: klasör, durum, lisans, kurulum |
| `scripts/inceleme.py`, `kuyruk.py`, `arsiv.py` | İnceleme turu, gece kuyruğu, arşiv |
| `scripts/dublaj.py`, `sosyal.py`, `afis.py` | Dil sürümleri ve altyazı, sosyal kesimler, afiş ve basın kiti |
| `references/` | CAPP sinema referansları, süreklilik, H3, kurgu-renk, ses, film müziği, besteci zanaatı, lisans |
| `engines/` | Motor profilleri (`videoturko-h3`, `ltx-mlx`, `comfyui`, `custom-cli`) |
| `templates/` | STATE, brief, continuity, shotlist, edit, sound, mix, cue_sheet, score_plan, rights, künye |
| `tests/smoke.py` | GPU ve model gerektirmeyen uçtan uca duman testi |

## Ölçülmüş performans (Apple M5 Max 40 GPU, 48 GB)

| İşlem | Çözünürlük ve kare | Süre |
|---|---|---:|
| MiniMax H3 taslak (T2V) | `640×384`, 56 kare | 69 sn |
| MiniMax H3 taslak (I2V / zincir) | `640×384`, 56 kare | 100 sn |
| MiniMax H3 uzun tek geçiş | `640×384`, 209 kare | 7 dk 8 sn |
| MiniMax H3 kilit | `1344×768`, 56 kare | 9 dk 20 sn |
| Real-ESRGAN 4K 10-bit | `640×384` → 4K, 56 kare | 59 sn |
| Real-ESRGAN 4K 10-bit | `1344×768` → 4K, 56 kare | 3 dk 39 sn |

ACE-Step, Chatterbox, MuseTalk ve FLUX süreleri henüz ölçülmedi; ilk kullanımda ölçülüp STATE.md'ye yazılır.

## Test

```bash
python3 tests/smoke.py          # geçici bir film kurar, tüm komutları dry-run / sentetik medya ile çalıştırır
```

## Lisans ve etik

* Kod ve belgeler **MIT**. Model ağırlıkları dahil değildir; her modelin lisansı kullanıcının sorumluluğundadır
  (`references/lisans.md`). Atıflar: `CREDITS.md`.
* **MiniMax H3:** AB, Birleşik Krallık, Güney Kore ve ABD'de kullanılamaz/dağıtılamaz/gösterilemez; kamuya açık
  paylaşımda görünür AI etiketi zorunlu; yıllık \$20M üzeri gelirde yazılı izin.
* Gerçek kişi benzerliği, izinsiz ses klonlama ve izinsiz marka/logo kullanımı yasaktır. MusicGen (CC-BY-NC) kullanılmaz.
