"""Dalga B1: Durak 1 komut sirasi kilidi ve `hikaye lining` gercek cikti testi.

Sira: brief -> sinopsis -> senaryo --gecis 1 -> oneri-terfi --yaz -> sureklilik -> senaryo --gecis 2 -> baglanti -> lining --yaz.
"""
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import oto  # noqa: E402
from test_oto import _mock_runner_for, _seed_film  # noqa: E402

ONCE_SENARYO_HATTI = [
    ("hikaye", "sinopsis"),
    ("hikaye", "onayla"),
    ("hikaye", "sahneler"),
]
SENARYO_HATTI = [
    ("hikaye", "senaryo", "1"),
    ("hikaye", "oneri-terfi", None),
    ("hikaye", "sureklilik", None),
    ("hikaye", "senaryo", "2"),
    ("hikaye", "karakter-bagla", None),
    ("hikaye", "sekans-oner", None),
    ("hikaye", "onayla", "senaryo"),
    ("hikaye", "baglanti", None),
    ("hikaye", "lining", None),
]


def _imza(komut, args):
    alt = args[0]
    if alt == "senaryo":
        return (komut, alt, args[args.index("--gecis") + 1])
    if alt == "onayla":
        return (komut, alt, args[2]) if args[2] == "senaryo" else (komut, alt)
    return (komut, alt, None) if alt in ("oneri-terfi", "sureklilik", "baglanti", "lining", "karakter-bagla", "sekans-oner") else (komut, alt)


def test_durak1_adim_sirasi_senaryo_gecisleri_arasinda_sureklilik():
    s = list(oto.DURAK1_ADIMLAR)
    assert s.index("sinopsis") < s.index("sahneler") < s.index("senaryo") < s.index("sureklilik") < s.index("baglanti")


def test_durak1_dry_run_komut_sirasi_snapshot(tmp_path):
    film = _seed_film(tmp_path)
    rc, rapor = oto.baslat(film, durak=1, dry_run=True)
    assert rc == 0
    komutlar = [(x["komut"][0], x["komut"][1:]) for x in rapor["calistirilan"]]
    imzalar = [_imza(k, a) for k, a in komutlar if k == "hikaye"]
    beklenen = [
        ("hikaye", "sinopsis"), ("hikaye", "onayla"), ("hikaye", "sahneler"),
        *SENARYO_HATTI,
    ]
    # plan_taslagi vb. sonraki adimlar sirayi bozmamali: ilk 10 komut kilitli
    assert imzalar[: len(beklenen)] == beklenen
    ter = next(a for k, a in komutlar if a[0] == "oneri-terfi")
    assert "--yaz" in ter
    lin = next(a for k, a in komutlar if a[0] == "lining")
    assert "--yaz" in lin


def test_durak1_gercek_kosu_komut_sirasi(tmp_path, tam_otomatik):
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)
    rc, rapor = oto.baslat(film, durak=1, dry_run=False, calistir=run)
    assert rc == 0, rapor.get("son_hata")
    imzalar = [_imza(k, a) for k, a in calls if k == "hikaye"]
    # ornek film 6 sahneden kisa: pilot sekans-oner'i atlar (PILOT_SEKANS_MIN_SAHNE), yerine uyari yazar
    hat = [x for x in SENARYO_HATTI if x[1] != "sekans-oner"]
    beklenen = [*ONCE_SENARYO_HATTI[:1], ("hikaye", "onayla"), ("hikaye", "sahneler"), *hat]
    assert imzalar[: len(beklenen)] == beklenen
    # sureklilik yalniz senaryo gecisleri arasinda bir kez (baglanti kayitsiz oge bulmadigi surece)
    assert sum(1 for i in imzalar if i[1] == "sureklilik") == 1


def test_hikaye_lining_gercek_cikti_uretir(tmp_path):
    film = tmp_path / "lin-film"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "02_senaryo" / "senaryo.json").write_text(
        json.dumps({"sahneler": [{"id": "s01", "no": 1, "baslik": "Acilis", "olay": "Kahraman kapiyi acar. Odaya girer."}]}),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"film": "lin-film", "shots": []}), encoding="utf-8")
    sinema_py = SCRIPTS_DIR / "sinema.py"
    r = subprocess.run([sys.executable, str(sinema_py), "hikaye", "lining", str(film), "--yaz", "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    veri = json.loads(r.stdout)
    assert veri["film"] == "lin-film"
    assert len(veri["sahneler"]) == 1
    assert veri["toplam_beat"] >= 1
    kayit = json.loads((film / "03_previz" / "coverage_map.json").read_text(encoding="utf-8"))
    assert kayit["toplam_beat"] == veri["toplam_beat"]


def test_k_lining_dogrudan_lining_modulunu_cagirir(tmp_path, monkeypatch):
    import _lining
    import hikaye

    cagrilar = []
    monkeypatch.setattr(_lining, "lining_yaz", lambda f: (cagrilar.append(("yaz", f)) or (Path(f), {"sahneler": []})))
    monkeypatch.setattr(_lining, "lining_hesapla", lambda f: (cagrilar.append(("hesapla", f)) or {"sahneler": []}))
    assert not hasattr(hikaye, "getattr_shim")
    ns = type("A", (), {"film": str(tmp_path), "yaz": True, "json": True})()
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda x: Path(x))
    hikaye.k_lining(ns)
    ns2 = type("A", (), {"film": str(tmp_path), "yaz": False, "json": True})()
    hikaye.k_lining(ns2)
    assert [c[0] for c in cagrilar] == ["yaz", "hesapla"]
