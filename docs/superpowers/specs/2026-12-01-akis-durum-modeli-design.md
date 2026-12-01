# Akış yeniden kurgusu, 1. parça: durum modeli (paralel sayfa)

Tarih: 2026-12-01 · Durum: **YERİNE GEÇİLDİ** (bkz. `2026-12-01-akis-tek-sayfa-design.md`; durum modeli oradaki tek sayfa tasarımına birleştirildi) · Eski durum: ONAY BEKLİYOR · Kapsam: küçük/orta · Geri dönüş: `restore/2026-12-01-akis-yeniden-kurgu-oncesi`

## Niyet ve neden
Bugün "bu adım güncel mi?" sorusunun cevabı parça parça (hikâye halkaları, niyet, storyboard, tema, miks imzası, lisans) ve ekran bunu tek dille göstermiyor; GUI durum hataları (yanlış "Tamam") hep bu dağınıklıktan çıktı. Hedef: her adım için tek bir durum sözlüğü ve "eskimiş" nedeninin görünür olması. Yönetmen neyi yeniden üretmesi gerektiğini her an görsün.

## Hedefler
- 5 durum: **boş** (çıktı yok), **öneri** (taslak/model önerisi var, onay yok), **onaylı** (yönetmen onayı kayıtlı ve geçerli), **kilitli** (onay + kilit kaydı), **eskimiş** (çıktı var ama dayandığı üst adım/dosya sonradan değişti; sebep yazılı).
- Durum mantığı TEK yerde, saf Python (`skills/sinema-studyo/scripts/_durum_model.py`), testli; GUI yalnız çizer.
- Mevcut 10 adım/sekme aynen korunur (bu parça adım sırasını DEĞİŞTİRMEZ; sıra 2. ve 3. parçada).

## Hedef dışı
- Adım sırası, müzik modu, Look bible ayrı adım, kilit kapıları, üç kolonlu ekran, plan çekmecesi (2–4. parçalar).
- Mevcut sayfaların ve uçların davranışı. Pilot (`oto.py`) ve onay yazma yolları.

## Kaçınılacaklar (yapılırsa başarısızlık sayılır)
- Eskimişliği tahmin etmek: gerçek bir sinyal yoksa durum "izlenmiyor" yazar, "güncel" demez (fail-closed).
- Onayı gizlemek ya da uydurmak: kayıt değişmişse onay "eskimiş" görünür, silinmez, yeniden yönetmen sözüyle verilir.
- Mevcut sayfayı bozmak.

## Kısıtlar
- Mevcut arayüz korunur: yeni model ayrı bir sayfada, mevcut sayfanın kopyası üzerinde; iki sayfa arasında geçiş bağlantısı.
- Yeni uç salt okunur; dosya yazmaz.
- Tasarım (kullanıcı kararı): flat, minimal, modern; sekmeli yapı; compact yoğunluk; yuvarlak buton yok; okunurluk öncelikli (yeterli kontrast, okunur boyut ve satır aralığı).

## Yaklaşımlar
- **A. Yalnız istemcide türet:** yeni sayfa mevcut `/state` ve `/akis` verisinden 5 durumu tarayıcıda hesaplar. Hızlı, backend'e dokunmaz; ama durum kuralı arayüzde kalır, test ve doğruluk zayıf.
- **B. Backend'de saf modül + yeni salt okunur uç (ÖNERİLEN):** `_durum_model.py` durumu hesaplar, `GET /api/projects/{slug}/akis2` döner, yeni sayfa çizer. Mevcut uçlara dokunulmaz. Kural tek yerde ve testli; sayfa silinse bile model kalır.
- **C. Mevcut `/state` ve `/akis` uçlarını genişletmek:** mevcut arayüzü riske atar, "mevcut sayfayı koru" kararıyla çelişir. Elendi.
Seçim: **B** (kullanıcı "paralel sayfa" istedi; B bunu en güvenli karşılar).

## Adım başına durum kaynağı (mevcut sinyaller; yenisi icat edilmez)
| Adım | boş | öneri | onaylı / kilitli | eskimiş sinyali (bugün var) |
|---|---|---|---|---|
| Brief | zorunlu alan eksik | n/a | brief tam | n/a |
| Hikâye (sinopsis, senaryo) | `yok` | `taslak` | `onayli` | `bayat` (üst halka değişti) |
| Ton ve stil | kural yok | kural var, onay yok | `akis_onay.json` | bayat mantığı (`_akis.py`) |
| Kadro/mekân, Look DNA | kimlik yok | kimlik var, kilit yok | `kilitli` bayrağı, kimlik kilidi | Look DNA .blend'den yeni (mevcut uyarı) |
| Niyet | `yok` | `onaysiz` | `ok` | `bayat` (kart özeti değişti) |
| Storyboard | tahta yok | tahta var, onay yok | storyboard onayı | onay özeti içerik değişince bayatlar |
| Müzik | cue yok | aday var | tema onayı + cue seçili/`MX_tam` | tema onayı özet değişimi |
| Çekim, Dailies | take yok | take var, SECILDI yok | SECILDI | **izlenmiyor** (bugün sinyal yok; bu parçada icat edilmez) |
| Kurgu, Miks | edit/miks yok | edit var | `_miks_kaynak.denetle == tamam` | `bayat` (imza uyuşmaz) |
| 4K Master | yok | n/a | master dosyası | n/a (bilerek atlanmış ayrı gösterilir: "atlandı") |
| Lisans | rapor yok | n/a | rapor kurgudan yeni | rapor kurgudan eski |

## Yeni sayfa (ilk sürüm)
- Adres: mevcut film sayfasının yanında ayrı bir görünüm (`#/film/<slug>/akis2`); üstte "Eski görünüm" bağlantısı, eski sayfada da "Yeni görünüm" bağlantısı.
- Üst şerit: faz başlıklarıyla gruplu, her adımda durum işareti (renk + kısa etiket; renge tek başına güvenilmez); eskimiş adımda sebep ve "neye bağlı" bir tık uzakta.
- Tek tıkla adımın sekmesi: sol "önceki adımdan gelenler" kolonu bu parçada YOK (4. parça).
- Düz köşeli kontroller, kompakt satır yüksekliği, sekmeler.

## Doğrulama
- Birim: her adım için 5 durumun her biri ve eskimişlik, `izlenmiyor` yolu, fail-closed durumlar.
- Uç: salt okunur olduğunu kanıtlayan test (dosya değişmez).
- Arayüz: vitest bileşen testleri; canlı GUI'de `demo-10sn` ile mevcut sayfayla yan yana karşılaştırma.

## Builder'a bırakılanlar
Renk/ikon seçimi (kontrast kurallarına uyarak), şerit grup başlıkları, sayfa içi sekme adları.
