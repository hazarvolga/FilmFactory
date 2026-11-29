"""POST /master/interp: kare akicilastirma `sinema.py bitir interp` uzerinden baslar, master kodlamasiyla."""
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import master as master_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}/master/interp"
FILM = (ROOT / ORDER_FILM).resolve()
KAYNAK_REL = "08_teslim/masters/kaynak_interp_test.mp4"


@pytest.fixture
def baslat(monkeypatch):
    (FILM / KAYNAK_REL).parent.mkdir(parents=True, exist_ok=True)
    (FILM / KAYNAK_REL).write_bytes(b"0" * 1024)
    job = JobRecord(job_id="int123456", subcommand="bitir", command_label="x", argv=["bitir"], is_gpu=True, slug=ORDER_FILM)
    mock = AsyncMock(return_value=job)
    monkeypatch.setattr(master_route.runner, "start_job", mock)
    yield mock
    (FILM / KAYNAK_REL).unlink(missing_ok=True)


def test_interp_komutu_master_kodlamasiyla_baslatir(baslat):
    r = client.post(BASE, json={"in_rel_path": KAYNAK_REL, "fps": 48})
    assert r.status_code == 200 and r.json()["job_id"] == "int123456"
    assert r.json()["out_rel_path"] == "08_teslim/masters/kaynak_interp_test_48fps.mp4"
    alt, argv = baslat.call_args.args[0], baslat.call_args.args[1]
    assert alt == "bitir" and argv[0] == "interp" and argv[1] == str(FILM / KAYNAK_REL)
    assert argv[argv.index("-o") + 1] == str(FILM / "08_teslim/masters/kaynak_interp_test_48fps.mp4")
    assert argv[argv.index("--fps") + 1] == "48" and argv[argv.index("--codec") + 1] == "hevc10"
    assert argv[argv.index("--engine") + 1] == "auto"
    assert baslat.call_args.kwargs["is_gpu"] is True


def test_interp_60_fps_ve_motor_secimi(baslat):
    r = client.post(BASE, json={"in_rel_path": KAYNAK_REL, "fps": 60, "engine": "ffmpeg", "codec": "prores"})
    assert r.status_code == 200 and r.json()["out_rel_path"].endswith("_60fps.mov")
    argv = baslat.call_args.args[1]
    assert argv[argv.index("--engine") + 1] == "ffmpeg" and argv[argv.index("--codec") + 1] == "prores"
    assert baslat.call_args.kwargs["is_gpu"] is False                 # ffmpeg yolu GPU kilidi almaz


@pytest.mark.parametrize("govde", [
    {"in_rel_path": KAYNAK_REL, "fps": 47},
    {"in_rel_path": KAYNAK_REL, "fps": 48, "engine": "sihir"},
    {"in_rel_path": KAYNAK_REL, "fps": 48, "codec": "av1"},
    {"in_rel_path": "../../etc/passwd", "fps": 48},
    {"in_rel_path": "08_teslim/masters/yok.mp4", "fps": 48},
])
def test_interp_gecersiz_istegi_reddeder(baslat, govde):
    assert client.post(BASE, json=govde).status_code in (400, 403, 404, 422)
    baslat.assert_not_called()


def test_interp_kendi_ciktisini_yeniden_akicilastirmaz(baslat):
    # _48fps.mp4 uzerine tekrar 48 fps: ayni dosyayi hem okuyup hem yazmak ciktiyi bozar.
    cikti = FILM / "08_teslim/masters/kaynak_interp_test_48fps.mp4"
    cikti.write_bytes(b"0" * 1024)
    try:
        r = client.post(BASE, json={"in_rel_path": "08_teslim/masters/kaynak_interp_test_48fps.mp4", "fps": 48})
        assert r.status_code == 400
        baslat.assert_not_called()
    finally:
        cikti.unlink(missing_ok=True)
