"""B-10: bos (ya da yalniz ayirac iceren) bolge listesi kayitli gosterim bolgesini silemez."""
import json
from pathlib import Path

import pytest
from fastapi import HTTPException

from gui.backend import guards
from gui.backend.editors.brief import save_brief


def _film(tmp_path: Path, monkeypatch, territory=None) -> Path:
    film = tmp_path / "bolge_film"
    (film / "00_brief").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    sl = {"film": "bolge_film", "fps": 24, "aspect": "16:9", "shots": []}
    if territory is not None:
        sl["territory"] = territory
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    return film


def _bolge(film: Path):
    return json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8")).get("territory")


@pytest.mark.parametrize("bos", [[], [" ", ","]])
def test_bos_liste_kayitli_bolgeyi_silmez(tmp_path, monkeypatch, bos):
    film = _film(tmp_path, monkeypatch, ["TR", "DE"])
    with pytest.raises(HTTPException) as hata:
        save_brief("bolge_film", "# Brief\n", bos, False)
    assert hata.value.status_code == 422
    assert "Gösterim bölgesi" in hata.value.detail
    assert _bolge(film) == ["TR", "DE"]


def test_bolgesi_hic_olmayan_filmde_bos_liste_kabul_edilir(tmp_path, monkeypatch):
    """Otomatik doldurma ve lisans kaydi bolgesi henuz yazilmamis filmde de calisir; silinecek bolge yok."""
    film = _film(tmp_path, monkeypatch)
    assert save_brief("bolge_film", "# Brief\n", [], False)["ok"] is True
    assert _bolge(film) == []


def test_dolu_liste_yazilir(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch, ["TR"])
    save_brief("bolge_film", "# Brief\n", ["tr", "az"], False)
    assert _bolge(film) == ["TR", "AZ"]
