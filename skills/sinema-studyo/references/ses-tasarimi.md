# Film sesi: spotting, seslendirme, efekt, miks

Ses görüntünün yarısıdır ve kurgudaki görsel kopuklukları örter. CAPP `capp/sound-music.md` felsefeyi
verir; bu dosya paketin kendi araçlarıyla uygulamayı anlatır. Müzik ayrı departmandır: `film-muzigi.md`.

## 1. Spotting (kurgu kilitlendikten sonra)

Sahne sahne: nerede sessizlik, nerede ortam, hangi efekt hangi karede, anlatım satırları nerede.
Liste iki dosyaya dönüşür: üretim için `06_ses/sound.json`, yerleşim için `06_ses/mix/mix.json`.

## 2. Katmanlar ve kaynaklar (varsayılan: yerel ve ücretsiz)

| Katman (bus) | Kaynak | Not |
|---|---|---|
| Diyalog / anlatım | `ses tts`: **Chatterbox Multilingual** (yerel, MIT, Türkçe dahil 23 dil, `--ref` ile ses klonlama). İngilizce için Kokoro (MLX-Serve). Yedek: Google Cloud TTS (Chirp 3 HD, aylık ücretsiz kota) | Ham TTS miksa girmez: önce `ses tedavi` |
| Ortam (ambience) | H3'ün kendi sesi veya Stable Audio (`medya efekt`, 10+ sn) | Sahneler arası farkı ortam yatağıyla ört |
| Efekt (SFX) / foley | Stable Audio (`medya efekt`, gerçek uzunlukta) | Prompt: kaynak + eylem + mekân + `TrackType: SFX`. Ayak, kumaş, nesne: AI klipler foley olmadan ölü duyulur |
| Müzik | `besteci` (ACE-Step) | `film-muzigi.md` |

Konuşan yüz stratejisi (ücretsiz öncelikli): diyaloğu VO, arkadan/omuz üstü, siluet, telefon ve tepki
planlarıyla kur. Dudak senkronu şartsa: H3 planını çek, VO'yu üret, `ses dudak` (MuseTalk 1.5, yerel, MIT)
ile ağız bölgesini yeniden çiz. En iyi sonuç: yüz net, kameraya dönük, plan 3/4'ten geniş değil [denenmedi].

## 3. Üretim

`sound.json` tek plan dosyasıdır; `medya toplu` müzik/efekt/İngilizce Kokoro öğelerini, `ses toplu` VO öğelerini üretir:

```json
{
  "items": [
    {"id": "amb_sokak", "tur": "efekt", "prompt": "narrow Istanbul street ambience at night, distant traffic, light wind", "sure": 30, "seed": 1, "out": "06_ses/sfx/amb_sokak.wav"},
    {"id": "sfx_kapi", "tur": "efekt", "prompt": "heavy wooden door slam in a stone stairwell, single hit, short decay. TrackType: SFX", "sure": 2, "seed": 3, "out": "06_ses/sfx/kapi.wav"},
    {"id": "VO1", "tur": "vo", "metin": "Her kule tek bir kararla başlar.", "dil": "tr", "saglayici": "chatterbox", "ref": "06_ses/ref/anlatici.wav", "izin": "yazili-2026-11-20", "out": "06_ses/vo/VO1.wav"},
    {"id": "VO2", "tur": "vo", "metin": "Every tower starts with a single decision.", "dil": "en", "saglayici": "kokoro", "ses": "am_michael", "out": "06_ses/vo/VO2.wav"}
  ]
}
```

```bash
S="<skill>/scripts"; F=Filmler/<slug>
python3 $S/sinema.py medya toplu $F/06_ses/sound.json --dry-run     # efekt + müzik (+ "tur": "ses" Kokoro)
python3 $S/sinema.py ses toplu $F --dry-run                          # "tur": "vo" öğeleri
python3 $S/sinema.py ses tedavi $F/06_ses/vo/*.wav --ortam oda --out-dir $F/06_ses/vo-t   # -20 LUFS, mekâna uygun
```

