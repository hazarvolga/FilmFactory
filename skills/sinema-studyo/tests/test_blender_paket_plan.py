"""Faz B / B3: paket plani, yol siniri, job.json sozlesmesi, kaynak .blend korumasi. Gercek Blender yok (calistir sahtesi)."""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_paket as bp  # noqa: E402

ESTIMATE_RE = re.compile(r"tahmini\s+sure\s*~?([\d.]+)\s*(dk|saat)", re.IGNORECASE)  # gui routes/blender.py ile ayni
FRAMES_RE = re.compile(r"\((\d+)\s*kare", re.IGNORECASE)
SURUM = "Blender 5.2.1"


def _film(tmp_path):
    film = tmp_path / "paket-film"
    (film / "03_previz" / "blender").mkdir(parents=True)
    (film / "01_bible" / "referans" / "mekan").mkdir(parents=True)
    (film / "01_bible" / "referans" / "karakter").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [
        {"id": "sh01", "scene": 3}, {"id": "sh02", "scene": 4}]}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"ayse": {"glb": "01_bible/referans/karakter/ayse.glb"}},
        "objects": {}, "locations": {"liman": {"description": "liman"}}}), encoding="utf-8")
    (film / "03_previz" / "blender" / "sh01.blend").write_bytes(b"BLENDER-sh01")
    (film / "01_bible" / "referans" / "mekan" / "liman.blend").write_bytes(b"BLENDER-liman")
    (film / "01_bible" / "referans" / "karakter" / "ayse.glb").write_bytes(b"glTF....")
    return film.resolve()


def _agac(film):
    return sorted((p.relative_to(film).as_posix(), p.stat().st_size) for p in film.rglob("*"))


def _sahte_calistir(cikti_yaz=True, sonuc=None):
    cagrilar = []

    def calistir(cmd, job):
        cagrilar.append({"cmd": cmd, "job": job})
        if cikti_yaz and job.get("cikti_blend"):
            Path(job["cikti_blend"]).write_bytes(b"BLENDER-yeni")
        for ad in (job.get("render") or {}).get("adlar") or []:
            Path(job["render"]["klasor"], f"{ad}.png").write_bytes(b"png")
        veri = sonuc or {"ok": True, "adimlar": [{"betik": a["betik"], "sonuc": {"ok": True}} for a in job["adimlar"]]}
        return 0, "Blender 5.2\nbaska satir\n@@JSON@@" + json.dumps(veri) + "\n", ""

    calistir.cagrilar = cagrilar
    return calistir


def test_film_ici_yol_sinirlari(tmp_path):
    film = _film(tmp_path)
    for kotu in ("../x.blend", "/etc/x.blend", str(tmp_path / "dis.blend")):
        with pytest.raises(ValueError, match="film klasoru disina"):
            bp.film_ici(film, kotu)
    (tmp_path / "dis").mkdir()
    os.symlink(tmp_path / "dis", film / "03_previz" / "kacak")
    with pytest.raises(ValueError):
        bp.film_ici(film, "03_previz/kacak/x.blend")
    assert bp.film_ici(film, "03_previz/blender/sh01.blend") == film / "03_previz" / "blender" / "sh01.blend"


def test_kimlik_ve_hava_girdisi_disari_cikamaz(tmp_path):
    film = _film(tmp_path)
    for kotu in ("../sh01", "a/b", ".."):
        with pytest.raises(ValueError):
            bp.plan_kur(film, "atmosfer", plan=kotu, zaman="golden")
    with pytest.raises(ValueError, match="film klasoru disina"):
        bp.plan_kur(film, "hava", plan="sh01", tur="yagmur", girdi="../../dis.blend")


def test_cikti_girdiden_farkli(tmp_path):
    film = _film(tmp_path)
    plan = bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden")
    assert plan["cikti_blend"] == "03_previz/blender/sh01.atmosfer.blend" != plan["girdi"]
    with pytest.raises(ValueError, match="girdi ile ayni"):
        bp.plan_kur(film, "hava", plan="sh01", tur="kar", girdi="03_previz/blender/sh01.hava.blend")


def test_cikti_varsa_uzerine_yaz_olmadan_hata(tmp_path):
    film = _film(tmp_path)
    (film / "03_previz" / "blender" / "sh01.atmosfer.blend").write_bytes(b"eski")
    with pytest.raises(ValueError, match="--uzerine-yaz"):
        bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden")


