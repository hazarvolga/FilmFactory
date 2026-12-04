"""Tests for chunked streaming video uploads (413 protection) and POST /takes/{take}/watched."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.editors import mark_take_watched
from gui.backend.routes import shoot as shoot_route
from gui.backend.routes import take_split as split_route

client = TestClient(app)


def _setup_film(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, slug: str = "stream-film") -> Path:
    film = tmp_path / slug
    (film / "03_previz").mkdir(parents=True)
    (film / "04_cekim" / "takes").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sc01_sh01", "purpose": "test", "priority": "HERO"}]}),
        encoding="utf-8",
    )
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    return film


def _stub_durum_and_probe(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _fake_run_capture(sub: str, args: list[str], timeout: float = 15.0):
        return 0, "", ""

    monkeypatch.setattr(shoot_route.runner, "run_capture", _fake_run_capture)
    monkeypatch.setattr(shoot_route, "_probe_video_meta", lambda _p: (1920, 1080, 120, 5.0))


def _chunked_bytes(data: bytes, chunk_size: int = 128) -> Iterator[bytes]:
    for i in range(0, len(data), chunk_size):
        yield data[i : i + chunk_size]


def test_upload_take_streams_in_chunks_and_leaves_no_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    _stub_durum_and_probe(monkeypatch)
    payload = b"\x00\x00\x00\x18ftypmp42" + b"ABCD" * 250  # 1012 bytes

    r = client.post(
        "/api/projects/stream-film/dailies/upload-take",
        params={"shot_id": "sc01_sh01", "source": "higgsfield"},
        content=_chunked_bytes(payload, chunk_size=100),
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    dest = film / body["rel_path"]
    assert dest.is_file()
    assert dest.read_bytes() == payload

    takes_dir = film / "04_cekim" / "takes"
    assert list(takes_dir.glob("*.tmp")) == []


def test_upload_take_oversized_chunked_returns_413_and_cleans_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    _stub_durum_and_probe(monkeypatch)
    monkeypatch.setattr(shoot_route, "_MAX_TAKE_UPLOAD", 512)

    # Generator sends chunked transfer without Content-Length so mid-stream limit is exercised
    r = client.post(
        "/api/projects/stream-film/dailies/upload-take",
        params={"shot_id": "sc01_sh01", "source": "kling"},
        content=_chunked_bytes(b"\x01" * 1024, chunk_size=200),
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r.status_code == 413

    takes_dir = film / "04_cekim" / "takes"
    assert list(takes_dir.iterdir()) == []


def test_upload_take_oversized_content_length_returns_413_and_cleans_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    _stub_durum_and_probe(monkeypatch)
    monkeypatch.setattr(shoot_route, "_MAX_TAKE_UPLOAD", 512)

    r = client.post(
        "/api/projects/stream-film/dailies/upload-take",
        params={"shot_id": "sc01_sh01", "source": "kling"},
        content=b"\x02" * 600,
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r.status_code == 413
    takes_dir = film / "04_cekim" / "takes"
    assert list(takes_dir.iterdir()) == []


def test_upload_take_too_small_returns_422_and_cleans_tmp(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    _stub_durum_and_probe(monkeypatch)

    r = client.post(
        "/api/projects/stream-film/dailies/upload-take",
        params={"shot_id": "sc01_sh01"},
        content=_chunked_bytes(b"tiny", chunk_size=2),
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r.status_code == 422
    takes_dir = film / "04_cekim" / "takes"
    assert list(takes_dir.iterdir()) == []


def test_split_take_streams_and_enforces_413_without_temp_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    monkeypatch.setattr(split_route, "_MAX_TAKE_UPLOAD", 512)

    called: list[str] = []

    async def _fake_split(sub: str, args: list[str], timeout: float = 120.0):
        called.append(sub)
        out_dir = Path(args[args.index("-o") + 1])
        (out_dir / "parca_01.mp4").write_bytes(b"\x00" * 256)
        (out_dir / "parcalar.json").write_text(
            json.dumps({
                "kaynak": "kaynak.mp4",
                "parcalar": [{"sira": 1, "bas": 0.0, "son": 4.0, "sure": 4.0, "dosya": "parca_01.mp4"}],
            }),
            encoding="utf-8",
        )
        return 0, "{}", ""

    monkeypatch.setattr(split_route.runner, "run_capture", _fake_split)

    # 1. Oversized chunked payload -> 413, no staging folder or temp files left, kare not called
    r_big = client.post(
        "/api/projects/stream-film/dailies/split-take",
        content=_chunked_bytes(b"\x03" * 800, chunk_size=150),
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r_big.status_code == 413
    assert called == []
    staging = film / "04_cekim" / "harici_bolme"
    assert not staging.exists() or list(staging.rglob("*")) == []

    # 2. Valid chunked payload -> 200, kaynak.mp4 matches payload, no .tmp left
    payload = b"XYZ!" * 100  # 400 bytes <= 512
    r_ok = client.post(
        "/api/projects/stream-film/dailies/split-take",
        content=_chunked_bytes(payload, chunk_size=80),
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r_ok.status_code == 200
    parti = r_ok.json()["parti"]["parti"]
    batch_dir = staging / parti
    assert (batch_dir / "kaynak.mp4").read_bytes() == payload
    assert list(batch_dir.glob("*.tmp")) == []


def test_mark_take_watched_updates_take_log_atomically(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    csv_path = film / "04_cekim" / "take-log.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["take", "shot", "katman", "karar", "izlendi"])
        writer.writeheader()
        writer.writerow({"take": "sc01_sh01__taslak__s42", "shot": "sc01_sh01", "katman": "taslak", "karar": "YEDEK", "izlendi": ""})
        writer.writerow({"take": "sc01_sh01__taslak__s99", "shot": "sc01_sh01", "katman": "taslak", "karar": "SECILDI", "izlendi": ""})

    r = client.post("/api/projects/stream-film/takes/sc01_sh01__taslak__s42/watched")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["take"] == "sc01_sh01__taslak__s42"
    assert body["izlendi"] == "evet"

    assert (film / "04_cekim" / "take-log.csv.bak").is_file()
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = {row["take"]: row for row in csv.DictReader(f)}
    assert rows["sc01_sh01__taslak__s42"]["izlendi"] == "evet"
    assert rows["sc01_sh01__taslak__s99"]["izlendi"] == ""


def test_mark_take_watched_adds_izlendi_column_for_legacy_csv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    csv_path = film / "04_cekim" / "take-log.csv"
    csv_path.write_text("take,shot,katman,karar\nsc01_sh01__orta__s7,sc01_sh01,orta,SECILDI\n", encoding="utf-8")

    r = client.post("/api/projects/stream-film/takes/sc01_sh01__orta__s7/watched")
    assert r.status_code == 200
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["take"] == "sc01_sh01__orta__s7"
    assert rows[0]["izlendi"] == "evet"


@pytest.mark.parametrize("bad_take", ["..bad", "bad..take", "foo%5cbar", ".hidden"])
def test_mark_take_watched_rejects_unsafe_take_via_http(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_take: str
) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    csv_path = film / "04_cekim" / "take-log.csv"
    csv_path.write_text("take,shot,katman,karar,izlendi\nsc01_sh01__s1,sc01_sh01,taslak,YEDEK,\n", encoding="utf-8")

    r = client.post(f"/api/projects/stream-film/takes/{bad_take}/watched")
    assert r.status_code == 400
    assert "evet" not in csv_path.read_text(encoding="utf-8")


@pytest.mark.parametrize("bad_take", ["../secret", "a/b", "a\\b", "..", ""])
def test_mark_take_watched_rejects_path_traversal_directly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bad_take: str
) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    csv_path = film / "04_cekim" / "take-log.csv"
    csv_path.write_text("take,shot,katman,karar,izlendi\nsc01_sh01__s1,sc01_sh01,taslak,YEDEK,\n", encoding="utf-8")

    with pytest.raises(HTTPException) as exc_info:
        mark_take_watched("stream-film", bad_take)
    assert exc_info.value.status_code == 400
    assert "evet" not in csv_path.read_text(encoding="utf-8")


def test_mark_take_watched_missing_take_or_log_returns_404(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    film = _setup_film(tmp_path, monkeypatch)
    assert client.post("/api/projects/stream-film/takes/sc01_sh01__s1/watched").status_code == 404

    csv_path = film / "04_cekim" / "take-log.csv"
    csv_path.write_text("take,shot,katman,karar,izlendi\nsc01_sh01__s1,sc01_sh01,taslak,YEDEK,\n", encoding="utf-8")
    assert client.post("/api/projects/stream-film/takes/olmayan_take/watched").status_code == 404
