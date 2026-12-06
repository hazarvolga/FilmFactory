"""DZ-9 ve DZ-13 skill birim testleri (sifir GPU/LLM)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kapi  # noqa: E402
import _pilot_kare  # noqa: E402
import _pilot_uretici  # noqa: E402
import _yorumcu  # noqa: E402
import niyet  # noqa: E402
import onay  # noqa: E402


def _hazir_film(tmp_path):
    film = tmp_path / "film"
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    kf = film / "03_previz" / "keyframes" / "sc01_sh01.png"
    kf.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    (film / "onaylar.json").write_text(
        json.dumps({"hat_surumu": "2.9.0", "kip": "otomatik", "onaylar": {}, "atlamalar": []}),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sc01_sh01", "scene": 1, "keyframe": "03_previz/keyframes/sc01_sh01.png"}]}),
        encoding="utf-8",
    )
    return film


# ---------------------------------------------------------------- DZ-9
def test_dz9_otomatik_goz_denetimi_yonetmen_onayi_sayilmaz(tmp_path):
    film = _hazir_film(tmp_path)
    # Kayit yokken eksik sayilir
    assert _kapi.keyframe_durumlari(film) == {"sc01_sh01": "eksik"}
    assert "sc01_sh01" in _kapi.keyframe_sorunu(film)

    # Pilot otomatik on-kayit yazarsa yonetmen onayi sayilmaz!
    assert onay.ver_keyframe(film, "sc01_sh01", "ok", "ok", "ok", "oto", kaynak="otomatik") == ""
    assert _kapi.keyframe_kaynaklari(film) == {"sc01_sh01": "otomatik"}

    sorun = _kapi.keyframe_sorunu(film)
    assert "otomatik, yonetmen bakmadi" in sorun.lower()
    assert "sc01_sh01" in sorun

    kontrol, kayit = _kapi.keyframe_sorunu_kademeli(film)
    assert kontrol == ""
    assert "otomatik, yonetmen bakmadi" in kayit.lower()

    # _pilot_uretici._oto_goz bunu "tamam" diye gecirmemeli.
    soz = _pilot_uretici._oto_goz(film, lambda k, a: (0, "", ""))
    assert "otomatik, yonetmen bakmadi" in soz.lower()
    assert "kayıtları tamam" not in soz.lower()

    # Yonetmen kendisi onaylayinca gecer.
    assert onay.ver_keyframe(film, "sc01_sh01", "ok", "ok", "ok", "bakildi", kaynak="yonetmen") == ""
    assert _kapi.keyframe_kaynaklari(film) == {"sc01_sh01": "yonetmen"}
    assert _kapi.keyframe_sorunu(film) == ""


def test_dz9_pilot_kare_goz_denetimi_ozeti_ayrimi():
    eksik = _pilot_kare.goz_denetimi_ozeti({"id": "s1"}, approval_status="eksik", gates_kayitli=False, gates_kaynak=None)
    assert eksik["gecti"] is False and eksik["durum"] == "eksik"

    oto = _pilot_kare.goz_denetimi_ozeti({"id": "s1"}, approval_status="ok", gates_kayitli=True, gates_kaynak="otomatik")
    assert oto["gecti"] is False and oto["durum"] == "otomatik"
    assert "otomatik" in oto["etiket"].lower() and "bakmadı" in oto["etiket"].lower()

    ok = _pilot_kare.goz_denetimi_ozeti({"id": "s1"}, approval_status="ok", gates_kayitli=True, gates_kaynak="yonetmen")
    assert ok["gecti"] is True and ok["durum"] == "ok"


# ---------------------------------------------------------------- DZ-13
def test_dz13_niyet_yedek_taslak_nedeni_kaydeder_ve_gosterir(tmp_path):
    film = _hazir_film(tmp_path)
    (film / "continuity.json").write_text(json.dumps({"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}), encoding="utf-8")

    def bozuk_yorumla(_soz, mevcut=None, baglam=None):
        raise _yorumcu.YorumHatasi("MLX-Serve zaman asimina ugradi")

    sonuc = niyet.yaz(film, "sc01_sh01", "Mum isiginda kitap sayfasi cevrilir.", yorumla=bozuk_yorumla, yedek_taslak=True)
    assert sonuc["durum"] == "taslak"
    assert "MLX-Serve zaman asimina ugradi" in sonuc["kart"].get("taslak_neden", "")

    gosterilen = niyet.goster(film, "sc01_sh01")
    assert len(gosterilen) == 1
    assert gosterilen[0]["niyet_kaynak"] == "taslak"
    assert "MLX-Serve zaman asimina ugradi" in gosterilen[0]["niyet_neden"]
    assert gosterilen[0]["niyet_hata"] == gosterilen[0]["niyet_neden"]

    # Eski taslak kartta taslak_neden bossa acik varsayilan Turkce neden doner.
    sl_p = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_p.read_text(encoding="utf-8"))
    sl["shots"][0]["niyet"].pop("taslak_neden", None)
    sl["shots"][0].pop("niyet_neden", None)
    sl_p.write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")

    g2 = niyet.goster(film, "sc01_sh01")[0]
    assert g2["niyet_kaynak"] == "taslak"
    assert g2["niyet_neden"] == "Dil modeli niyet kartını yazamadı; otomatik taslak kullanıldı."