def test_uzerine_yaz_bak_alir_kaynak_degismez(tmp_path):
    film = _film(tmp_path)
    kaynak = film / "03_previz" / "blender" / "sh01.blend"
    once = hashlib.sha256(kaynak.read_bytes()).hexdigest()
    cikti = film / "03_previz" / "blender" / "sh01.atmosfer.blend"
    cikti.write_bytes(b"eski-atmosfer")
    plan = bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden", uzerine_yaz=True)
    sonuc = bp.calistir_plan(plan, calistir=_sahte_calistir(), surum=SURUM)
    assert sonuc["ok"] is True
    assert (film / "03_previz" / "blender" / "sh01.atmosfer.bak.blend").read_bytes() == b"eski-atmosfer"
    assert cikti.read_bytes() == b"BLENDER-yeni"
    assert hashlib.sha256(kaynak.read_bytes()).hexdigest() == once


def test_sadece_plan_hic_dosya_yazmaz(tmp_path):
    film = _film(tmp_path)
    once = _agac(film)
    for islem, sec in (("qa", {"plan": "sh01", "gorsel": True, "audit": True}),
                       ("atmosfer", {"mekan": "liman", "zaman": "night", "bulut": 0.7}),
                       ("hava", {"plan": "sh01", "tur": "yagmur", "simsek": 2, "islaklik": 0.5}),
                       ("turntable", {"grup": "karakter", "ad": "ayse", "sadece_plan": True})):
        plan = bp.plan_kur(film, islem, **sec)
        json.dumps(plan)  # JSON'a dokulebilir
    assert _agac(film) == once


def test_job_json_semasi(tmp_path):
    film = _film(tmp_path)
    for islem, sec in (("qa", {"grup": "karakter", "ad": "ayse"}), ("atmosfer", {"plan": "sh01", "zaman": "golden"}),
                       ("hava", {"plan": "sh01", "tur": "toz"}), ("turntable", {"grup": "karakter", "ad": "ayse", "onay": True})):
        job = bp.plan_kur(film, islem, **sec)["job_veri"]
        assert set(job) == {"surum", "islem", "girdi", "girdi_tur", "cikti_blend", "vendor_dir", "adimlar", "render",
                            "rapor", "look0", "film"}
        assert job["film"] == str(film)
        assert job["surum"] == 1 and job["look0"] is True and job["islem"] == islem
        assert Path(job["vendor_dir"]).is_dir() and Path(job["girdi"]).is_absolute()
        for adim in job["adimlar"]:
            assert "save" not in adim["kw"]
            if adim["betik"] == "scene_mood":
                assert adim["kw"]["grade"] is False and adim["kw"]["keep_view"] is True
                assert adim["kw"]["use_exposure"] is False and adim["kw"]["mood"] == "none"
    assert bp.plan_kur(film, "qa", grup="karakter", ad="ayse")["job_veri"]["girdi_tur"] == "glb"


def test_kilitli_secenek_disaridan_reddedilir(tmp_path):
    film = _film(tmp_path)
    for anahtar in ("grade", "keep_view", "use_exposure", "mood"):
        with pytest.raises(ValueError, match="kilitli"):
            bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden", **{anahtar: True})
    with pytest.raises(ValueError, match="bilinmeyen"):
        bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden", save="x.blend")


def test_komut_bicimi(tmp_path):
    cmd = bp.komut("/x/Blender", tmp_path / "j.json", tmp_path / "a.blend")
    assert cmd[:4] == ["/x/Blender", "--background", "--factory-startup", str(tmp_path / "a.blend")]
    assert cmd[4:7] == ["--python-exit-code", "1", "--python"] and cmd[7].endswith("_blender_paket_ic.py")
    assert cmd[8:] == ["--", str(tmp_path / "j.json")]
    glb = bp.komut("/x/Blender", tmp_path / "j.json", None)
    assert glb[:4] == ["/x/Blender", "--background", "--factory-startup", "--python-exit-code"]


