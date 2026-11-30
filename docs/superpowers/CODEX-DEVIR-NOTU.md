# CODEX devir notu: yönlendirici akış ve Görsel dünya (2026-11-30)

Amaç: Başka bir gözün akışı bağımsız incelemesi. Aşağıdakiler kodla doğrulanacak iddialardır, kesin hüküm değildir. Kanıt isteyin, katılmıyorsanız söyleyin.

## 1. Kullanıcının süreci (tasarımın kaynağı)
Kullanıcı bir hikâye anlatıcısı. Gerçek yaratıcı sırası:
1. Fikir/brif + sinopsis
2. Ton ve stil (sinopsis genel tonu, rengi, duyguyu belirler; yönetmen, renk, kurgu, ses tasarımı, soundtrack önerileri)
3. Kadro ve mekânlar (kim, nerede, hangi ortamda, ne konuşur, hangi aksiyona girer)
4. Senaryo
5. Sekans ayrıntıları (her sekansı zihinde canlandırma: kim neyi nasıl gördü, nereye koştu, nasıl baktı)

Kararlaştırılan tasarım: her ekranın üstünde tek rehber şeridi; pilot = "Otomatik ilerle"; tek kart/tek sekme takımı; "Görsel dünya" adı; küçük dilimler, her dilim sonrası kullanıcı bakar.

## 2. Bu oturumda yapılanlar (commit'ler `02e48a9`..`e993089`, push yok)
- `skills/sinema-studyo/workflow.json` (v2) + `scripts/_akis.py`: adım durumu (yapildi/simdi/kilitli), açık onay (`00_brief/akis_onay.json`, bayat mantığı).
- `gui/backend/routes/akis.py`: GET /akis, POST /akis/onay, DELETE /akis/onay/{adim}.
- `gui/frontend`: RehberSeridi (sayfaya duyarlı, onay eylemi), AkisRehberi, AutopilotBar ("Otomatik ilerle").
- `gui/backend/brief_draft.py`: dayanaklı "Senaryodan öner" (ton, yasak, referans, zorunlu için metinden alıntı zorunlu).
- Brief'ten "Yaratıcı Ayrıntılar" sekmesi kalktı; alanlar Görsel dünya > Ton ve stil sekmesinde, tek Kaydet.
- Doğrulama: vitest 241, tsc, vite build, pytest geçti; amat-6 üzerinde canlı sayfa yapısına bakıldı. **"Senaryodan öner" canlıda denenmedi.**

Not: ilk iki commit tek başına derlenmeyebilir (dosyalar dilimler arası iç içeydi). Tam test yalnız son hâlde çalıştı.

## 3. Açık sorunlar (öncelik sırasıyla, doğrulanması gerekenler dahil)
- **C. Üç farklı ilerleme sayacı:** Akış "Adım 4/8", pilot "4/13 adım", üst çubuk (sekme sayısı) 10. Kullanıcı hangisine güveneceğini bilemiyor. Hedef: tek sayaç, pilot sırası Akış'a (`workflow.json`) bağlı. Pilotun adım sırası bugün Akış'tan farklı.
- **D. Sayfa gidip gelme:** Rehber hedefi, Brief ve Görsel dünya arasında kullanıcıyı sık sayfa değiştirtiyor. Derin bağlantı mekanizması (`acilis`, `sekmeIstegi`, `tabIstegi`) üçe bölünmüş; tek bir hedef nesnesine indirilebilir mi?
- **E. Üç Kaydet, iki otomasyon düğmesi, "Durak" jargonu:** Görsel dünyada üst Kaydet artık brief + süreklilik'i birlikte yazıyor, ama LookDnaPanel kendi Kaydet'ini koruyor. Pilot çubuğunda "Durak 1: ..." ifadesi kullanıcı diline uymuyor. İki otomasyon düğmesi (rehber eylemi ile "Otomatik ilerle") rolleri net ayrışmıyor.
- **F. "Öner" tek tıkla iki adım yapıyor** (öneri üretimi + alan doldurma). Kullanıcı önce neyin değişeceğini görmeli mi? Mevcut davranış: boş alanları doldurur, dolu alanda `confirm` sorar, kaydetmez.
- **Tüketicisiz yaratıcı alanlar:** Brief'in çoğu yaratıcı satırı (ton, referans, zorunlu, izleyici, ses, müzik) üretim hattında okunmuyor; yalnız kurgu ve ton `_stil.py` tarafından kullanılıyor. `yasak` → continuity `kacinilacaklar` bağı yok. Kullanıcı yazıyor ama etkisi yok: en büyük güven sorunu. Önce hangi alanın nereye bağlanacağını belirleyin.
- **Kadro davranış alanları:** "Ne konuşur, hangi aksiyona girer" için karakter kartında alan yok.
- **Senaryo derinliği:** Sahne başına değer değişimi / dramatik yay alanı yok.
- **Sekans kartı:** Serbest anlatım yerine alanlar (kim ne gördü, nereye koştu, nasıl baktı); HERO sekanslara öncelik.
- **Kaldırılan işlev:** Brief ham metin (`brief.md`) kutusu "Yaratıcı Ayrıntılar" ile birlikte gitti; Ton ve stil sekmesine geri konabilir.
- **İzlenmeyen dosyalar:** `docs/superpowers/*.png` (5 önizleme) commitlenmedi.

## 4. Kurallar (CLAUDE.md'den, kısa)
- Önce plan, kullanıcı onayı sonra değişiklik. Görsel arayüz tercih edilir.
- Film üretimi yalnız `sinema-studyo` hattı ve Studio GUI üzerinden. Elle `sinema.py` scripti ya da tek seferlik kod yazılmaz.
- Test: `vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests skills/sinema-studyo/tests -q`; frontend: `cd gui/frontend && npx vitest run && npx tsc --noEmit -p . && npx vite build`.
- Türkçe, anti-slop dil (uzun tire ve klişe yok).

## 5. Beklenen çıktı
1. Yukarıdaki iddiaları kodla doğrulayın veya çürütün (dosya:satır).
2. Eksik gördüğünüz kırılmaları ekleyin.
3. Dilim sırası önerin (küçük, tek commit'lik, her biri kullanıcıya gösterilebilir).
4. Dosya değiştirmeden rapor yazın; uygulama kullanıcı onayından sonra.
