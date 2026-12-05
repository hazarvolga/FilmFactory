"""H3: Senaryo denetimleri (sure sapmasi >%25, kopya sahne >=%90, bos sure/mekan): baglanti ve durum ciktilarinda uyari."""
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import _senaryo_denetim as sd  # noqa: E402
import durum  # noqa: E402
import hikaye  # noqa: E402


def _film(tmp_path, sahneler, brief="- Süre hedefi: 1 dk\n"):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(f"# Brief\n\n{brief}", encoding="utf-8")
    (film / "00_brief" / "anlatim.md").write_text("Test anlatimi.", encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({"locations": {"sokak": {"description": "city street"}}}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    _senaryo.kaydet(film, {"sahneler": sahneler})
    return film


def _sahne(no, olay="Farkli olay.", sure_sn=15, mekan="sokak", detay=True):
    return {
        "id": f"s{no:02d}", "no": no, "baslik": f"Sahne {no}", "ozet": f"Ozet {no}",
        "olay": olay, "sure_sn": sure_sn, "mekan": mekan, "saat": "", "karakterler": [],
        "nesneler": [], "replik": [], "ses": {"ortam": "sehir", "muzik": "", "efekt": ""},
        "planlar": [], "detay": detay, "yeni_oneriler": [],
    }


def test_sure_sapmasi_yuzde_25_esigi():
    # %25 sinir icinde: 60 sn hedefe 75 sn (+%25) ve 45 sn (-%25) uyari vermez
    assert sd.sure_sapmasi_uyarisi([_sahne(1, sure_sn=40), _sahne(2, sure_sn=35)], 60.0) == []
    assert sd.sure_sapmasi_uyarisi([_sahne(1, sure_sn=25), _sahne(2, sure_sn=20)], 60.0) == []
    # +%25 ustu (365 sn / 60 sn) ve -%25 alti (40 sn / 60 sn) uyari verir
    ust = sd.sure_sapmasi_uyarisi([_sahne(1, sure_sn=200), _sahne(2, sure_sn=165)], 60.0)
    assert len(ust) == 1 and "365" in ust[0] and "60" in ust[0]
    alt = sd.sure_sapmasi_uyarisi([_sahne(1, sure_sn=20), _sahne(2, sure_sn=20)], 60.0)
    assert len(alt) == 1 and "40" in alt[0]


def test_kopya_sahne_birebir_ve_yuzde_90_benzerlik():
    metin = "Küçük köpek sokakta yalnızdır ve hayvansever çiftin arabasındaki köpekleri gözlemler."
    benzer = "Küçük köpek sokakta yalnızdır ve hayvansever çiftin arabasındaki köpekleri gözlemliyor."
    farkli = "Çift sosyal medyada paylaşım yaptıktan sonra mahallede yeni bir iz bulur."
    u = sd.kopya_sahne_uyarilari([
        _sahne(1, olay=metin),
        _sahne(2, olay=metin),
        _sahne(3, olay=benzer),
        _sahne(4, olay=farkli),
    ])
    assert any("kopya sahne" in x and "s01" in x and "s02" in x for x in u)
    assert any("kopya sahne" in x and "s01" in x and "s03" in x for x in u)
    assert not any("s04" in x for x in u)


def test_ayrintili_sahnede_bos_sure_veya_mekan_uyarisi():
    u = sd.bos_alan_uyarilari([
        _sahne(1, sure_sn=0, mekan="sokak", detay=True),
        _sahne(2, sure_sn=10, mekan="", detay=True),
        _sahne(3, sure_sn=0, mekan="", detay=False),   # detaysiz sahne uyari vermez
        _sahne(4, sure_sn=10, mekan="sokak", detay=True),
    ])
    assert any("s01" in x and "sure_sn" in x for x in u)
    assert any("s02" in x and "mekan" in x for x in u)
    assert not any("s03" in x for x in u)
    assert not any("s04" in x for x in u)


def test_baglanti_ve_durum_ciktilarinda_uyarilar_gorunur(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path, [
        _sahne(1, olay="Ayni uzun sahne olayi burada anlatiliyor.", sure_sn=120, mekan="sokak"),
        _sahne(2, olay="Ayni uzun sahne olayi burada anlatiliyor.", sure_sn=60, mekan=""),
    ])
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)

    hikaye.k_baglanti(argparse.Namespace(film="f", json=True))
    bag = json.loads(capsys.readouterr().out)
    uyarilar = bag["senaryo_uyarilari"]
    assert any("SURE_SAPMASI" in u for u in uyarilar)
    assert any("kopya sahne" in u for u in uyarilar)
    assert any("s02" in u and "mekan" in u for u in uyarilar)

    hikaye.k_durum(argparse.Namespace(film="f", json=True))
    dur = json.loads(capsys.readouterr().out)
    assert dur["senaryo"]["uyarilar"] == uyarilar

    _, _, lisans = durum.tara(film)
    assert lisans["senaryo_uyarilari"] == uyarilar
    assert lisans["hikaye"] == ""


def test_kaybolus_benzeri_senaryo_uyarilari_tmp_path_icinde(tmp_path):
    kaybolus = Path("/Users/hazarvolgaekiz/dev/shared/FilmFactory/Filmler/kaybolus")
    film = tmp_path / "kaybolus_kopya"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    if (kaybolus / "02_senaryo" / "senaryo.json").exists() and (kaybolus / "00_brief" / "brief.md").exists():
        shutil.copy2(kaybolus / "00_brief" / "brief.md", film / "00_brief" / "brief.md")
        shutil.copy2(kaybolus / "02_senaryo" / "senaryo.json", film / "02_senaryo" / "senaryo.json")
        shutil.copy2(kaybolus / "continuity.json", film / "continuity.json")
        shutil.copy2(kaybolus / "03_previz" / "shotlist.json", film / "03_previz" / "shotlist.json")
    else:
        (film / "00_brief" / "brief.md").write_text("# Brief\n- Süre hedefi: 1 dk\n", encoding="utf-8")
        olay_dup = "Küçük köpek sokak ortamında yalnızdır ve çift sahibini aramaya başlar."
        _senaryo.kaydet(film, {"sahneler": [
            _sahne(1, olay="Köpek sokakta tek başına.", sure_sn=185),
            _sahne(7, olay=olay_dup, sure_sn=120),
            _sahne(8, olay=olay_dup, sure_sn=60),
        ]})
        (film / "continuity.json").write_text("{}", encoding="utf-8")
        (film / "03_previz" / "shotlist.json").write_text('{"shots": []}', encoding="utf-8")
    bag = _senaryo.baglanti(film)
    assert any("SURE_SAPMASI" in u for u in bag["senaryo_uyarilari"])
    assert any("kopya sahne" in u and "s07" in u and "s08" in u for u in bag["senaryo_uyarilari"])
