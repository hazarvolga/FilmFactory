# Yerel çekim: MiniMax H3 (VideoTurko, stable-diffusion.cpp Metal)

VideoTurko kurulumu (~30 GiB) şu sırayla aranır: `$VT_ROOT` > `config.json → videoturko` >
`$FILMFACTORY_ROOT/vendor/videoturko` > `~/videoturko`. Kontrol: `sinema.py doctor`.
Model ve çıktılar bölge kısıtlıdır (SKILL.md, bölge kapısı; `references/lisans.md`).

## 1. Motorun gerçek sınırları

| Konu | Değer |
|---|---|
| Kare ızgarası | `17k+5`: 5, 22, 39, 56, 73, 90, 107, 124, 141, 158, 175, 192, 209 |
| Metinden video tavanı | 209 kare = 8,71 sn (24 fps) |
| Görselden video (keyframe, zincir) tavanı | 192 kare = 8,0 sn |
| Ses | Gömülü ortam sesi üretir; konuşma istemiyorsan her prompt'ta söyle |
| Adım / cfg | 6 adım, cfg 1.0 (damıtılmış model; negatif prompt etkisizdir) |
| Boyut kuralı | Genişlik ve yükseklik 32'nin katı, alan en az 640×384 |

## 2. Katmanlar (kuyruktaki `--katman`)

