# Faz 1: Çekim ve pilot düzeltmeleri

Kaynak: Gece Limanı uçtan uca testi (2026-12-05), yönetmen onayı "Onaylıyorum, başla".
Depo: FilmFactory (main üzerinde 5b44c2e). Kod: `skills/sinema-studyo/scripts/`, testler `skills/sinema-studyo/tests/`.
Python: `vendor/videoturko/.venv/bin/python -m pytest`.

## Genel kurallar
- Her davranış değişikliği TDD: önce kırmızı test, sonra kod. Testler canlı film verisine dokunmaz (tmp_path fikstürleri).
- Ajan onay yazmaz, `--kapi-atla` kullanmaz, `h3_lisans_kabul` / `remotion_lisans_kabul` asla otomatik geçmez.
- Eski GUI (`gui/frontend`) koduna dokunma. LOOK=0. Gizli anahtar yok.
- Kullanıcıya dönük metin Türkçe; "adeta", "büyüleyici" ve uzun tire (—) yok.
- Her madde ayrı commit; mesaj sonu: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Push yok.
- Sonda tüm `skills/sinema-studyo/tests` ve `gui/backend/tests` takımlarını çalıştır.

## Kanıt (test filmi: codex-gui-spa/.runtime/filmler/gece-limani, YALNIZ OKU)
- sh01/sh02 plan türü `duragan`, eylem "waits/gazes", zengin promptun subject_action'ı "stands motionless" diyor.
  H3 takeleri 8 karede neredeyse aynı (slayt gibi). `04_cekim/sheets/*.jpg`.
- `orta` katmanı 56 kare = 24 fps'te 2,33 sn; plan 6 sn. (`cekim_kuyrugu.py` KATMAN tablosu, satır ~61; 17k+5 ızgarası satır ~122.)
- Tüm takeler RED: gürültü 1,58-2,01 (> 1,5), orta akış 0,11-0,18 (> 0,05). `kapi_olc` satır ~795. Pilot `--yeniden-dene 3` ile
  her planı 3 kez yeniden çekti.
- SPA "Durdur" pilot.json'u `bosta` yaptı ama `sinema.py pilot yurut` → `sinema.py cekim` → `sd-cli` süreçleri çalışmaya devam etti
  (`pilot.py:271`, `_pilot_kayit.py:15`).
- Keyframe'de brief'te olmayan bir levha (elinde) ve beyaz tente var.

## Görevler

### 1.1 Durağan plan da canlı olmalı
- `_tarif.py` plan türü `duragan` (kamera sabit) karakterin donması demek değil. Durağan, takip vb. tüm türlerde zengin promptun
  subject_action'ı en az bir küçük fiziksel eylem (nefes buharı, baş dönüşü, el hareketi, giysinin rüzgârda oynaması) ve
  camera_motion / environment en az bir ortam hareketi (yağan kar, dalga, duman, ışık titremesi) içermeli.
- `_prompt_zengin.py` model yönergesine bu kural eklenir; `_prompt_denetim.py` öz-denetimine sert kural eklenir:
  subject_action "motionless / stands still / frozen / does not move / perfectly still" gibi tam hareketsizlik ifadeleri içeriyorsa
  ve hiçbir eylem fiili yoksa hata (kural adı `hareketsiz_ozne`). Ortam hareketi yoksa yumuşak uyarı (`ortam_hareketi`).
- Kurucu (model dışı) yol da (`_tarif.py` 333-345 civarı ve `_niyet.py`) durağan eylemi "waits, held in a locked-off frame" yerine
  küçük eylemle tarif etsin (ör. "waits, breath fogging, glances toward the sea").
- Test: durağan fikstürle model yanıtı "stands motionless" → 422 / yeniden deneme; eylemli yanıt geçer.

### 1.2 Kare sayısı plan süresini izlesin
- `cekim_kuyrugu.py`: istenen kare = plan `duration_s` × 24, 17k+5 ızgarasına en yakın değere yuvarlanır, katmanın ölçülmüş üst
  sınırıyla kırpılır. Kırpıldığında take-log `not` alanına ve çıktıya "plan 6 sn, katman orta en fazla 2,3 sn çekebiliyor" gibi
  açık uyarı yazılır. Katman tablosundaki sınırları DEĞİŞTİRME (bellek ölçümü GPU ister, yönetmen onayı gerekir); yalnız
  `taslak` gibi daha uzun çekebilen katman varsa ve plan uzunsa öneri olarak uyarıya yaz.
