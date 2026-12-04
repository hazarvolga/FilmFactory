"""Blender koprusu (blender_kopru.py, faz 1: durum + cekim). Blender gerektirmeyen birim testler ve (Blender kuruluysa) gercek bir
2 karelik headless duman testi. Renk: Standard gorunum, look yok (LOOK=0 temiz master kurali)."""
import csv
import json
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_kamera as bk  # noqa: E402
import blender_kopru as bko  # noqa: E402
import sinema  # noqa: E402


import _glb_kamera  # noqa: E402


@pytest.fixture(autouse=True)
def _onizleme_kaydedici(monkeypatch):
    """glb_al onizleme render'ini (Headless Chrome) cagirir: testlerde gercek render yerine cagrilari kaydeder."""
    cagrilar = []

    def sahte(glb, kameralar, cikti, width=1664, height=928):
        cagrilar.append({"glb": Path(glb), "kameralar": list(kameralar), "cikti": Path(cikti)})
        return {i: Path(cikti) / "kareler" / f"{i:06d}.png" for i in range(len(kameralar))}

    monkeypatch.setattr(_glb_kamera, "glb_acilar_render", sahte)
    return cagrilar


def _film(tmp_path, duration=2.0, glb=True):
    film = tmp_path / "blender-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    if glb:
        (film / "01_bible" / "referans" / "nesne" / "gemi.glb").write_bytes(b"glTF")
    (film / "continuity.json").write_text(json.dumps({
        "objects": {"gemi": {"description": "galleon", "glb": "01_bible/referans/nesne/gemi.glb"},
                    "harita": {"description": "map"}},
        "characters": {}, "locations": {}}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "fps": 24,
        "shots": [{"id": "sc01_sh01", "size": "Wide shot", "angle": "low angle", "move": "slow push-in",
                   "duration_s": duration, "props": ["gemi", "harita"], "action": "the galleon in the fog"}]}), encoding="utf-8")
    return film


def test_sinema_blender_komutu_ve_dosyalar_mevcut():
    assert sinema.KOMUT["blender"] == "blender_kopru.py"
    assert (Path(bko.__file__).parent / "_blender_render.py").is_file()


def test_durum_env_yolu_ile_blender_bulur(tmp_path, monkeypatch):
    sahte = tmp_path / "Blender"
    sahte.write_text("#!/bin/sh\necho Blender 9.9.9\n", encoding="utf-8")
    sahte.chmod(0o755)
    monkeypatch.setenv("BLENDER_PATH", str(sahte))
    d = bko.durum(app_glob=str(tmp_path / "yok/*"))
    assert d["ok"] is True and d["blender_path"] == str(sahte)
    assert d["render_script_mevcut"] is True


def test_durum_blender_yoksa_ok_false(tmp_path, monkeypatch):
    monkeypatch.delenv("BLENDER_PATH", raising=False)
    monkeypatch.setattr(shutil, "which", lambda *_: None)
    d = bko.durum(app_glob=str(tmp_path / "yok/*"))
    assert d["ok"] is False and d["blender_path"] is None


def test_kamera_plani_plan_alanlarindan_kurulur():
    p = bk.kamera_plani("Wide shot", "low angle", "slow push-in", 48)
    assert p["bitis_mesafe"] < p["baslangic_mesafe"]          # push-in yaklasir
    assert p["yukselme_derece"] < 0                           # alcak aci kamerayi nesnenin altina koyar
    assert p["yorunge_derece"] == 0
    assert bk.kamera_plani("Close-up", "eye level", "static", 24)["baslangic_mesafe"] < p["baslangic_mesafe"]
    d = bk.kamera_plani("Medium shot", "high angle", "slow orbit around the subject", 48)
    assert d["yorunge_derece"] != 0 and d["yukselme_derece"] > 0
    s = bk.kamera_plani("Wide shot", "eye level", "pull out", 24)
    assert s["bitis_mesafe"] > s["baslangic_mesafe"]


