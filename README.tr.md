# FilmFactory

[English](README.md) | **Türkçe**

[![Lisans: Ticari Olmayan Test](https://img.shields.io/badge/lisans-Ticari%20Olmayan%20Test-red.svg)](LICENSE)
![Platform: macOS, Apple Silicon](https://img.shields.io/badge/platform-macOS%20%C2%B7%20Apple%20Silicon-lightgrey)
![Durum: alfa](https://img.shields.io/badge/durum-alfa-orange)

Apple Silicon için yerel çalışan, yapay zekâ destekli bir sinema stüdyosu. Kısa film, fragman ya da tanıtım filmini
anlatırsınız; FilmFactory hikâyeyi, karakterleri, mekânları, nesneleri, keyframe'leri, müziği, ses efektlerini ve ilk
kurguyu önerir, her öneriyi önizlemesiyle gösterir, siz her birini onaylar ya da değiştirirsiniz. Hiçbir şeyi
değiştirmeden yalnızca "onayla" demeye devam ederseniz de temiz, yayın standardında bir master üretir.

Her şey kendi makinenizde çalışır: planlama, görsel, müzik ve ses üretimi, kurgu ve mastering. Tek bir hat
(`skills/sinema-studyo/scripts/sinema.py`) ve tek bir sakin web arayüzü (`gui/`) aynı komutları kullanır.

> **Durum: alfa.** Tek kişi tarafından, tek makinede (Apple M5 Max, 48 GB) geliştirildi. Kalite, kullandığı küçük yerel
> modellerle sınırlıdır ve bazı parçalar temiz bir makinede henüz doğrulanmadı (bkz. [Sınırlar](#sınırlar)).
> Belgelerin çoğu Türkçedir.

## Ne yapar

- **On adımlı Studio arayüzü** (Brief → Süreklilik → Storyboard → Müzik → Ses → Çekim → Dailies → Kurgu → Master →
  Lisans). Her adım hazır bir öneri ve önizlemeyle açılır. Otomatik kararlar `otomatik` etiketiyle gösterilir; yönetmen
  hepsini tek tıkla değiştirebilir.
- **Üç duraklı otopilot:** ön prodüksiyon (brief'ten storyboard'a), prodüksiyon (müzik, çekim, kurgu), teslim (master,
  kalite kontrol, lisans raporu). Her durakta durup düzenleyebilirsiniz.
- **Süreklilik masası:** karakter, mekân, nesne ve günün saati için üretilmiş önizlemeler, kilitli referanslar ve plan
  bağlantıları. Keyframe'ler yalnızca metinden değil, kilitli referanslardan üretilir.
- **İstem değil kapı:** yerel görü modeli her keyframe'deki kişileri sayar, bir karakteri ikileyen kareyi yeniden
  üretir. Gerçekçiliği kritik nesneler (gemi, araç, yapı, silah, dönem eşyası) için *gerçekçilik kritik* bir yol vardır:
  Wikimedia Commons'ta lisanslı gerçek bir kaynak görsel bulunur, görü modeliyle puanlanır, yapı kartına dönüştürülür,
  referans bundan türetilir ve her kare bu karta göre denetlenir.
- **Ses:** birden fazla adaylı ve otomatik kalite kontrollü müzik (ACE-Step), görüntüdeki ölçülmüş hareket tepelerine
  oturtulan ses efektleri (Stable Audio), ortam sesi yatakları ve -14 LUFS seviyeli, seviye bilinçli miks.
- **Stile duyarlı kurgu:** kurgucu stili ön ayarları (Murch, Schoonmaker, Menke ve diğerleri) take seçimini ve vuruşa
  oturan kesmeyi yönlendirir; plan geçişleri kare benzerliğiyle eşleştirilir.
- **Temiz masterlar:** 10 bit HEVC, Rec.709, görüntüye işlenmiş bir look yok; DaVinci Resolve'da renk düzenleme için.
  AI yükseltme ham take'lere uygulanır (Real-ESRGAN), kurgu ondan sonra nihai çözünürlükte yeniden kurulur.
- **Kodla üretilen planlar:** [cinecode](THIRD_PARTY.md) üzerinden HTML Canvas ve three.js sahneleri; video modellerinin
  dalgalandırdığı dikey çizgileri tam düz tutan bir mimari şablon dâhil.
- **Lisans ve bölge kapısı:** MiniMax H3 video modeli bazı bölgeleri kısıtlar; Studio, herhangi bir çekim adımı
  açılmadan önce gösterim bölgesini ve lisans beyanını sorar ve bir lisans raporu yazar.

## Gereksinimler

- Apple Silicon'lu bir Mac. Proje 48 GB birleşik bellekte geliştirildi; daha küçük makineler denenmedi.
- Araçlar: Homebrew FFmpeg (`/opt/homebrew/bin/ffmpeg`, 9+), Node (isteğe bağlı cinecode kare yakalama için 22+; arayüz
  derlemesi npm kullanır), Git.
- Yerelde `http://127.0.0.1:11234` adresinde çalışan MLX-Serve (macOS uygulaması) ve seçtiğiniz modeller (sohbet + görü,
  görsel, müzik, ses, konuşma). Bu depoda model ağırlığı ya da üçüncü taraf kaynak kodu **yoktur**.
- `vendor/videoturko/.venv` altında NumPy ve OpenCV içeren bir Python 3.12 sanal ortamı. Bu ortam, bu depoya dâhil
  olmayan ayrı `videoturko` H3 hattından gelir (bkz. `docs/KURULUM.md`).

## Hızlı başlangıç

```bash
git clone https://github.com/hazarvolga/FilmFactory.git && cd FilmFactory
export FILMFACTORY_ROOT="$PWD"
./scripts/bootstrap.sh                 # vendor.lock'ta sabitlenmiş üçüncü taraf depolar (isteğe bağlı)
(cd gui/frontend && npm install && npm run build)
./gui/start.sh                         # sonra http://127.0.0.1:8742 adresini açın
```

Komut satırı, arayüzün kullandığı aynı hat:

```bash
PY=vendor/videoturko/.venv/bin/python
$PY skills/sinema-studyo/scripts/sinema.py doctor                 # kurulumu denetle
$PY skills/sinema-studyo/scripts/sinema.py baslat filmim --baslik "Filmim"
$PY skills/sinema-studyo/scripts/sinema.py oto baslat Filmler/filmim --durak 1
```

Film klasörleri (`Filmler/<slug>/`) sizin işinizdir ve bilerek sürüm kontrolüne alınmaz.

## Depo yapısı

```
skills/sinema-studyo/   hat: sinema.py, testler, referanslar (ders defteri: references/ogrenilenler.md)
gui/backend/            FastAPI servisi (http://127.0.0.1:8742)
gui/frontend/           React + TypeScript + Vite arayüzü
docs/                   kurulum rehberi, lisans matrisi, mimari, tasarım belgeleri (docs/superpowers/specs)
scripts/                bootstrap, skill senkronu, yardımcılar
vendor.lock             sabitlenmiş üçüncü taraf depolar (indirilir, asla commit edilmez)
```

## Testler

```bash
vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests skills/sinema-studyo/tests -q   # birim + entegrasyon
vendor/videoturko/.venv/bin/python skills/sinema-studyo/tests/smoke.py                          # duman testi, GPU gerekmez
(cd gui/frontend && npm test && npx tsc -b && npm run build)   # arayüz bileşen testleri (vitest)
```

## Sınırlar

- Küçük yerel modeller tarihsel ya da mühendislik doğruluğunu garanti edemez. Gerçekçilik kritik yol "kaynağa benzer ve
  karta uyar" der, "doğrudur" demez. Kesin geometri için plan, ölçülü 3B modellerdir.
- Temiz bir makinede henüz doğrulanmadı; bootstrap ve kurulum rehberi düzeltme gerektirebilir.
- Bazı otomatik kalite kontrolleri (görü puanlaması, yapı kartı denetimi) 4B sınıfı bir görü modeline dayanır ve eşikleri
  ilk tahminlerdir.
- Proje sahibinin çalışma düzeni `CLAUDE.md` ve `AGENTS.md` dosyalarındadır; yapay zekâ kodlama ajanları için yazılmıştır.

## Ağ ve gizlilik

Varsayılan olarak her şey yereldir. Ağ yalnızca şunlar için kullanılır: `scripts/bootstrap.sh` (sabitlenmiş depoların git
klonları), gerçekçilik kritik nesneler için Wikimedia Commons araması (yalnızca nesne arama sorgusu gider; film adı,
brief ya da kişisel veri makinenizden çıkmaz) ve yapılandırırsanız isteğe bağlı Google metinden sese sağlayıcısı.

## Lisanslar

FilmFactory'nin kendi kodu [Ticari Olmayan Test ve Değerlendirme Lisansı (Tüm Hakları Saklıdır)](LICENSE) kapsamındadır: geliştiriciler yalnızca kişisel test ve değerlendirme amacıyla çalıştırabilir; yazılı izin olmadan ticari kullanım ve yeniden dağıtım kesinlikle yasaktır. Üçüncü taraf araç ve modeller kendi lisanslarını korur:
[THIRD_PARTY.md](THIRD_PARTY.md) ve [docs/LISANS-MATRISI.md](docs/LISANS-MATRISI.md). Modelleri kendi koşullarıyla siz
indirirsiniz; ücretli işten önce ticari koşulları kontrol edin. Yalnızca ticari olmayan araçlar kabul edilmez
([CONTRIBUTING.md](CONTRIBUTING.md)).

HyperFrames tabanlı önceki araç çantası README'si [docs/ARAC-CANTASI.md](docs/ARAC-CANTASI.md) olarak saklanır.
