# FilmFactory: amaç ve tüm spektrum (Codex için bağlam)

Önce bunu, sonra `CODEX-DEVIR-NOTU.md` ve `CODEX-HAT.md` dosyalarını oku. Ayrıntı için `README.tr.md`, `AGENTS.md`, `CLAUDE.md`, `docs/KATMAN-MIMARISI.md`, `docs/SEBEP-SONUC-GUNLUGU.md`.

## 1. Ürün ne ve kimin için
Apple Silicon (hedef makine: M5 Max, 48 GB) üzerinde tamamen yerel çalışan, yapay zekâ destekli sinema stüdyosu. Kullanıcı kısa film, fragman veya tanıtım filmini anlatır; sistem hikâyeyi, karakterleri, mekânları, nesneleri, keyframe'leri, müziği, ses efektlerini ve ilk kurguyu önerir. Her öneri önizlemesiyle gösterilir; kullanıcı onaylar ya da değiştirir. Hiçbir şeyi değiştirmeden "onayla" demeye devam eden de temiz bir master alır.

Durum: alfa, tek geliştirici, tek makine. Kalite yerel küçük modellerle sınırlı.

Kullanıcı: Hazar Volga Ekiz, kendini **hikâye anlatıcısı** olarak tanımlıyor (yazılımcı değil). Terminal ve komut satırından kaçınır, görsel arayüz ister. İletişim dili Türkçe.

## 2. Asıl hedef (iki mod birlikte)
1. **Tek tuşla otomatik üretim:** fikrini yazan biri "Otomatik ilerle"ye basar, süreç teslime kadar kendiliğinden gider.
2. **İsteyene elle müdahale:** aynı süreç adım adım, her ayrıntıda düzenlenebilir kalır.
Her adımın otomatik bir varsayılanı olmalı ve aynı adım elle düzenlenebilmeli. Otomatikte bile kullanıcıda kalanlar: hikâye/senaryo onayı (ajan uydurmaz), H3 lisans ve bölge kabulü, GPU süre onayı.

## 3. Şu anki işin amacı: akışı gerçek yaratıcı sürece uydurmak
Kullanıcının sırası: 1) fikir/brif + sinopsis, 2) ton ve stil (yönetmen, renk, kurgu, ses tasarımı, soundtrack), 3) kadro ve mekânlar (kim, nerede, ne konuşur, hangi aksiyona girer), 4) senaryo, 5) sekans ayrıntıları (her sekansı zihinde canlandırma).
Ürün bugün bundan farklı, teknik sırayla büyümüş (Brief, Süreklilik, Storyboard, Müzik...). Bu oturumda üstüne tek bir "yönlendirici akış" (rehber şeridi, `workflow.json`, açık onay) kuruldu. Hedef: kullanıcı her ekranda "şimdi ne yapmalıyım" sorusunun tek cevabını görsün, yazdığı her alanın üretimde bir etkisi olsun.

## 4. Spektrum: katmanlar ve dizinler
| Katman | Yer | Rol |
|---|---|---|
| Tek komut hattı | `skills/sinema-studyo/scripts/sinema.py` (+ `_*.py` modülleri) | baslat, hikaye, gorsel, besteci, cekim, kurgu, miks, lisans, oto, durum, doctor. **Üretimin tek yetkili yolu.** |
| Akış tanımı | `skills/sinema-studyo/workflow.json`, `skills/sinema-studyo/scripts/_akis.py` | adım sırası, yapıldı/şimdi/kilitli, açık onay (`00_brief/akis_onay.json`) |
| Otopilot | `skills/sinema-studyo/scripts/oto.py`, `_oto_kritik.py` | üç duraklı: ön prodüksiyon, prodüksiyon, teslim |
| Hikâye zinciri | `hikaye.py`, `_senaryo.py`, `_plan_ice.py`, `_sahne_zengin.py`, `_hazirlik.py` | anlatım, sinopsis, senaryo sahneleri, bağlantı denetimi, plan listesi içe aktarma |
| Süreklilik | `_sureklilik.py`, `_kimlik*.py`, `_look_dna.py`, `continuity.json` | karakter/mekân/nesne/saat kimlikleri, kilitli referanslar, Look DNA |
| Görsel | `gorsel.py`, `storyboard.py`, `_kamera.py`, Blender/GLB parçaları, cinecode (kodla sahne) | keyframe, kadro önizleme, 3B mekân |
| Ses | `besteci.py`, `ses.py`, `mix.py`, `beats.py` | ACE-Step müzik, Stable Audio SFX, TTS, -14 LUFS miks |
| Kurgu/teslim | `kurgu_cikar.py`, `lisans_raporu.py`, `afis.py`, `sosyal.py` | stile duyarlı kurgu, temiz 4K master (LOOK=0, 10 bit HEVC), lisans raporu, sosyal kesimler |
| Arayüz (GUI) | `gui/backend` (FastAPI, port 8742, `routes/*`), `gui/frontend` (React+Vite+TS), `gui/macos` | kullanıcının asıl yüzü |
| MCP | `mcp/filmfactory_mcp.py` | ajanlar için kontrol araçları (film_durum, oto_baslat, plan_ayarla...) |
| Yerel modeller | MLX-Serve `127.0.0.1:11234` (gemma, FLUX, ACE-Step, Kokoro, Stable Audio), `vendor/*` | GPU işi kilitli (`gpu_coordinator`), RAM sınırı 48 GB |
| Bellek ve kurallar | `docs/SEBEP-SONUC-GUNLUGU.md`, `skills/sinema-studyo/references/ogrenilenler.md`, `HANDOFF.md` | kararların gerekçesi, öğrenilmiş dersler |
| Üretilen filmler | `Filmler/`, `projects/` | film başına klasör (`00_brief`, `01_bible` ...). **Test canlı film verisine yazmamalı.** |

## 5. Bağlayıcı kurallar
- Film üretimi yalnız `sinema.py` hattı ve Studio GUI üzerinden. Tek seferlik script ile paralel üretim yasak.
- Python: `vendor/videoturko/.venv/bin/python`. FFmpeg: `/opt/homebrew/bin/ffmpeg`.
- Ajan hikâye onayı uydurmaz (`hikaye onayla --not` yalnız yönetmen sözüyle). `h3_lisans_kabul` ve `--kapi-atla` otomatik geçilemez.
- Sahnelerde mekân, saat, karakter, nesne yalnız `continuity.json` kimliğidir; kayıtsız öğe `yeni_oneriler`e gider.
- Bölgesel görsel düzeltme sıfırdan üretim değil, mevcut kare üstünde image edit.
- GPU yoğun işe başlamadan kullanıcı onayı ve süre tahmini.
- Dil: Türkçe, uzun tire ve klişe ("adeta", "büyüleyici") yok.
- Doğrulama: `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests skills/sinema-studyo/tests -q`; `cd gui/frontend && npx vitest run && npx tsc --noEmit -p . && npx vite build`.

## 6. Senin rolün
Bağımsız ikinci göz. Kod değiştirme. Claude'un yaptığı işi (commit'ler `02e48a9`..`2ac0855`) kullanıcının sürecine, yukarıdaki hedefe ve koda karşı sına. Çıktı ve mesaj biçimi `CODEX-HAT.md` içinde. Katılmadığın yeri açıkça söyle; "iyi görünüyor" kanıtsız kabul edilmez.
