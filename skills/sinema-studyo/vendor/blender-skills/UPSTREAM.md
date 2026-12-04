# Vendor: EL4CTEO/blender-skills (seçili betikler)

- Kaynak: https://github.com/EL4CTEO/blender-skills
- Commit: `71f20f214239fa50b39b5a5fce7bc374899c9848` (2026-12-03, paket sürümü 1.4.1)
- Alınma tarihi: 2026-12-03
- Lisans: MIT (`LICENSE`, upstream metni birebir; telif: EL4CTEO)
- Hedef Blender: 5.2 LTS ve üstü (upstream 5.3'te doğruladı). `sinema.py blender durum` `surum_uygun` alanını verir.
- Yerel yama: yok. Dosyalar byte byte upstream ile aynıdır; sha256 aşağıda, `tests/test_blender_paket_vendor.py` denetler.

## Kullanım sözleşmesi

Betikler upstream CLI'ı (`-- --arg`, `--save`) ile **çağrılmaz**. Tek giriş `scripts/_blender_paket_ic.py` dağıtıcısıdır:
job.json okur, bu klasörü `sys.path`'e ekler, izin listesindeki betiğin `run(**kw)` fonksiyonunu yalnız izinli anahtarlarla
çağırır, her adımdan sonra LOOK=0 denetimi yapar ve sonucu yalnız yeni bir `.blend` yoluna kaydeder (kaynak ezilmez).
İzin listesi: `scripts/_blender_paket_kurallar.py` (`IZINLI`, `KILITLI_KW`).

## Dosyalar

| dosya | upstream yolu | sha256 |
|---|---|---|
| `_bpyx.py` | `shared/_bpyx.py` | `90f44d70198b199cd922e4e57f7e55c56a3041d3a498ef7d444b019f9795d2ff` |
| `qa_check.py` | `skills/blender-asset-qa/scripts/qa_check.py` | `25622654b48111a350a5b5461c064a7437175e1bde9d2b3c56dcbac8bfcfe1d3` |
| `review_shots.py` | `skills/blender-asset-qa/scripts/review_shots.py` | `3eccdd90612d776eb1e6656f7eba9d9536f9b2644012e7d20f3e260d1f2e553b` |
| `scene_audit.py` | `skills/blender-scene-setup/scripts/scene_audit.py` | `a7baf10fb5a25acaf87d1024e5ec5fb89aee43b7ebff0f8598c4667cef64ae5b` |
| `scene_mood.py` | `skills/blender-time-of-day/scripts/scene_mood.py` | `c82cd0a010ac657df727301a89403cc9f5c599bda84349e2e80ed3c2f6d0b134` |
| `precipitation.py` | `skills/blender-weather-fx/scripts/precipitation.py` | `063fde91806f683b01172a1478c946a6bf8fd7b7f451f76111017766873f047b` |
| `surface_weather.py` | `skills/blender-weather-fx/scripts/surface_weather.py` | `9ab45b1e6b668d25956296595e4d617dbf553af2af1bd0523bf0cccb40baea77` |
| `lightning.py` | `skills/blender-weather-fx/scripts/lightning.py` | `68177d83b754e8140ea8807962c8d3c984667c32332ed6a258c15d271750854e` |
| `turntable.py` | `skills/blender-lighting-lookdev/scripts/turntable.py` | `a12ee7be3fcf8bd9653f285932286dfe71f6534668d9cf3a52e63234ee972483` |
| `LICENSE` | `LICENSE` | `d81d0037e3a29a01ccfefaae420d5ba73e905cabf3995700e9075c7205c06cc5` |

`_bpyx.py`: upstream'deki tüm `skills/*/scripts/_bpyx.py` kopyaları `shared/_bpyx.py` ile aynıdır (cmp ile doğrulandı);
tek kopya yeter, betikler `sys.path.insert(0, dirname(__file__)); import _bpyx` yapar.

## Bilinen davranışlar (dağıtıcıda karşılanır)

- `scene_mood.py` `keep_view` verilmezse `view_transform="AgX"` ve mood'a göre `look` yazar; `use_exposure` ile
  `view_settings.exposure` yazar; `grade` açıkken `ENV_Grade` kompozitör ağacı kurar. Dağıtıcı her zaman
  `keep_view=True, grade=False, use_exposure=False, mood="none"` geçer ve her adımdan sonra LOOK=0 denetler.
- `scene_audit.py` `fix` ile sahneyi değiştirir: izin listesinde `fix` yoktur (salt okuma).
- `turntable.py` `hdri` ile dosya yükler: izin listesinde `hdri` yoktur (yalnız `rig=studio`).

## Kapsam dışı (alınmadı)

terrain, scatter, kit_check, sim_setup; garment, groom, shapekeys, rigify_build, bind_mesh, rig_check, stress_poses;
render_batch, bake_maps, export_asset, batch_process (keyfi modül yükler), run_in_blender (subprocess; kendi
bulucumuz var); `bin/`, `install/`, `tests/`, addon, NPR, oyun ve export betikleri.