def test_shot_job_plan_ve_continuity_glb_leri_ile_kurulur(tmp_path):
    film = _film(tmp_path)
    yol, job = bko.shot_job_hazirla(film, "sc01_sh01", motor="eevee", genislik=640, yukseklik=360)
    assert yol.is_file() and json.loads(yol.read_text(encoding="utf-8")) == job
    assert job["frame_count"] == 48 and job["fps"] == 24
    assert job["engine"] == "BLENDER_EEVEE" and job["view_transform"] == "Standard" and job["look"] == "None"
    assert [Path(g).name for g in job["glbs"]] == ["gemi.glb"]          # glb'si olmayan nesne atlanir
    assert job["kamera"]["bitis_mesafe"] < job["kamera"]["baslangic_mesafe"]
    assert bko.shot_job_hazirla(film, "sc01_sh01", motor="cycles")[1]["engine"] == "CYCLES"


def test_shot_job_bilinmeyen_plan_ve_motor_hata_verir(tmp_path):
    film = _film(tmp_path)
    with pytest.raises(ValueError):
        bko.shot_job_hazirla(film, "yok_plan")
    with pytest.raises(ValueError):
        bko.shot_job_hazirla(film, "sc01_sh01", motor="octane")


def test_cekim_onaysiz_calismaz_ve_sure_tahmini_soyler(tmp_path):
    film = _film(tmp_path)
    cagrilar = []
    with pytest.raises(ValueError) as exc:
        bko.cekim(film, "sc01_sh01", calistir=lambda *a: cagrilar.append(a), blender="/x/Blender")
    assert "onay" in str(exc.value).lower() and "dk" in str(exc.value)
    assert cagrilar == []


def test_cekim_kareleri_mp4e_cevirir_ve_take_loga_blender_yazar(tmp_path, monkeypatch):
    film = _film(tmp_path)

    def sahte(cmd, job):
        kare_dizin = Path(job["frames_dir"])
        kare_dizin.mkdir(parents=True, exist_ok=True)
        for i in range(1, job["frame_count"] + 1):
            (kare_dizin / f"frame_{i:05d}.png").write_bytes(b"\x89PNG")
        assert "--background" in cmd or "-b" in cmd
        return 0, "", ""

    paketlenen = []
    monkeypatch.setattr(bko, "_kareleri_paketle", lambda d, h, fps: (Path(h).write_bytes(b"mp4"), paketlenen.append(fps)))
    sonuc = bko.cekim(film, "sc01_sh01", onay=True, calistir=sahte, blender="/x/Blender", genislik=320, yukseklik=180)
    assert sonuc["ok"] and sonuc["rel_path"].startswith("04_cekim/takes/sc01_sh01__blender__") and paketlenen == [24]
    satirlar = list(csv.DictReader((film / "04_cekim" / "take-log.csv").open(encoding="utf-8")))
    assert satirlar[-1]["katman"] == "blender" and satirlar[-1]["shot"] == "sc01_sh01"


def test_cekim_blender_basarisizsa_hata_verir_ve_take_log_yazmaz(tmp_path):
    film = _film(tmp_path)
    with pytest.raises(RuntimeError):
        bko.cekim(film, "sc01_sh01", onay=True, calistir=lambda c, j: (1, "", "hata"), blender="/x/Blender")
    assert not (film / "04_cekim" / "take-log.csv").exists()


def test_unity_take_log_katmani_degismedi(tmp_path):
    import unity_kopru
    unity_kopru._take_log_ekle(tmp_path, "a", "a__unity__1")
    assert list(csv.DictReader((tmp_path / "04_cekim" / "take-log.csv").open(encoding="utf-8")))[0]["katman"] == "unity"


@pytest.mark.skipif(bko.blender_bul()[0] is None, reason="Blender kurulu degil")
def test_gercek_blender_iki_kareyi_headless_cizer(tmp_path):
    """Gercek duman testi: Blender 5.x ile 2 kare, dusuk cozunurluk, Eevee; PNG 16 bit ve dogru adlandirma."""
    film = _film(tmp_path, duration=2 / 24, glb=False)
    yol, job = bko.shot_job_hazirla(film, "sc01_sh01", motor="eevee", genislik=320, yukseklik=180)
    rc, out, err = bko._blender_calistir(bko.blender_bul()[0], yol)
    assert rc == 0, (err or out)[-800:]
    kareler = sorted(Path(job["frames_dir"]).glob("frame_*.png"))
    assert [k.name for k in kareler] == ["frame_00001.png", "frame_00002.png"]
    assert all(k.stat().st_size > 1000 for k in kareler)


