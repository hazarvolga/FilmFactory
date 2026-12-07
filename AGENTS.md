# FilmFactory Calisma Kurallari (`sinema-studyo` Zorunlu Hatti)

Bu depodaki tum film, fragman, kisa film ve sinematik AI video uretimleri **istisnasiz olarak `sinema-studyo` skill seti** (`skills/sinema-studyo/`) uzerinden yurutulur.

## 1. Zorunlu Tek Hat: `sinema.py`
- Proje acma, on-hazirlik, storyboard/previz, beste/muzik, ses/VO, cekim, kurgu, miks, lisans ve durum kontrolu **yalnizca** `skills/sinema-studyo/scripts/sinema.py` alt komutlariyla yapilir:
  - `sinema.py baslat`
  - `sinema.py besteci` (`tempo`, `maket`, `uret`, `qc`, `sec`, `birlestir`)
  - `sinema.py cekim`
  - `sinema.py kurgu`
  - `sinema.py miks`
  - `sinema.py lisans`
  - `sinema.py durum`
  - `sinema.py doctor`
- **Yasak:** Skill hattini atlayip tek seferlik ozel Python/shell scriptleri yazarak paralel veya kopuk uretim yapmak yasaktir. Bir alt arac eksikse veya hata verirse (ornegin ACE-Step cover modu yerine `--mod metin`), yine `sinema.py` icinden uygun parametrelerle ilerlenir.

## 2. Calisma Ortami ve Araclar
- **Python Ortami:** Tum `sinema.py` komutlari `vendor/videoturko/.venv/bin/python` (depo kokunden, ya da `$FILMFACTORY_ROOT/vendor/videoturko/.venv/bin/python`) ile calistirilir (`numpy` ve `cv2` kurulu; kurulum icin `docs/KURULUM.md`).
- **FFmpeg:** Homebrew `/opt/homebrew/bin/ffmpeg` (`9.0.2+`) kullanilir (`-vsync` yerine `-fps_mode passthrough`; `drawtext` olmadigi icin baslik kartlari Headless Chrome veya OpenCV ile uretilir).
- **Yerel Sunucu (`MLX-Serve`):** `http://127.0.0.1:11234`. MiniMax H3 cekimlerine (`sinema.py cekim`) gecmeden once 48 GB Unified Memory guvenligi icin buyuk MLX-Serve modellerinin bellekten bosaltilmasi hatirlatilir.

## 3. Onay, Onizleme ve Master Standartlari
- **Once Plan ve Onay:** GPU yogun islemlere (MiniMax H3 cekimi, 4K yukseltme) veya dosya/ayar degisikliklerine kullanicidan acik onay ve tahmini sure paylasmadan baslanmaz.
- **Gorsel Onizleme (GUI):** Uretilen storyboard, muzik adaylari, animatik ve video ciktilari kullanicinin rahatca incelemesi icin Finder'da (`open` / `open -R`) acilir.
- **Temiz kaynak, ayri renk katmani (`LOOK=0`):** Kaynak goruntu (Blender render, H3 take, 4K yukseltilmis master) her zaman temiz ve notr uretilir (`LOOK=0`, 10-bit HEVC `hvc1`); kaynaga sabit renk tonu veya yapay grain basilmaz. Renk ayri ve geri alinabilir katmanda verilir (`07_renk/grade.json`, `color.py` LUT; Blender `scene_mood` grade'i de bu katmana aktarilir, render'a basilmaz). Varsayilan teslim ic renkli master'dir; DaVinci Resolve secmelidir: temiz master + ayni LUT/CDL ile aktarilir.
- **Ses Standardi:** Final miks `-14 LUFS` yayin standardinda hazirlanir.

## 4. Yasayan Studyo Hafizasi ve Sureklilik Kurallari
- **Once Hafizayi Oku:** Her yeni film projesinde ve yeni oturumda `skills/sinema-studyo/references/ogrenilenler.md` dosyasi okunur; yeni bir teknik/gorsel ders ciktiginda buraya eklenip `bash scripts/skills-sync.sh` ile senkronize edilir.
- **Fotokopi Yasagi (Bolgesel Duzeltme = Image Edit):** Begenilen bir keyframe'de bolgesel duzeltme istendiginde sifirdan yeni gorsel uretilmez; mevcut kare temel alinarak `sinema.py gorsel duzelt --bolge` (kaba bolge icin `gorsel detay --bolge`) ile yalnizca istenen bolge duzenlenir.
- **3 Maddelik Keyframe Kapisi:** Yonetmene sunulmadan once her karede (1) bakis yonu (`seen from behind` / `side-profile`), (2) karakter/yaratik anatomisi (`bipedal` vb.), (3) fiziksel prop/isik tutarliligi (sahte kaynak kivilcimi, havada tekerlek yok) gozle dogrulanir.
- **Kinetik Kurgu:** Klipler yalnizca duz yapistirilmaz; `sinema.py vurus` beat-sync, J/L-cut ses kopruleri, punch-in zoom, impact shake ve sok hiz rampasi uygulanir.

## 5. Hikaye Hatti, Onay ve Model Kurallari (tum arayuzlerde gecerli)
- **Zincir:** anlatim (`00_brief/anlatim.md`) -> sinopsis -> senaryo sahneleri -> baglanti denetimi -> plan ve ses taslagi. Yalnizca `sinema.py hikaye ...` ile yazilir; ayrinti `skills/sinema-studyo/references/hikaye-akisi.md`.
- **Onay yönetmenindir, akışı kilitlemez.** Yalnız sert kapılar (bellek, H3 bölge ve lisans, kontrol gerekli keyframe, kilit keyframe, teslim) işi durdurur. Diğer eksik ya da bayat onaylar uyarıdır; yönetmen kararını sonucu görerek sonra verebilir. Ekrandan verilen onayda not isteğe bağlıdır. Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz; `h3_lisans_kabul` asla otomatik geçmez. Ust halka degisince alttaki "bayat" olur; var olan metin yalniz `--yeniden` ile ezilir.
- **Kimlikle sinirli:** sahnelerde mekan, saat, karakter ve nesne yalniz `continuity.json` kimligidir; kayitsiz oge `yeni_oneriler`e gider (iki ayri gemi iki ayri nesne kaydidir). Her uretimden once/sonra `hikaye baglanti --json` ile denetle.
- **Gorsel referanslar:** `gorsel karakter|mekan|nesne|isik|revize|kare-al|foto-ekle|nesne-plan|onayla`; gercek yerler icin kullanicinin fotografi (`foto-ekle`, `revize --foto`), yeniden ureterek icat edilmez.
- **Model secimi:** `sinema.py ayar modeller` (listele) ve `--sec rol=deger` (yaz); secim bos ise ilk hazir model.

## 6. Ekip Protokolu (Claude + Antigravity + Codex)
- Roller, kanallar ve paket dongusu tek kaynakta: `docs/superpowers/EKIP.md`. Her ajan oturum basinda okur.
- Antigravity uygular, Codex salt okunur denetler (`docs/superpowers/CODEX-HAT.md`), Claude test + merge + skills-sync yapar; GPU, H3 lisansi, yaratici onay ve push Hazar'indir.
- **Codex icin:** Denetim raporunu (ONAY/RET, testler, bulgular) her zaman `docs/superpowers/CODEX-HAT.md` sonuna `### [N] CODEX -> CLAUDE | tarih saat | ONAY/RET` basligiyla yaz; yalniz sohbette birakma. Kod dosyasi degistirme, commit atma. Claude seni tek seferlik oturumla da cagirabilir (`EKIP.md` §2a).
