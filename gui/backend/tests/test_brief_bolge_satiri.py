"""Brief kaydi: secilen gosterim bolgesi brief.md'deki bos 'Gosterim bolgesi' satirina da yazilir (zorunlu alan uyarisi kalmaz)."""

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.editors.brief import bolge_satirini_doldur
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
FILM = ROOT / ORDER_FILM
BRIEF = FILM / "00_brief" / "brief.md"
SHOTLIST = FILM / "03_previz" / "shotlist.json"
SABLON_SATIRI = "- **Gösterim bölgesi (ülkeler, ISO kodu):** (aynısını `03_previz/shotlist.json → territory`'ye yaz)"


@pytest.fixture
def yedekle():
    eski_brief = BRIEF.read_text(encoding="utf-8") if BRIEF.exists() else None
    eski_sl = SHOTLIST.read_text(encoding="utf-8")
    yield
    SHOTLIST.write_text(eski_sl, encoding="utf-8")
    if eski_brief is None:
        BRIEF.unlink(missing_ok=True)
    else:
        BRIEF.write_text(eski_brief, encoding="utf-8")


def test_sablon_satiri_bolgeyle_dolar():
    metin = f"# Brief\n\n- Süre hedefi: 10 sn\n{SABLON_SATIRI}\n- Ton / duygu:\n"
    sonuc = bolge_satirini_doldur(metin, ["TR", "DE"])
    assert "- **Gösterim bölgesi (ülkeler, ISO kodu):** TR, DE\n" in sonuc
    assert "- Süre hedefi: 10 sn\n" in sonuc
    assert sonuc.endswith("- Ton / duygu:\n")


def test_bos_satir_dolar():
    assert bolge_satirini_doldur("- Gösterim bölgesi:\n", ["TR"]) == "- Gösterim bölgesi: TR\n"


def test_dolu_satira_dokunulmaz():
    metin = "- **Gösterim bölgesi (ülkeler, ISO kodu):** Türkiye ve Almanya\n"
    assert bolge_satirini_doldur(metin, ["TR"]) == metin


def test_bolge_bossa_ya_da_satir_yoksa_metin_degismez():
    assert bolge_satirini_doldur(f"{SABLON_SATIRI}\n", []) == f"{SABLON_SATIRI}\n"
    assert bolge_satirini_doldur("- Süre hedefi: 10 sn\n", ["TR"]) == "- Süre hedefi: 10 sn\n"


def test_brief_kaydi_bolge_satirini_doldurur(yedekle):
    r = client.put(f"/api/projects/{ORDER_FILM}/brief",
                   json={"brief_md": f"# Brief\n{SABLON_SATIRI}\n", "territory": ["TR"], "h3_lisans_kabul": False})
    assert r.status_code == 200
    assert "- **Gösterim bölgesi (ülkeler, ISO kodu):** TR\n" in BRIEF.read_text(encoding="utf-8")