# ---------------------------------------------------------------- faz 1b: kartin .glb'sini Blender'da ac / geri al
def _kart_film(tmp_path, glb_var=True):
    film = tmp_path / "kart-film"
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    kayit = {"description": "galleon"}
    if glb_var:
        (film / "01_bible" / "referans" / "nesne" / "gemi.glb").write_bytes(b"glTF" + b"\x00" * 64)
        kayit["glb"] = "01_bible/referans/nesne/gemi.glb"
    (film / "continuity.json").write_text(json.dumps({"objects": {"gemi": kayit}, "characters": {}, "locations": {}}), encoding="utf-8")
    return film


def test_ac_kartin_glbsini_blendera_acar_ve_cikis_yolunu_soyler(tmp_path):
    film = _kart_film(tmp_path)
    cmdler = []
    sonuc = bko.ac(film, "nesne", "gemi", baslat=lambda cmd: cmdler.append(cmd), blender="/x/Blender")
    assert sonuc["ok"] and sonuc["glb"] == "01_bible/referans/nesne/gemi.glb"
    assert sonuc["export_yolu"] == "01_bible/referans/nesne/_blender_cikis/gemi.glb"
    cmd = cmdler[0]
    assert cmd[0] == "/x/Blender" and "--background" not in cmd and "_blender_ac.py" in " ".join(cmd)
    job = json.loads(Path(cmd[-1]).read_text(encoding="utf-8"))
    assert job["glb"].endswith("gemi.glb") and job["export_yolu"].endswith("_blender_cikis/gemi.glb") and job["arka"] is False


def test_ac_glb_yoksa_acik_hata_verir(tmp_path):
    with pytest.raises(ValueError) as exc:
        bko.ac(_kart_film(tmp_path, glb_var=False), "nesne", "gemi", baslat=lambda c: None, blender="/x/Blender")
    assert "glb" in str(exc.value).lower()


def test_ac_bilinmeyen_grup_ve_kart_hata_verir(tmp_path):
    film = _kart_film(tmp_path)
    with pytest.raises(ValueError):
        bko.ac(film, "araba", "gemi", baslat=lambda c: None, blender="/x/Blender")
    with pytest.raises(ValueError):
        bko.ac(film, "nesne", "yok_kart", baslat=lambda c: None, blender="/x/Blender")


def test_glb_al_blender_cikisini_kilitler_eskisini_yedekler(tmp_path):
    film = _kart_film(tmp_path)
    cikis = film / "01_bible" / "referans" / "nesne" / "_blender_cikis" / "gemi.glb"
    cikis.parent.mkdir(parents=True)
    cikis.write_bytes(b"glTF" + b"\x01" * 200)
    sonuc = bko.glb_al(film, "nesne", "gemi")
    assert sonuc["ok"] and sonuc["glb"] == "01_bible/referans/nesne/gemi.glb"
    hedef = film / "01_bible" / "referans" / "nesne" / "gemi.glb"
    assert hedef.read_bytes()[4:6] == b"\x01\x01"
    assert (hedef.parent / "gemi.glb.bak").read_bytes()[4:6] == b"\x00\x00"        # eski surum yedeklendi
    kayit = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["objects"]["gemi"]
    assert kayit["glb"] == "01_bible/referans/nesne/gemi.glb" and kayit["kaynak_glb"] == "blender"
    assert kayit["description"] == "galleon"
    assert "glb_turetildigi" not in kayit


def test_glb_al_hunyuan_kaynakli_glb_duzenlemesinde_turetilmis_izi_korur(tmp_path):
    """E14: Hunyuan3D GLB'si Blender'da duzenlense de lisans bolge kisiti izlenir."""
    film = _kart_film(tmp_path)
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    cont["objects"]["gemi"]["kaynak_glb"] = "hunyuan3d-2.1"
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    cikis = film / "01_bible" / "referans" / "nesne" / "_blender_cikis" / "gemi.glb"
    cikis.parent.mkdir(parents=True)
    cikis.write_bytes(b"glTF" + b"\x01" * 200)
    bko.glb_al(film, "nesne", "gemi")
    kayit = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["objects"]["gemi"]
    assert kayit["kaynak_glb"] == "blender" and kayit["glb_turetildigi"] == "hunyuan3d-2.1"