- Kurgu tarafında kısa klip plan süresine dondurularak (`tpad stop_mode=clone`) uzatılıyorsa bunu tespit et: uzatma oranı 1,5'tan
  büyükse kurgu uyarısı üret ("klip plan süresinin %39'u; donmuş kare kalır"). Dondurma yerine planın süresinin klip süresine
  indirilmesini öner (otomatik değiştirme).
- Test: süre→kare yuvarlama, sınır kırpma uyarısı, kurgu uyarısı.

### 1.3 RED yeniden denemesi akıllı olsun
- `cekim_kuyrugu.py` 1157 civarı: RED nedeni sınıflandırılır: `gurultu` (gürültü > 1,5, akış iyi), `donuk` (akış <= 0,05),
  `kare` (kare sayısı uyuşmuyor). `donuk` ve `kare` için yeniden deneme sürer. `gurultu` için en fazla 1 yeniden deneme yapılır ve
  ikinci de yalnız gürültüden RED olursa en düşük gürültülü take YEDEK olarak işaretlenir, uyarı yazılır ("gürültü sınırın üstünde,
  yönetmen dailies'te karar versin"). Seçim (SECILDI) yine yönetmenin; ajan seçmez.
- take-log `hata_sinifi` alanına neden yazılır.
- Test: üç nedenin sınıflandırılması ve deneme sayıları.

### 1.4 Durdur süreçleri gerçekten kapatsın
- `pilot.py` 271 `durdur` (ve `duraklat` için yalnız sonraki adımda durma): pilot yürütücü sürecin PID'i pilot kaydına yazılır
  (`yurutucu_pid` ya da mevcut alan); durdurulunca süreç grubu (os.killpg, start_new_session ile başlatılmışsa) SIGTERM, 10 sn
  sonra hâlâ yaşıyorsa SIGKILL. Alt süreçlerin (`sinema.py cekim`, `sd-cli`) de kapanması sağlanır. Yarım kalan take dosyası
  take-log'a `hata_sinifi=durduruldu` ile yazılır ya da hiç yazılmaz; yarım mp4 bırakılmaz (silmek yerine `.yarim` uzantısı).
- Backend (`gui/backend`) pilot durdur ucu bu yolu çağırıyorsa ayrıca uç testi.
- Test: sahte uzun alt süreç başlatan bir yürütücüyle durdur → tüm ağaç ölür.

### 1.5 Test bulguları
a) H3 lisans kapısı pilot başında değil, ilk H3 çekiminden hemen önce durdursun (`pilot.py:101, 361`). Lisans yoksa ön-hazırlık,
   hikâye, storyboard, kod motoru planları ilerler; H3 adımında pilot `bekliyor` + neden "H3 lisansı kabul edilmedi" olur.
b) Brief'te H3 plan sayısı belirtilmişse ("2 H3", "iki H3 planı", "H3 ile 2 plan") pilot plan taslağında en fazla o kadar plana
   `engine=h3` atar, kalanları kod/diğer motora verir (`oto.py` / `_kod_yonlendirici.py`). Test brief metinleriyle.
c) Zirve/doruk planı (sekansın en yüksek dramatik noktası, `yaklasma` gibi) `iki_kare` türü almıyorsa son kare üretilmez; pilot
   zirve rolündeki plana iki_kare'li tür (`zirve`) atasın ya da son kare üretimini açsın. Plan türü seçim kodunu bul (`_tarif.py`,
   `_niyet.py`).
d) `renk_temizle` (`_prompt_zengin.py:584`) renk kelimesini silince cümle "soften into a blurred." gibi yarım kalmasın: renk sıfatı
   bir isimden önce geliyorsa yalnız sıfat silinir; cümle isimsiz kalacaksa cümle bütünüyle atılır. Test: "soften into a blurred
   teal haze." → "soften into a blurred haze."
e) Avoid listesinde 1-2 harfli ya da harf olmayan çöp maddeler ("j,") atılsın (`avoid_kurtar` ve normal yol).
f) Brief ve süreklilikte olmayan, keyframe'e sızan eşyalar: keyframe istemine (FLUX) ve H3 avoid'ine "no props in hands unless
   listed; no tents, canopies, signs, boards" türünden kayıt dışı eşya yasağı eklensin; kayıtlı nesneler (continuity props)
   hariç tutulur.
g) RAM boşaltma ucu Çekim adımında da çağrılabilir olsun: arka uçta zaten varsa yalnız SPA faz 3'te bağlanır; burada arka uç
   ucunun Çekim bağlamından da çalıştığını test et.

## Bitti tanımı
Tüm maddeler commitli, takımlar yeşil, rapor dosyası `.superpowers/sdd/faz1-rapor.md`: her madde için değişen dosyalar, testler,
açık kalan riskler.
