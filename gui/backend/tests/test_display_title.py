"""Proje listesinde ayni baslikli filmler (kopyalar) slug ile ayirt edilir."""
from gui.backend import readers


def test_duplicate_titles_get_slug_suffix_unique_titles_stay_plain():
    projects = [
        {"slug": "a", "title": "Film A"},
        {"slug": "b", "title": "BIMMetraj"},
        {"slug": "b-v02", "title": "BIMMetraj"},
    ]
    sonuc = readers._with_display_titles(projects)
    assert [p["display_title"] for p in sonuc] == ["Film A", "BIMMetraj (b)", "BIMMetraj (b-v02)"]
    assert projects[0].get("display_title") is None  # girdi degismez