def test_hava_girdisi_atmosfer_varsa_onu_secer(tmp_path):
    film = _film(tmp_path)
    assert bp.plan_kur(film, "hava", plan="sh01", tur="yagmur")["girdi"] == "03_previz/blender/sh01.blend"
    (film / "03_previz" / "blender" / "sh01.atmosfer.blend").write_bytes(b"x")
    plan = bp.plan_kur(film, "hava", plan="sh01", tur="yagmur", simsek=1)
    assert plan["girdi"] == "03_previz/blender/sh01.atmosfer.blend"
    assert plan["cikti_blend"] == "03_previz/blender/sh01.hava.blend"
    assert [a["betik"] for a in plan["job_veri"]["adimlar"]] == ["precipitation", "lightning"]
    assert "ENV_Weather" in plan["beklenen_koleksiyonlar"]
    assert plan["job_veri"]["adimlar"][0]["kw"]["max_count"] == 150000


def test_mekan_atmosfer_yolu(tmp_path):
    film = _film(tmp_path)
    plan = bp.plan_kur(film, "atmosfer", mekan="liman", zaman="blue_hour")
    assert plan["girdi"] == "01_bible/referans/mekan/liman.blend"
    assert plan["cikti_blend"] == "01_bible/referans/mekan/liman.atmosfer.blend"
    assert plan["beklenen_koleksiyonlar"] == ["ENV_Mood", "ENV_World"]
    assert plan["sahne"] is None


def test_surum_kapisi_5_1_hata_sadece_plan_muaf(tmp_path):
    film = _film(tmp_path)
    plan = bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden")  # plan icin surum sorulmaz
    calistir = _sahte_calistir()
    with pytest.raises(ValueError, match=r"Blender 5\.2\+ gerekli \(bulunan Blender 5\.1\.0\)"):
        bp.calistir_plan(plan, calistir=calistir, surum="Blender 5.1.0")
    assert calistir.cagrilar == []
    assert not (film / "04_cekim").exists()
    assert bp.surum_uygun("Blender 5.2.0") and bp.surum_uygun("Blender 6.0") and not bp.surum_uygun(None)


def test_turntable_onaysiz_tahmin_hatasi(tmp_path):
    film = _film(tmp_path)
    with pytest.raises(ValueError) as exc:
        bp.plan_kur(film, "turntable", grup="karakter", ad="ayse", boyut="512x512")
    metin = str(exc.value)
    assert "onay gerekli" in metin and "Tahmini sure ~" in metin
    assert ESTIMATE_RE.search(metin) and FRAMES_RE.search(metin).group(1) == "4" and "512x512" in metin


def test_turntable_aci_kareleri(tmp_path):
    film = _film(tmp_path)
    plan = bp.plan_kur(film, "turntable", grup="karakter", ad="ayse", onay=True)
    render = plan["job_veri"]["render"]
    assert render["kareler"] == [1, 46, 91, 181]
    assert render["adlar"] == ["on", "uc_ceyrek", "profil", "arka"]
    assert render["motor"] == "workbench"
    kw = plan["job_veri"]["adimlar"][0]["kw"]
    assert plan["job_veri"]["adimlar"][0]["betik"] == "turntable" and kw["frames"] == 360 and kw["rig"] == "studio"
    assert plan["cikti_blend"] == "01_bible/referans/karakter/_blender_cikis/turntable/ayse.turntable.blend"
    sonuc = bp.calistir_plan(plan, calistir=_sahte_calistir(), surum=SURUM)
    assert [Path(p).name for p in sonuc["gorseller"]] == ["on.png", "uc_ceyrek.png", "profil.png", "arka.png"]


def test_qa_rapor_yazilir_blend_kaydi_yok(tmp_path):
    film = _film(tmp_path)
    plan = bp.plan_kur(film, "qa", plan="sh01", gorsel=True)
    assert plan["cikti_blend"] is None and plan["rapor"] == "03_previz/blender/qa/sh01.qa.json"
    assert [a["betik"] for a in plan["job_veri"]["adimlar"]] == ["qa_check", "review_shots"]
    calistir = _sahte_calistir()
    sonuc = bp.calistir_plan(plan, calistir=calistir, surum=SURUM)
    rapor = json.loads((film / "03_previz" / "blender" / "qa" / "sh01.qa.json").read_text(encoding="utf-8"))
    assert rapor["ok"] is True and sonuc["rapor"] == plan["rapor"]
    assert json.loads(Path(calistir.cagrilar[0]["cmd"][-1]).read_text(encoding="utf-8"))["islem"] == "qa"


