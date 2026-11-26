# Dinamik kurgu: an havuzu, duygu, müzik ve hikâye

Kurgucu sekansı baştan sona kullanmaz. Yönetmenle birlikte her sekansın içinden duyguya hizmet eden anları
seçer, müziğin vuruşuna oturtur ve hikâyenin akışından koparmaz. Bu dosya bunu paketin araçlarıyla anlatır.

## 1. Akış

```bash
S="<skill>/scripts"; F=Filmler/<slug>
python3 $S/sinema.py dinamik hareket $F            # her sekansın hareket eğrisi; neredeyse durgun planları raporlar
python3 $S/sinema.py dinamik anlar $F --her-klip 6 # an havuzu: 05_kurgu/anlar.json + anlar.png paftası
#   -> ajan paftayı Read ile açar, her anı etiketler: "duygu": ["korku"], "yasak": true, "favori": true
#   -> yönetmen paftaya bakıp onaylar / değiştirir
python3 $S/sinema.py vurus analyze $F/06_ses/muzik/MX_tam.wav -o $F/05_kurgu/beats.json --meter 4
python3 $S/sinema.py dinamik fragman $F --muzik 06_ses/muzik/MX_tam.wav --yapi fragman \
        --kartlar "BU KIŞ|HİÇBİR SİNYAL YALNIZ DEĞİL|GECE" --dry-run      # planı oku
python3 $S/sinema.py dinamik fragman $F --muzik 06_ses/muzik/MX_tam.wav --yapi fragman --kartlar "..."
python3 $S/sinema.py kurgu $F --edit 05_kurgu/edit_fragman.json          # aynı kesmelerin FCPXML'i (efektsiz)
```

Hikâye kurgusu (fragman değil): `dinamik ritim $F --muzik ... --kesme 2` sırayı korur, her planı en canlı anından
alır, kesmeleri vuruşa oturtur → `edit_ritim.json`.

## 2. Neden "sabit ve donuk" oluyor, ne yapılır

| Neden | Çözüm |
|---|---|
| Klipler baştan sona, eşit uzunlukta, düz kesmeyle diziliyor | An havuzu + müziğe göre kısalan kesmeler (`dinamik fragman`) |
| Klibin en iyi anı ortada veya sonda, kurgu baştan alıyor | Hareket eğrisinden en canlı pencere seçilir |
| AI video modelleri yavaş kamera ve az hareket üretir | Dijital kamera: itme (punch-in), sarsıntı, hız değişimi; flaş ve glitch geçiş |
| Ses ve müzik vurgusu yok | Karartmalarda alçak darbe ("boom"), kart girişleri, müzik kesimi vuruşta |
| Her plan aynı enerjide | Bölümler enerji hedefiyle dolar: kurulum sakin, montaj yoğun, düğme şok |

Üretim tarafında hareketi artırmak için (yeniden çekerken):
- Promptta kamera hareketini ve özne fiilini açık yaz: "handheld camera rushes forward", "fast whip pan to the left",
  "she turns sharply toward the noise". "Slow push-in" her plana yazılırsa her plan donuk olur.
- Kısa ve tek eylemli planlar üret (2-3 sn, tek fiil); uzun planda hareket dağılır.
- Korku/bilimkurgu için ışıkla hareket: titreyen floresan, geçen far, ekran parlaması. Kare farkı ölçümü bunu da yakalar.
- Hızlı uzuv hareketi deformasyon riskini artırır: aksiyonu nesneye, ışığa ve kameraya taşı (kapı çarpar, ışık söner,
  kamera sarsılır); insan yüzünü tepki planında, yavaş tut.

## 3. Fragman yapıları (`--yapi`) ve kurgucu stilleri (`--stil`)

Stiller kesme uzunluğunu, efekt havuzunu, duygu ve hikâye ağırlığını değiştirir: `kurgucu-stilleri.md`.


| Yapı | Bölümler (süre oranı) | Kesme uzunluğu |
|---|---|---|
| `fragman` | kurulum 26% · gerilim 26% · karartma · montaj 32% · sessizlik · düğme | 4 vuruş → 2 → 1 → ½ vuruş |
| `teaser` | kurulum 45% · karartma · montaj 35% · sessizlik · düğme | 4 → 2 → 1 vuruş |
| `aksiyon` | kurulum 15% · montaj 65% · karartma · düğme | 2 → 1 → ½ vuruş |

Bölümlerin istediği duygular: kurulum = sakinlik, merak, tekinsizlik · gerilim = gerilim, tekinsizlik, merak ·
montaj = korku, şok, aksiyon, gerilim · düğme = şok, korku. Etiketli an varsa önce o seçilir (+0,6 puan);
`--yalniz-etiketli` yalnız etiketlileri kullanır. Etiket yoksa seçim yalnız enerjiyle yapılır.

## 4. Hikâyeden kopmamak

- Varsayılan **hikâye bağı**: her bölüm, hikâyedeki konumuna yakın sahnelerden seçer (kurulum baştaki sahnelerden,
  gerilim ortadan, montaj ikinci yarıdan ağırlıklı); bölüm içindeki anlar hikâye sırasına dizilir. Kesme uzunlukları
  vuruş katı olduğundan sıralama değişse de kesmeler müzikte kalır.
- Kartlar (`--kartlar`) hikâyenin cümlesidir: 3 kart = dünya, tehdit, başlık. Kısa, büyük harf, bir fikir.
- `--serbest`: hikâye sırasını bırakır (saf his montajı). `--sirali`: edit.json sırasını birebir izler.
- Bir anın hikâye açısından yanlış olduğunu görürsen (spoiler, mantık hatası) `anlar.json`'da `yasak` yap.

## 5. Kontrol

- Fragmanı izle; aynı anın iki kez göründüğünü fark edersen havuz küçüktür: `--her-klip` artır veya daha çok sekans çek.
- `--seed` değiştirerek efekt dağılımını ve eşit puanlı seçimleri değiştir; beğenilen planı `fragman_plan.json` olarak sakla.
- İnce ayar Resolve'da: `edit_fragman.json` ile aynı kesmeler FCPXML olarak gelir; efektleri orada yeniden kur veya
  kaba fragmanı referans olarak üst şeride koy.