`ses tedavi` ortamları: `kuru`, `oda`, `salon`, `sokak`, `telefon`, `radyo`. Reverb'i planın mekânına eşle:
uyumsuz reverb, AI/VO işlerinde amatörlüğün bir numaralı işaretidir. Var olan dosyalar atlanır (`--yeniden`).

### Diyalog kilidi ve zamanlama

VO öğesine `"plan": "sc01_sh02"` ve `"konusan": "<karakter kimliği>"` yazılırsa ses plana bağlanır.

```bash
python3 $S/sinema.py ses zamanlama $F            # sigar | sikisik (atempo) | sigmaz | h3_tavani (>10 sn)
python3 $S/sinema.py ses kilitle $F --kaynak yonetmen [--vo VO1]   # 06_ses/diyalog_kilidi.json
python3 $S/sinema.py ses kilit-durum $F          # kilitli | degisti | kilitsiz | dosya_yok
```

- Kilidi yalnız yönetmen yazar (Studio Ses ekranındaki düğme ya da `--kaynak` ile CLI); ajan kilitlemez.
- Kilitli ses sonradan değişirse `ses dudak` ve `dublaj dudak` çıkış 3 ile durur: senkron eski sese göre çizilirdi.
- Çekim kuyruğu, VO'su plana sığmayan (`sigmaz`, `h3_tavani`) planı çekmez (çıkış 3); yönetmen
  `--diyalog-atla GEREKCE` ile geçer, gerekçe kilit dosyasına yazılır.
- Üretim kapısında "Diyalog ses kilidi" maddesi uyarıdır, sert kapı değildir.
- Konuşan planın karakterlerinde yoksa ya da karakter arkadan görünüyorsa (`seen from behind`) zamanlama uyarır.

Kurulum: `pip install mlx-audio` (Chatterbox). Google için `GOOGLE_TTS_API_KEY` veya `gcloud auth login`.
CLI bayrakları sürüme göre değişirse `~/.config/sinema-studyo/config.json → tts.chatterbox_argv` ile düzelt.

## 4. Miks ve master

1. `06_ses/mix/mix.json` (yerleşim planı; saniye ve dB):
   ```json
   {"katmanlar": [
     {"file": "06_ses/vo-t/VO1.wav", "at": 3.2, "bus": "dialogue"},
     {"file": "06_ses/muzik/MX_tam.wav", "at": 0, "bus": "music", "fade_out": 2},
     {"file": "06_ses/sfx/amb_sokak.wav", "at": 0, "bus": "ambience", "fade_in": 1, "gain_db": -2},
     {"file": "06_ses/sfx/kapi.wav", "at": 12.04, "bus": "effects", "pan": -0.3}
   ]}
   ```
   Bus kazançları otomatik eklenir: diyalog 0, foley -1, efekt -2, ortam -3, müzik -4 dB.
2. `miks plan <film>`: `06_ses/mix/mix-vN.wav` + gerçek stem'ler `06_ses/stems/DX.wav`, `MX.wav`, `FX.wav`, `AMB.wav`
   (48 kHz 24-bit, aynı başlangıç noktası; Resolve Fairlight'a doğrudan).
3. Müzik altında diyalog varsa otomatik ducking: `miks duck <video> --music MX_tam.wav -o out.mp4 --duck-db 10`.
4. Master (iki geçişli doğrusal loudness): `miks master <video> -o <master.mp4> --target youtube|netflix|ebu_r128|cinema_ref|...`

## 5. Kontroller

- `miks measure <dosya>`: entegre loudness, LRA, true peak ve hangi platform hedeflerini karşıladığı.
- `miks sahne <dosya> --kesmeler 4.2,9.8,15`: sahneler arası 3 LU'dan büyük sıçramayı işaretler.
- İstenmeyen konuşma: H3 bazen mırıltı üretir; şüpheli klipte sesi ortam yatağıyla değiştir.
- Son dinleme: kulaklık + hoparlör + telefon; müzik diyaloğu örtmüyor, efektler görüntüyle senkron.