def test_blender_cikti_blend_uretmezse_hata(tmp_path):
    film = _film(tmp_path)
    plan = bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden")
    with pytest.raises(RuntimeError, match="kaydedilmedi"):
        bp.calistir_plan(plan, calistir=_sahte_calistir(cikti_yaz=False), surum=SURUM)


def test_gecersiz_secenekler(tmp_path):
    film = _film(tmp_path)
    kotu = [("atmosfer", {"plan": "sh01", "zaman": "dusk"}), ("atmosfer", {"plan": "sh01", "zaman": "noon", "bulut": 2}),
            ("hava", {"plan": "sh01", "tur": "dolu"}), ("hava", {"plan": "sh01", "tur": "kar", "siddet": "asiri"}),
            ("hava", {"plan": "sh01", "tur": "kar", "max_parcacik": 400001}),
            ("hava", {"plan": "sh01", "tur": "kar", "islaklik": -0.1}), ("qa", {"plan": "sh01", "mekan": "liman"}),
            ("qa", {}), ("turntable", {"grup": "mekan", "ad": "liman", "onay": True}),
            ("atmosfer", {"plan": "yok", "zaman": "noon"})]
    for islem, sec in kotu:
        with pytest.raises(ValueError):
            bp.plan_kur(film, islem, **sec)


def test_plan_kimligi_nokta_kabul_etmez(tmp_path):
    """M3: --plan foo.atmosfer baska bir planin turev ciktisi olur; plan kimligi GUI deseniyle ayni (nokta yok)."""
    film = _film(tmp_path)
    (film / "03_previz" / "blender" / "sh01.atmosfer.blend").write_bytes(b"x")
    for islem, kw in (("atmosfer", {"zaman": "golden"}), ("qa", {}), ("hava", {"tur": "yagmur"})):
        with pytest.raises(ValueError, match="plan kimligi"):
            bp.plan_kur(film, islem, plan="sh01.atmosfer", **kw)
    bp.plan_kur(film, "atmosfer", mekan="liman", zaman="golden")  # mekan deseni degismedi


def test_cikti_yolu_sembolik_bagsa_reddedilir(tmp_path):
    """M3: film icinde baska bir kaynaga isaret eden sembolik bag cikti olarak yazilmaz."""
    film = _film(tmp_path)
    (film / "03_previz" / "blender" / "sh02.blend").write_bytes(b"BLENDER-sh02")
    os.symlink(film / "03_previz" / "blender" / "sh02.blend", film / "03_previz" / "blender" / "sh01.atmosfer.blend")
    with pytest.raises(ValueError, match="sembolik bag"):
        bp.plan_kur(film, "atmosfer", plan="sh01", zaman="golden", uzerine_yaz=True)
    assert (film / "03_previz" / "blender" / "sh02.blend").read_bytes() == b"BLENDER-sh02"


def test_bellek_kapisi_mlx_hatasini_uyari_yapar_ve_az_ramde_durur():
    """M5: CLI turntable yolu da hafif RAM kuralini uygular; MLX bosaltma hatasi yutulmaz, uyari olur."""
    uyarilar = bp.bellek_kapisi(bosalt=lambda: "MLX modelleri boşaltılamadı (URLError)", bos_ram=lambda: 20.0)
    assert uyarilar == ["MLX modelleri boşaltılamadı (URLError)"]
    assert bp.bellek_kapisi(bosalt=lambda: None, bos_ram=lambda: None) == [
        "Boş RAM ölçülemedi; hafif bellek kuralı denetlenemedi."]
    with pytest.raises(RuntimeError, match="hafif kural"):
        bp.bellek_kapisi(bosalt=lambda: None, bos_ram=lambda: 3.0)


def test_turntable_az_ramde_hic_yazmadan_durur(tmp_path):
    film = _film(tmp_path)
    plan = bp.plan_kur(film, "turntable", grup="karakter", ad="ayse", onay=True)
    once = _agac(film)
    calistir = _sahte_calistir()
    with pytest.raises(RuntimeError, match="hafif kural"):
        bp.calistir_plan(plan, calistir=calistir, surum=SURUM,
                         bellek=lambda: bp.bellek_kapisi(bosalt=lambda: None, bos_ram=lambda: 3.0))
    assert calistir.cagrilar == [] and _agac(film) == once
    sonuc = bp.calistir_plan(plan, calistir=_sahte_calistir(), surum=SURUM, bellek=lambda: ["uyari"])
    assert sonuc["uyarilar"] == ["uyari"]
