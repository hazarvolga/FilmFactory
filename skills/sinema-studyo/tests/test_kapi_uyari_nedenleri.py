"""Kapi uyarilarinin gercek nedeni: H3 olmayan planda keyframe goz kapisi uygulanmaz; cekim oncesi kurgu/take/master henuz yoktur.
Gercek eksikler (Look DNA kilidi = yonetmen karari) GIZLENMEZ; H3 varsayilani ve karisik motorlar korunur."""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _look_dna  # noqa: E402
import _uretim_kapilari  # noqa: E402
import oto  # noqa: E402
from test_oto_blender_plan import _blender_film  # noqa: E402


def _madde(rapor, kapi, mid):
    return next((m for m in rapor[kapi]["maddeler"] if m["id"] == mid), None)


def _kilitsiz_dna(film):
    """Look DNA dosyasi var ama KILITLI DEGIL (kilit yonetmen sozuyle verilir; test bunu vermez)."""
    (film / "01_bible").mkdir(exist_ok=True)
    _look_dna.kaydet(film, {**_look_dna.sablon(), "kilitli": False})


def _motorlar(film, motorlar):
    yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    sl["shots"] = [({"id": f"sc01_sh0{i + 1}", "duration_s": 5.0, **({"engine": m} if m else {})}) for i, m in enumerate(motorlar)]
    yol.write_text(json.dumps(sl), encoding="utf-8")


def test_yalniz_blender_planli_filmde_keyframe_goz_kapisi_uygulanmaz_ok_der(tmp_path):
    film = _blender_film(tmp_path)
    m = _madde(_uretim_kapilari.dort_kapi_raporu(film), "look_gate", "keyframe_goz")
    assert m["durum"] == "ok" and "H3 plani yok" in m["detay"]


def test_h3_plani_varsa_keyframe_uyarisi_korunur_varsayilan_motor_h3_sayilir(tmp_path):
    film = _blender_film(tmp_path)
    _motorlar(film, [None, None])                                     # engine yok = h3 (varsayilan)
    assert _madde(_uretim_kapilari.dort_kapi_raporu(film), "look_gate", "keyframe_goz")["durum"] == "uyari"
    _motorlar(film, ["blender", "h3"])                               # karisik motor: H3 plani var
    assert _madde(_uretim_kapilari.dort_kapi_raporu(film), "look_gate", "keyframe_goz")["durum"] == "uyari"


def test_look_dna_kilidi_eksikligi_gizlenmez_yonetmen_karari_uyari_olarak_kalir(tmp_path):
    film = _blender_film(tmp_path)
    _kilitsiz_dna(film)
    m = _madde(_uretim_kapilari.dort_kapi_raporu(film), "look_gate", "look_dna")
    assert m["durum"] in ("uyari", "blok") and "kilit" in m["detay"].lower()


def test_cekim_oncesi_uyarilarda_henuz_olmayan_take_kurgu_master_engeli_yoktur(tmp_path):
    film = _blender_film(tmp_path)
    _kilitsiz_dna(film)
    uyarilar, rapor = [], []
    oto._kapi_uyarilari(film, uyarilar, rapor, "durak2_cekim_oncesi", haric=oto.CEKIM_ONCESI_HENUZ_OLMAYAN)
    metin = "\\n".join(uyarilar)
    assert "take_secimi" not in metin and "edit_json" not in metin and "teslim_master" not in metin
    assert "look_dna" in metin                                         # gercek eksik gorunur kalir


def test_kurgu_sonrasi_uyarilarda_master_henuz_beklenmez_ama_kalanlar_gorunur(tmp_path):
    film = _blender_film(tmp_path)
    _kilitsiz_dna(film)
    uyarilar, rapor = [], []
    oto._kapi_uyarilari(film, uyarilar, rapor, "durak2_kurgu_sonrasi", haric=oto.KURGU_SONRASI_HENUZ_OLMAYAN)
    metin = "\\n".join(uyarilar)
    assert "teslim_master" not in metin and "look_dna" in metin


def test_haric_verilmezse_eski_davranis_ayni(tmp_path):
    film = _blender_film(tmp_path)
    uyarilar, rapor = [], []
    oto._kapi_uyarilari(film, uyarilar, rapor, "durak3")
    assert any("teslim_master" in u for u in uyarilar)


def test_hazir_kapi_olan_h3_lisans_uyarisi_pilotta_korunur(tmp_path):
    film = _blender_film(tmp_path)
    _motorlar(film, ["h3"])
    uyarilar, rapor = [], []
    oto._kapi_uyarilari(film, uyarilar, rapor, "durak2_cekim_oncesi", haric=oto.CEKIM_ONCESI_HENUZ_OLMAYAN)
    assert any("production_gate" in u and "h3" in u.lower() for u in uyarilar) or any("lisans" in u.lower() for u in uyarilar)
