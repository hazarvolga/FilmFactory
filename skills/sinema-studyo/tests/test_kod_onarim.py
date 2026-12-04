"""Serbest sahne onarim dongusu (_kod_onarim) ve sahne-uret / sablona-don alt komutlari.

Gercek LLM, VLM, Chrome cagrisi yok: kayitli yanitlar, sahte denetimler ve sahte VLM kullanilir."""
import json
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kod_denetim  # noqa: E402
import _kod_onarim  # noqa: E402
import _kod_serbest  # noqa: E402
import kod  # noqa: E402

SAHTE_KOK = Path(__file__).resolve().parent / "fixtures" / "kod_runtime_kok"
YANITLAR = Path(__file__).resolve().parent / "fixtures" / "kod_serbest"
SHOT = {"id": "sc01_sh01", "engine": "kod", "purpose": "Dönen küp", "duration_s": 2.0}


@pytest.fixture(autouse=True)
def ortam(monkeypatch, tmp_path):
    monkeypatch.setenv("FF_KOD_RUNTIME_KOK", str(SAHTE_KOK))
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))
    bosaltilan = []
    monkeypatch.setattr(_kod_serbest, "model_bosalt", lambda model=None: bosaltilan.append(model))
    return bosaltilan


def _film(tmp_path, shot=SHOT):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"film": "f", "shots": [shot]}), encoding="utf-8")
    return film


def _yanitlar(tmp_path, *adlar):
    d = tmp_path / "yanitlar"
    d.mkdir(exist_ok=True)
    for i, ad in enumerate(adlar, 1):
        shutil.copy(YANITLAR / f"{ad}.yanit.json", d / f"{i}.yanit.json")
    return d


def statik_sahte(kaynak, mod="serbest"):
    if "Math.random" in kaynak:
        return {"ok": False, "ihlaller": [{"kural": "math_random", "satir": 6, "sutun": 18, "mesaj": "Math.random yasak"}]}
    return {"ok": True, "ihlaller": []}


