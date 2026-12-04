# Zengin H3 Promptu (`sinema.py prompt`)

Yerel dil modeli (MLX-Serve, `prompt` rolü; boşsa `kod_modeli`, o da yoksa sunucudaki ilk hazır sohbet modeli) planın Türkçe alanlarından bölümlü İngilizce bir H3 promptu yazar. Bulut kodu yoktur.

## Komutlar

```
sinema.py prompt zenginlestir <film> --plan sc01_sh01            # kuru çalışma: yazar, gösterir, kaydetmez
sinema.py prompt zenginlestir <film> --plan sc01_sh01 --yaz      # plana kaydeder (kayıt varsa 409)
sinema.py prompt zenginlestir <film> --hepsi --bayat --yaz --yeniden   # pilotun çağrısı
sinema.py prompt zenginlestir <film> --hepsi --on-kontrol --json # modelsiz ön kontrol (GUI belirteci)
sinema.py prompt durum <film> [--plan ID] [--json]
sinema.py prompt kaydet <film> --plan ID --metin "..."           # elle düzenleme, kaynak: elle
```

## Girdi

- Plan: `action`, `start_state`, `end_prompt`, `size`, `angle`, `move`, `slices`, `audio`, `lighting`, `mood`, süre, en-boy.
- Sahne metni (senaryo başlığı, slugline, olay), Look DNA, dönem, `gorsel_kurallar`, `capture_lock`, film kaçınılacakları.
- Süreklilik kimlikleri: karakter, mekân, saat, nesne, varlık durumları. Kayıtsız kimlik girdi hatasıdır (kod 2).

## Bölümler ve sıra

Kural metni CAPP referanslarından çalışma anında okunur (`capp-ai-production.md` §2, §3, §4, §7, §8; `capp-templates.md` §10). Çıktı sırası:

1. `Continuity lock:` (kod yazar, model değil)
2. Kadraj paragrafı (başlıksız)
3. `Subject & Action (<etiket>):` tek baskın eylem
4. `Environment (<etiket>):`
5. `Camera Motion & Dynamics:` kamera + `End state: ...` + `Duration: N seconds. Aspect ratio X, one continuous take.`
6. `Lighting & Atmosphere:`
7. `Image Quality:` her zaman temiz kaynak cümlesiyle biter (LOOK=0)
8. `Avoid / Negative constraints:` film kaçınılacakları + varsayılanlar

Keyframe istemi (`mlx_medya.still_prompt`) yalnız durağan bölümleri kullanır: kilit, kadraj, özne, ortam, ışık, kalite.

## Öz-denetim (`_prompt_denetim.oz_denetim`)

| Kural | Düşme koşulu |
|---|---|
| `bos_bolum` | herhangi bir bölüm boş |
| `tek_eylem` | eylemde then / after that / finally zinciri |
| `kamera_celiski` | static ile hareket birlikte ya da 3+ hareket ailesi (olumsuz cümlecikler sayılmaz) |
| `bitis_durumu` | bitiş durumu 4 kelimeden kısa |
| `kelime_corbasi` | 6+ virgüllü parçanın yarısından fazlası 3 kelime ya da daha kısa |

Düşerse hatalar ve ilgili §7 düzeltme satırı modele bir kez geri verilir. İkinci turda da düşerse kayıt yazılmaz (kod 422), çekime eski kurucu gider. Şema hatası da bir kez yeniden denenir (ikincisinde 502).

## Kayıt ve öncelik

- Plan alanı `prompt_zengin`: `metin`, `bolumler`, `girdi_imzasi` (sha256), `model`, `tarih`, `uyarilar`, `kaynak` (`model` | `elle`), `oz_denetim`.
- `prompt_override`'a hiç yazılmaz. Var olan kayıt yalnız `--yeniden` ile ezilir; yazmadan önce `shotlist.json` v1 yedeği alınır.
- `prompt_kur` önceliği: `prompt_override` > taze `prompt_zengin` > eski kurucu. Bayat kayıt kullanılmaz; `durum` ve `doctor --film` uyarır (engellemez).
- Pilot keyframe ve H3 adımından önce yalnız eksik/bayat planları tazeler; elle kayıtlar ezilmez. Bu bir onay değildir; hata pilotu durdurmaz, `[prompt]` uyarısı yazar.

## Sınırlar

7000 karakter (bölümler oranlı kısaltılır, uyarı), uzun tire yok, Avoid dışında grain/LUT/renk tonu cümleciği silinir (Kelvin serbest), Türkçe harf kalırsa uyarı.