def test_glb_al_gecersiz_baslik_ve_eksik_dosyayi_reddeder(tmp_path):
    film = _kart_film(tmp_path)
    with pytest.raises(ValueError) as exc:
        bko.glb_al(film, "nesne", "gemi")
    assert "blender" in str(exc.value).lower() and "dışa aktar" in str(exc.value).lower()   # yol ve ne yapilacagi soylenir
    sahte = tmp_path / "bozuk.glb"
    sahte.write_bytes(b"PK\x03\x04" + b"\x00" * 50)
    with pytest.raises(ValueError):
        bko.glb_al(film, "nesne", "gemi", dosya=str(sahte))


@pytest.mark.skipif(bko.blender_bul()[0] is None, reason="Blender kurulu degil")
def test_gercek_blender_glb_gidis_donus(tmp_path):
    """Gercek Blender 5.x: kupten GLB uret -> kartta ac(arka) = ice aktar + disa aktar -> glb_al ile kilitle."""
    import subprocess
    film = _kart_film(tmp_path, glb_var=False)
    kaynak = film / "01_bible" / "referans" / "nesne" / "gemi.glb"
    kod = ("import bpy;bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.mesh.primitive_cube_add();"
           f"bpy.ops.export_scene.gltf(filepath=r'{kaynak}')")
    subprocess.run([bko.blender_bul()[0], "-b", "--factory-startup", "--python-expr", kod], check=True, capture_output=True)
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    cont["objects"]["gemi"]["glb"] = "01_bible/referans/nesne/gemi.glb"
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    sonuc = bko.ac(film, "nesne", "gemi", arka=True)
    assert (film / sonuc["export_yolu"]).read_bytes()[:4] == b"glTF"
    assert bko.glb_al(film, "nesne", "gemi")["ok"]


def test_glb_al_kilitledikten_sonra_onizleme_resimlerini_yeniler(tmp_path, _onizleme_kaydedici):
    film = _kart_film(tmp_path)
    cikis = film / "01_bible" / "referans" / "nesne" / "_blender_cikis" / "gemi.glb"
    cikis.parent.mkdir(parents=True)
    cikis.write_bytes(b"glTF" + b"\x02" * 100)
    sonuc = bko.glb_al(film, "nesne", "gemi")
    assert len(_onizleme_kaydedici) == 1
    c = _onizleme_kaydedici[0]
    assert c["glb"] == film / "01_bible" / "referans" / "nesne" / "gemi.glb" and len(c["kameralar"]) == 3
    assert c["cikti"] == film / "01_bible" / "referans" / "nesne" / "gemi__glb_onizleme"
    assert len(sonuc["onizleme"]) == 3 and sonuc["onizleme"][0].endswith(".png")


def test_onizleme_render_hata_verirse_kilitleme_yine_basarili_uyari_doner(tmp_path, monkeypatch):
    film = _kart_film(tmp_path)
    cikis = film / "01_bible" / "referans" / "nesne" / "_blender_cikis" / "gemi.glb"
    cikis.parent.mkdir(parents=True)
    cikis.write_bytes(b"glTF" + b"\x02" * 100)

    def bozuk(*a, **k):
        raise _glb_kamera.GlbHatasi("Chrome yok")
    monkeypatch.setattr(_glb_kamera, "glb_acilar_render", bozuk)
    sonuc = bko.glb_al(film, "nesne", "gemi")
    assert sonuc["ok"] and sonuc["onizleme"] == [] and "Chrome yok" in sonuc["onizleme_uyari"]


def test_onizleme_kapatilirsa_render_cagrilmaz(tmp_path, _onizleme_kaydedici):
    film = _kart_film(tmp_path)
    cikis = film / "01_bible" / "referans" / "nesne" / "_blender_cikis" / "gemi.glb"
    cikis.parent.mkdir(parents=True)
    cikis.write_bytes(b"glTF" + b"\x02" * 100)
    assert bko.glb_al(film, "nesne", "gemi", onizleme=False)["ok"] and _onizleme_kaydedici == []