| Katman | Boyut | `chunk_budget` | Kare tavanı | Kanıt | Kullanım |
|---|---|---:|---:|---|---|
| `taslak` | 640×384 (5:3) | 0 | 209 / 192 (i2v) | [ölçüldü] 56 kare 69 sn, 209 kare 429 sn; i2v 56 kare 100 sn | Karar, kurgu, animatic |
| `orta` | 960×544 (≈16:9) | 0.5 | 56 | [denenmedi bu Mac'te]; M5 Pro'da 56 kare 274 sn [kullanıcı bildirdi] | Kilit için hızlı alternatif |
| `kilit` | 1344×768 (7:4) | 0.5 | 56 | [ölçüldü] 56 kare 560 sn, kapı geçti | Final kompozisyon, 4K kaynağı |

`orta` ve `kilit`te 56 karenin üstü ölçülmedi. Kuyruk bunu reddeder; `--zorla` ile denenebilir
ama 1344×768×209 bu bellekte sığmaz (VideoTurko raporu: blok 0'da 18,8 GB tampon ister).

Final 16:9'a (3840×2160) yükseltirken görüntü **ortadan kırpılır**: taslakta kenarlardan ~%6,
kilitte ~%1,5 gider. Önemli aksiyonu ve yüzleri merkezde tut.

## 3. H3 için prompt yazımı

CAPP prompt mimarisi (`capp/ai-video-prompting.md`) geçerlidir. Kuyruk prompt'u şu sırayla kurar:

```
<shot call: size + angle + camera move>. <karakter kilitleri, aynen>. <tek aksiyon, başlangıç ve bitiş>.
<mekân kilidi, aynen>, <saat kilidi>. <ışık>. <capture_lock>. <grade_lock>. <mood 2-3 kelime>.
Audio: <ses cümlesi>
```

Kurallar:
- **Tek baskın aksiyon.** "Yürür, kapıyı açar, ağlar" = üç çekim.
- Hareketi açıkça yaz: özne hareketi + kamera hareketi + hız kelimesi (slow, steady, sudden).
- Bitiş durumunu yaz: kurguda kesme noktası olur.
- H3'ün güçlü olduğu: yavaş kamera (dolly, orbit, crane), atmosfer, su, rüzgâr, ışık, mimari, doğa,
  araç, tek kişinin sade hareketi.
- Zayıf olduğu: ekran yazısı, logo, dudak senkronlu diyalog, el-nesne detayı, kalabalıkta bireysel
  davranış, hızlı dövüş. Bunlar `kod`, `still` veya `bulut` motoruna gider.
- Ses: varsayılan `continuity.json → audio_default`. Müzik ve diyalog sonradan eklenecekse
  `no dialogue, no speech, no voices, no music` mutlaka kalsın.
- Keyframe (i2v) varsa prompt kimliği tekrar etse de hareket ve kamera ön planda olmalı.
- **Zaman dilimli sürekli çekim (`timed_slices`):** 6-8,7 sn'lik uzun kliplerde `shotlist.json` içine
  `"action"` yerine `"slices": ["0-3s ...", "3-6s ...", "6-8.7s ..."]` yazılabilir; kuyruk bunu
  VideoTurko `ISTEM_YAZIMI.md` standardındaki `"One continuous shot with no cuts, no edits and no transitions, ..."`
  biçimiyle kurar.
- **Motor değiştirme:** Farklı bir motora geçilecekse `engines/*.json` profillerine (`ltx-mlx.json`,
  `comfyui.json`, `custom-cli.json`) bak.

## 4. Çekim kuyruğu

```bash
S="${SKILL_DIR:-$HOME/.agents/skills/sinema-studyo}/scripts"
python3 $S/cekim_kuyrugu.py Filmler/<slug> --dry-run                 # prompt'lar, süre tahmini, kontroller
python3 $S/cekim_kuyrugu.py Filmler/<slug> --katman taslak           # tüm h3 çekimleri, taslak
python3 $S/cekim_kuyrugu.py Filmler/<slug> --sadece sc01_sh02 --seed 42,7,1234
python3 $S/cekim_kuyrugu.py Filmler/<slug> --katman kilit --secilenler   # yalnız SECILDI take'li çekimler
python3 $S/cekim_kuyrugu.py Filmler/<slug> --katman taslak --bellek-devri # MLX modelleri boşalt, bitince geri yükle
```

`--bellek-devri`: çekimden hemen önce yüklü MLX-Serve modelleri boşaltılır, bellek eşiğin altına inene
kadar beklenir (inmezse çıkış 3, çekim başlamaz), çekim biter ya da hata verirse aynı modeller geri getirilir.
MLX-Serve'de yükleme ucu yok: sohbet modelleri 1 token'lık ısındırma isteğiyle yüklenir, görsel ve ses modelleri
ilk kullanımda yüklenir. Kayıt: `00_proje/bellek_devri.json`. Gece kuyruğu: `kuyruk.py ekle --bellek-devri -- cekim ...`.

Her take için yazar:
- `04_cekim/prompts/<shot>__p<hash>.txt` (kullanılan tam prompt)
- `04_cekim/raw/<take>.avi` (motor çıktısı, 4K'nın kaynağı) ve `takes/<take>.mp4` (kurgu için)
- `04_cekim/sheets/<take>.jpg` (8 karelik pafta), `take-log.csv` satırı

Take adı: `<shot>__<katman>__s<seed>__p<prompt hash>`. Aynı ad varsa çekim atlanır (kaldığı yerden
devam). Prompt veya seed değişince yeni take olur; eski take'ler silinmez.

Durdurma: kuyruk her çekimden önce `04_cekim/DUR` dosyasına bakar; dosya varsa temiz durur.

Seed: VideoTurko'nun `mac_uret.sh` betiği seed'i 42'ye sabitler. Kuyruk `sd-cli`'yi aynı kalite
ayarlarıyla (6 adım, euler, `hyperflow-h3-flash-6`, cfg 1.0, `--rng cpu`, tam Metal) doğrudan
çağırır, yalnız seed serbesttir. Seed kaliteyi değil, varyasyonu değiştirir.

## 5. Dailies: kalite kapısı ve gözle kontrol

Kuyruk her take'i `<VT_ROOT>/scripts/dikis_denetim.py` ile ölçer:
`GECTI` = kare sayısı doğru, gürültü ≤ 1.5, orta akış > 0.05.

Bilinen yanlış alarm: iskele, cephe ızgarası, vinç kafesi, yaprak, kuşbakışı şehir dokusu gibi
**yoğun ince detaylı** sahnelerde gürültü ölçüsü yükselir (temiz şantiye çekimlerinde 3.22 ve 2.55
ölçüldü, paftada bozulma yoktu). Kapı eşikleri
640×384 için kalibredir; başka boyutta değerler kıyaslanamaz. Bu yüzden:
- `RED` gelen take'in paftasını kullanıcıya göster, kararı o versin.
- `gurultu=0` ve `orta_akis=0` siyah videodur: kesin red.

Gözle kontrol listesi: yüz ve el bozulması, nesne erimesi (morphing), ani zaman sıçraması, ışık
yönünün değişmesi, ilk ve son yarım saniyede donma (kurgu payı için iyi), istenmeyen konuşma sesi.

## 6. Süre bütçesi örneği

12 çekimlik 60 sn'lik bir film: taslak 12 × ~5 sn ortalama → 12 × (90-141 kare) ≈ 12 × 3-5 dk ≈
40-60 dk [tahmin]. 6 HERO çekimin kilidi 6 × 9,5 dk ≈ 57 dk. 4K master (60 sn ≈ 1440 kare) ×
3,9 sn ≈ 94 dk. Toplam ≈ 3,5 saat GPU [tahmin]. Gece kuyruğu için uygundur.