def _dinamik_sahte(ok=True):
    def dinamik(html, tmp, frames):
        tmp = Path(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        kare = tmp / "000000.png"
        import cv2
        import numpy as np
        img = np.zeros((36, 64, 3), np.uint8)
        img[:, :32] = 200
        cv2.imwrite(str(kare), img)
        if ok:
            return {"ok": True, "ihlaller": [], "kareler": [str(kare)]}
        return {"ok": False, "ihlaller": [{"kural": "siyah_kare", "mesaj": "bos", "kare": 0}], "kareler": []}
    return dinamik


def _vlm(karar="uygun", notlar=()):
    return lambda govde: {"choices": [{"message": {"content": json.dumps({"karar": karar, "notlar": list(notlar)})}}]}


def _dongu(film, yanit_dizin, **ek):
    taban = dict(gonder=_kod_serbest.kayitli_gonder(yanit_dizin), vlm_gonder=_vlm(), denetle_statik=statik_sahte,
                 denetle_dinamik=_dinamik_sahte(), width=320, height=180, fps=24, stil=None, duzeltme=None)
    return _kod_onarim.dongu(film, SHOT, **{**taban, **ek})


def test_dongu_ilk_turda_gecer(tmp_path):
    film = _film(tmp_path)
    s = _dongu(film, _yanitlar(tmp_path, "basit_kup"))
    assert s.durum == "gecti"
    assert [t.durum for t in s.turlar] == ["gecti"]
    kd = film / "03_previz" / "kod"
    assert s.modul_yol == kd / "serbest" / "sc01_sh01.mjs" and s.modul_yol.is_file()
    assert s.html_yol == kd / "sc01_sh01.html" and s.html_yol.is_file()
    koken = json.loads((kd / "serbest" / "sc01_sh01.json").read_text())
    assert koken["denetim"]["durum"] == "gecti"
    assert koken["model"] == "mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit"
    assert len(koken["istem_sha256"]) == 64
    assert koken["turlar"][0]["durum"] == "gecti"
    assert _kod_denetim.denetim_gecerli_mi(film, "sc01_sh01", s.html_yol) == (True, "")
    assert '"modul_url": "' + s.modul_yol.resolve().as_uri() in s.html_yol.read_text()


def test_dongu_statik_ihlal_sonra_duzelir(tmp_path):
    film = _film(tmp_path)
    d = _yanitlar(tmp_path, "ihlalli", "duzeltilmis")
    gonder = _kod_serbest.kayitli_gonder(d)
    s = _dongu(film, d, gonder=gonder)
    assert s.durum == "gecti"
    assert [t.durum for t in s.turlar] == ["statik_kaldi", "gecti"]
    assert s.turlar[0].ihlaller[0]["kural"] == "math_random"
    ikinci_istem = json.dumps(gonder.gonderilenler[1]["messages"], ensure_ascii=False)
    assert "math_random" in ikinci_istem
    assert "ctx.rand()" in s.modul_yol.read_text()


def test_dongu_uc_turda_tukenir_html_yazmaz(tmp_path):
    film = _film(tmp_path)
    s = _dongu(film, _yanitlar(tmp_path, "ihlalli", "ihlalli", "ihlalli"))
    assert s.durum == "basarisiz"
    assert len(s.turlar) == 3 and all(t.durum == "statik_kaldi" for t in s.turlar)
    kd = film / "03_previz" / "kod"
    assert s.html_yol is None and not (kd / "sc01_sh01.html").exists()
    assert not (kd / "serbest" / "sc01_sh01.mjs").exists()
    assert "Math.random" in (kd / "serbest" / "sc01_sh01.taslak.mjs").read_text()
    koken = json.loads((kd / "serbest" / "sc01_sh01.json").read_text())
    assert koken["denetim"]["durum"] == "kaldi"
    assert koken["son_deneme"]["durum"] == "kaldi"


def test_dongu_tukenirse_eski_gecerli_sahneye_dokunmaz(tmp_path):
    film = _film(tmp_path)
    ilk = _dongu(film, _yanitlar(tmp_path, "basit_kup"))
    eski_html = ilk.html_yol.read_text()
    d2 = tmp_path / "y2"
    d2.mkdir()
    for i in (1, 2, 3):
        shutil.copy(YANITLAR / "ihlalli.yanit.json", d2 / f"{i}.yanit.json")
    s = _dongu(film, d2)
    assert s.durum == "basarisiz"
    assert ilk.html_yol.read_text() == eski_html
    assert _kod_denetim.denetim_gecerli_mi(film, "sc01_sh01", ilk.html_yol)[0] is True


def test_dongu_dinamik_kaldi(tmp_path):
    film = _film(tmp_path)
    s = _dongu(film, _yanitlar(tmp_path, "basit_kup"), max_tur=1, denetle_dinamik=_dinamik_sahte(False))
    assert [t.durum for t in s.turlar] == ["dinamik_kaldi"]
    assert s.durum == "basarisiz"


def test_dongu_vlm_duzelt_notu_modele_doner(tmp_path):
    film = _film(tmp_path)
    d = _yanitlar(tmp_path, "basit_kup", "duzeltilmis")
    gonder = _kod_serbest.kayitli_gonder(d)
    cevaplar = iter([_vlm("duzelt", ["Küp çok küçük"]), _vlm("uygun")])
    s = _dongu(film, d, gonder=gonder, vlm_gonder=lambda g: next(cevaplar)(g))
    assert [t.durum for t in s.turlar] == ["elestiri_duzelt", "gecti"]
    assert "Küp çok küçük" in json.dumps(gonder.gonderilenler[1]["messages"], ensure_ascii=False)


def test_dongu_bitince_model_bosaltilir(tmp_path, monkeypatch, ortam):
    film = _film(tmp_path)
    yanit = json.loads(json.loads((YANITLAR / "basit_kup.yanit.json").read_text())["choices"][0]["message"]["content"])
    monkeypatch.setattr(_kod_serbest, "modul_iste", lambda mesajlar, gonder=None, model=None: yanit)
    s = _kod_onarim.dongu(film, SHOT, stil=None, duzeltme=None, gonder=None, vlm_gonder=_vlm(),
                          denetle_statik=statik_sahte, denetle_dinamik=_dinamik_sahte(), width=320, height=180)
    assert s.durum == "gecti"
    assert len(ortam) == 1


def test_dongu_model_hatasi_basarisiz_ve_bosaltir(tmp_path, monkeypatch, ortam):
    film = _film(tmp_path)

    def kopuk(mesajlar, gonder=None, model=None):
        raise OSError("baglanti yok")

    monkeypatch.setattr(_kod_serbest, "modul_iste", kopuk)
    s = _kod_onarim.dongu(film, SHOT, stil=None, duzeltme=None, gonder=None, vlm_gonder=_vlm(),
                          denetle_statik=statik_sahte, denetle_dinamik=_dinamik_sahte())
    assert s.durum == "basarisiz" and len(s.turlar) == 1
    assert s.turlar[0].ihlaller[0]["kural"] == "model_hatasi"
    assert len(ortam) == 1


def test_sahne_uret_dry_run_yazmaz(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    once = sorted(p.relative_to(film) for p in film.rglob("*"))
    monkeypatch.setattr(_kod_onarim, "model_hazir", lambda model: False)
    rc = kod.calistir(["sahne-uret", str(film), "--plan", "sc01_sh01", "--stil", "manga", "--tur", "2",
                       "--dry-run", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["durum"] == "dry-run"
    assert out["plan"] == "sc01_sh01" and out["stil"] == "manga" and out["tur"] == 2
    assert out["model"] == "mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit"
    assert out["model_hazir"] is False
    assert out["tahmin_dk"] > 0
    assert any("model" in u.lower() for u in out["uyarilar"])
    assert sorted(p.relative_to(film) for p in film.rglob("*")) == once


def test_sahne_uret_tur_siniri(tmp_path, capsys):
    film = _film(tmp_path)
    with pytest.raises(SystemExit):
        kod.calistir(["sahne-uret", str(film), "--plan", "sc01_sh01", "--tur", "4", "--dry-run"])


def test_sahne_uret_kayitli_yanitla_calisir(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path)
    d = _yanitlar(tmp_path, "basit_kup")
    monkeypatch.setattr(_kod_onarim._kod_denetim, "statik_denetle", statik_sahte)
    monkeypatch.setattr(_kod_onarim._kod_denetim, "dinamik_denetle", _dinamik_sahte())
    monkeypatch.setattr(_kod_onarim._kod_elestirmen, "vlm_karar",
                        lambda kare, plan, hedef, stil, gonder=None: {"karar": "uygun", "notlar": []})
    rc = kod.calistir(["sahne-uret", str(film), "--plan", "sc01_sh01", "--kayitli-yanit", str(d), "--json"])
    assert rc == 0, capsys.readouterr()
    out = json.loads(capsys.readouterr().out)
    assert out["durum"] == "gecti"
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text())
    assert sl["shots"][0]["kod_mod"] == "serbest"


def test_sablona_don_arsive_tasir_silmez(tmp_path, capsys):
    film = _film(tmp_path)
    s = _dongu(film, _yanitlar(tmp_path, "basit_kup"))
    modul_metni = s.modul_yol.read_text()
    rc = kod.calistir(["sablona-don", str(film), "--plan", "sc01_sh01", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    kd = film / "03_previz" / "kod"
    assert not s.modul_yol.exists() and not s.html_yol.exists()
    arsiv = list((kd / "serbest" / "arsiv").iterdir())
    assert len(arsiv) == 1 and arsiv[0].name.startswith("sc01_sh01_")
    assert (arsiv[0] / "sc01_sh01.mjs").read_text() == modul_metni
    assert (arsiv[0] / "sc01_sh01.html").is_file() and (arsiv[0] / "sc01_sh01.json").is_file()
    assert len(out["tasinan"]) >= 3
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text())
    assert sl["shots"][0]["kod_mod"] == "sablon"


def test_sablona_don_elle_yazilmis_htmle_dokunmaz(tmp_path, capsys):
    film = _film(tmp_path)
    kd = film / "03_previz" / "kod"
    kd.mkdir(parents=True)
    (kd / "sc01_sh01.html").write_text("<html>elle</html>", encoding="utf-8")
    assert kod.calistir(["sablona-don", str(film), "--plan", "sc01_sh01", "--json"]) == 0
    assert (kd / "sc01_sh01.html").read_text() == "<html>elle</html>"
