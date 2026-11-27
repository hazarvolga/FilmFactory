"""Tests for rough_cuts discovery in GET /master and rough-cut acceptance in upscale/export/qc."""
import os
import shutil
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import master as master_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
ROUGH_DIR = ROOT / ORDER_FILM / "05_kurgu" / "rough"


def test_master_discovers_rough_cuts_and_accepts_them_for_upscale_export_qc(monkeypatch):
    if ROUGH_DIR.exists():
        shutil.rmtree(ROUGH_DIR)
    ROUGH_DIR.mkdir(parents=True, exist_ok=True)
    v1 = ROUGH_DIR / f"{ORDER_FILM}_rough_v1.mp4"
    v2 = ROUGH_DIR / f"{ORDER_FILM}_rough_v2.mp4"
    v1.write_bytes(b"0" * 2048)
    v2.write_bytes(b"1" * 4096)
    os.utime(v1, (1_700_000_000, 1_700_000_000))
    os.utime(v2, (1_700_000_100, 1_700_000_100))

    try:
        r = client.get(f"{BASE}/master")
        assert r.status_code == 200
        body = r.json()
        assert len(body["rough_cuts"]) == 2
        assert body["rough_cuts"][0]["name"] == v2.name
        assert body["rough_cuts"][0]["rel_path"] == f"05_kurgu/rough/{v2.name}"
        assert isinstance(body["rough_cuts"][0]["size_mb"], float)

        fake_job = JobRecord(
            job_id="mst123456",
            subcommand="bitir",
            command_label="Master",
            argv=["bitir"],
            is_gpu=False,
            slug=ORDER_FILM,
        )
        mock_start = AsyncMock(return_value=fake_job)
        monkeypatch.setattr(master_route.runner, "start_job", mock_start)

        # Upscale accepts 05_kurgu/rough/...mp4 with 1920x1080 size
        r_up = client.post(
            f"{BASE}/master/upscale",
            json={
                "in_rel_path": f"05_kurgu/rough/{v2.name}",
                "out_rel_path": f"08_teslim/masters/{ORDER_FILM}_1080p_optical_LOOK0.mp4",
                "size": "1920x1080",
                "engine": "optical",
                "codec": "hevc10",
            },
        )
        assert r_up.status_code == 200
        up_args = mock_start.call_args.args[1]
        assert "--size" in up_args and "1920x1080" in up_args

        # Export accepts 05_kurgu/rough/...mp4
        r_exp = client.post(
            f"{BASE}/master/export",
            json={
                "in_rel_path": f"05_kurgu/rough/{v2.name}",
                "out_rel_path": f"08_teslim/export/{ORDER_FILM}_youtube_1080.mp4",
                "preset": "youtube_1080",
            },
        )
        assert r_exp.status_code == 200
        assert mock_start.call_args.args[0] == "bitir"

        # QC accepts 05_kurgu/rough/...mp4
        mock_cap = AsyncMock(return_value=(0, "QC OK -14.0 LUFS", ""))
        monkeypatch.setattr(master_route.runner, "run_capture", mock_cap)
        r_qc = client.post(
            f"{BASE}/master/qc",
            json={"rel_path": f"05_kurgu/rough/{v2.name}", "target_lufs": -14.0},
        )
        assert r_qc.status_code == 200
        assert r_qc.json()["ok"] is True
    finally:
        shutil.rmtree(ROUGH_DIR, ignore_errors=True)
