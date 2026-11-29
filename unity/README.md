# FilmFactory — Unity 3B Sahne & GLB Köprüsü Kurulumu

Bu köprü, Unity Editor içindeki 3B sahneleri doğrudan `sinema.py unity` üzerinden FilmFactory çekim hattına (`04_cekim/takes/` + `take-log.csv`) bağlar ve Unity'den dışa aktarılan `.glb` varlıklarını `continuity.json` kilitlerine ekler.

## 5 Adımda Kurulum

1. **Köprü Betiğini Unity Projenize Kopyalayın:**
   `unity/FilmFactoryBridge.cs` dosyasını Unity projenizin `Assets/Editor/FilmFactoryBridge.cs` klasörüne kopyalayın.
2. **Önerilen Unity Paketlerini Kurun (`Window → Package Manager`):**
   - **`com.unity.cloud.gltfast` (glTFast):** Unity sahnesindeki karakter, mekân ve nesneleri tek tıkla `.glb` dışa aktarmak için (`FilmFactory → Export Selected as GLB`).
   - **`com.unity.recorder` (Unity Recorder — opsiyonel):** Yüksek kaliteli video kaydı için; kurulu olmasa da `FilmFactoryBridge.RenderShot` PNG kare dizisi üretir ve `unity_kopru.py` FFmpeg ile Rec.709 `.mp4` olarak paketler.
3. **Unity Kurulumunu Doğrulayın:**
   ```bash
   vendor/videoturko/.venv/bin/python skills/sinema-studyo/scripts/sinema.py unity durum
   ```
   macOS'ta `/Applications/Unity/Hub/Editor/*/Unity.app/Contents/MacOS/Unity` otomatik algılanır (farklı bir yol için `UNITY_EDITOR_PATH` ortam değişkeni ayarlanabilir).
4. **Planı Unity'den Çekin:**
   ```bash
   vendor/videoturko/.venv/bin/python skills/sinema-studyo/scripts/sinema.py unity cekim Filmler/<slug> \
     --proje /yol/UnityProjem --shot sc01_sh01 --sahne Assets/Scenes/Main.unity
   ```
   Çıktı otomatik olarak `Filmler/<slug>/04_cekim/takes/<shot>__unity__<zaman>.mp4` ve `take-log.csv` (`katman=unity`, `karar=SECILDI`) içine kaydedilir.
5. **Unity'den GLB Varlığı Alın:**
   ```bash
   vendor/videoturko/.venv/bin/python skills/sinema-studyo/scripts/sinema.py unity glb-al Filmler/<slug> \
     --dosya /yol/fener.glb --grup nesne --ad fener
   ```
   GLB dosyası `01_bible/referans/nesne/fener.glb` olarak kopyalanır ve `continuity.json` içine bağlanır.