def test_cekim_plan_blendi_varsa_bos_sahne_yerine_onu_cizer(tmp_path):
    film = _film(tmp_path)
    blend = film / "03_previz" / "blender" / "sc01_sh01.blend"
    blend.parent.mkdir(parents=True, exist_ok=True)
    blend.write_bytes(b"BLEND")
    gorulen = []

    def sahte(cmd, job):
        gorulen.append((cmd, job["scene_path"]))
        kare_dizin = Path(job["frames_dir"])
        kare_dizin.mkdir(parents=True, exist_ok=True)
        for i in range(1, job["frame_count"] + 1):
            (kare_dizin / f"frame_{i:05d}.png").write_bytes(b"\x89PNG")
        return 0, "", ""

    import pytest as _p
    mp = _p.MonkeyPatch()
    try:
        mp.setattr(bko, "_kareleri_paketle", lambda d, h, fps: Path(h).write_bytes(b"mp4"))
        bko.cekim(film, "sc01_sh01", onay=True, calistir=sahte, blender="/x/Blender", genislik=320, yukseklik=180)
    finally:
        mp.undo()
    cmd, sahne = gorulen[0]
    assert sahne == str(blend) and str(blend) in cmd


def _sahte_render(cmd, job):
    kare_dizin = Path(job["frames_dir"])
    kare_dizin.mkdir(parents=True, exist_ok=True)
    for i in range(1, job["frame_count"] + 1):
        (kare_dizin / f"frame_{i:05d}.png").write_bytes(b"\x89PNG")
    return 0, "", ""


def _motoru_yaz(film, motor):
    yol = film / "03_previz" / "shotlist.json"
    veri = json.loads(yol.read_text(encoding="utf-8"))
    veri["shots"][0]["engine"] = motor
    yol.write_text(json.dumps(veri), encoding="utf-8")


def test_h3_plani_icin_blender_render_onizlemedir_gecti_damgasi_almaz(tmp_path, monkeypatch):
    """Kok neden: blockout render'i her zaman kapi=GECTI yaziliyordu; h3 plani icin bu gercek cekim degildir."""
    film = _film(tmp_path)
    _motoru_yaz(film, "h3")
    monkeypatch.setattr(bko, "_kareleri_paketle", lambda d, h, fps: Path(h).write_bytes(b"mp4"))
    bko.cekim(film, "sc01_sh01", onay=True, calistir=_sahte_render, blender="/x/Blender", genislik=320, yukseklik=180)
    son = list(csv.DictReader((film / "04_cekim" / "take-log.csv").open(encoding="utf-8")))[-1]
    assert son["kapi"] == "ONIZLEME"
    assert "onizleme" in son["not"]


def test_blender_plani_icin_blender_render_gercek_cekimdir_gecti(tmp_path, monkeypatch):
    film = _film(tmp_path)
    _motoru_yaz(film, "blender")
    monkeypatch.setattr(bko, "_kareleri_paketle", lambda d, h, fps: Path(h).write_bytes(b"mp4"))
    bko.cekim(film, "sc01_sh01", onay=True, calistir=_sahte_render, blender="/x/Blender", genislik=320, yukseklik=180)
    son = list(csv.DictReader((film / "04_cekim" / "take-log.csv").open(encoding="utf-8")))[-1]
    assert son["kapi"] == "GECTI"


def test_oto_onizleme_satirlarini_take_saymaz(tmp_path):
    import oto
    film = tmp_path / "f"
    (film / "04_cekim").mkdir(parents=True)
    (film / "04_cekim" / "take-log.csv").write_text(
        "zaman,shot,take,katman,kapi\n"
        "t,sc01_sh01,sc01_sh01__blender__1,blender,ONIZLEME\n"
        "t,sc01_sh02,sc01_sh02__kod__1,kod,GECTI\n", encoding="utf-8")
    assert [r["shot"] for r in oto._take_log_satirlari(film)] == ["sc01_sh02"]


def test_ortak_take_log_onizleme_satirlarini_saymaz(tmp_path):
    import _ortak
    film = tmp_path / "f"
    (film / "04_cekim").mkdir(parents=True)
    (film / "04_cekim" / "take-log.csv").write_text(
        "zaman,shot,take,katman,kapi\nt,s1,s1__blender__1,blender,ONIZLEME\nt,s1,s1__taslak__1,taslak,GECTI\n", encoding="utf-8")
    assert [r["take"] for r in _ortak.take_log(film)] == ["s1__taslak__1"]
