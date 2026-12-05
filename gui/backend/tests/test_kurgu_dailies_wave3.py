"""3. dalga (kurgu-dailies) arka uc TDD testleri: D-01, D-02, D-05."""

from __future__ import annotations

import csv
import fcntl
import hashlib
import json
import os
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import editors, guards
from gui.backend.app import app
from gui.backend.readers.production import read_edit_overview


def _make_project(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    slug: str = "kurgu-w3",
    *,
    fps: int = 24,
    shots: list[dict[str, Any]] | None = None,
) -> Path:
    filmler = tmp_path / "Filmler"
    film = filmler / slug
    (film / "03_previz").mkdir(parents=True)
    (film / "04_cekim" / "takes").mkdir(parents=True)
    (film / "05_kurgu").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "film": slug,
            "fps": fps,
            "aspect": "16:9",
            "shots": shots
            or [
                {"id": "sc01_sh01", "purpose": "Acilis", "duration_s": 3.0},
                {"id": "sc01_sh02", "purpose": "Yakin plan", "duration_s": 4.0},
                {"id": "sc01_sh03", "purpose": "Genis plan", "duration_s": 2.0},
                {"id": "sc01_sh04", "purpose": "Kapanis", "duration_s": 2.5},
            ],
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(guards, "FILMLER_DIR", filmler)
    return film


def _write_take_log(film: Path, rows: list[dict[str, str]], fieldnames: list[str] | None = None) -> Path:
    csv_path = film / "04_cekim" / "take-log.csv"
    cols = fieldnames or ["take", "shot", "katman", "kapi", "kare", "gurultu", "karar", "not"]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows(rows)
    return csv_path


def _make_real_mp4(dest: Path, *, frames: int = 36, fps: int = 24) -> None:
    env = os.environ.copy()
    if "/opt/homebrew/bin" not in env.get("PATH", ""):
        env["PATH"] = f"/opt/homebrew/bin:{env.get('PATH', '')}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c=black:s=64x64:r={fps}",
            "-frames:v",
            str(frames),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(dest),
        ],
        check=True,
        env=env,
        timeout=15,
    )


# ---------------------------------------------------------------- D-01: read_edit_overview secim/dosya durumu


def test_d01_read_edit_overview_clip_meta_secim_durumlari_ve_salt_okunur(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    film = _make_project(tmp_path, monkeypatch)
    # Diskteki take dosyalari
    (film / "04_cekim" / "takes" / "sc01_sh01__t1.mp4").write_bytes(b"mp4")
    (film / "04_cekim" / "takes" / "sc01_sh02__old.mp4").write_bytes(b"mp4")
    (film / "04_cekim" / "takes" / "sc01_sh02__new.mp4").write_bytes(b"mp4")
    (film / "04_cekim" / "takes" / "sc01_sh03__sel.mp4").write_bytes(b"mp4")
    (film / "04_cekim" / "takes" / "sc01_sh04__t1.mp4").write_bytes(b"mp4")

    _write_take_log(
        film,
        [
            {"take": "sc01_sh01__t1", "shot": "sc01_sh01", "katman": "kilit", "kapi": "GECTI", "kare": "96", "karar": "SECILDI"},
            {"take": "sc01_sh02__old", "shot": "sc01_sh02", "katman": "taslak", "kapi": "GECTI", "kare": "120", "karar": "YEDEK"},
            {"take": "sc01_sh02__new", "shot": "sc01_sh02", "katman": "kilit", "kapi": "GECTI", "kare": "64", "karar": "SECILDI"},
            {"take": "sc01_sh03__sel", "shot": "sc01_sh03", "katman": "kilit", "kapi": "GECTI", "kare": "48", "karar": "SECILDI"},
            {"take": "sc01_sh04__t1", "shot": "sc01_sh04", "katman": "taslak", "kapi": "GECTI", "kare": "60", "karar": "YEDEK"},
        ],
    )

    edit_path = film / "05_kurgu" / "edit.json"
    raw_edit = json.dumps(
        {
            "fps": 24,
            "klipler": [
                {"shot": "sc01_sh01", "take": "./04_cekim//takes/sc01_sh01__t1.mp4"},
                {"shot": "sc01_sh02", "take": "04_cekim/takes/sc01_sh02__old.mp4", "giris": 0, "cikis": 100},
                {"shot": "sc01_sh03", "take": "04_cekim/takes/sc01_sh03__silinmis.mp4"},
                {"shot": "sc01_sh04", "take": "04_cekim/takes/sc01_sh04__t1.mp4"},
            ],
            "ses": [],
        },
        indent=2,
    )
    edit_path.write_text(raw_edit, encoding="utf-8")

    overview = read_edit_overview("kurgu-w3")
    # edit.json kesinlikle otomatik degistirilmez
    assert edit_path.read_text(encoding="utf-8") == raw_edit

    meta = overview["clip_meta"]
    assert len(meta) == 4

    # 1) uyumlu (normalize edilmis yol eslesir) + mevcut alanlar korunur
    assert meta[0]["shot"] == "sc01_sh01"
    assert meta[0]["toplam_kare"] == 96
    assert meta[0]["notes_tr"] == "Acilis"
    assert meta[0]["dosya_var"] is True
    assert meta[0]["secili_take"] == "04_cekim/takes/sc01_sh01__t1.mp4"
    assert meta[0]["secili_dosya_var"] is True
    assert meta[0]["secili_toplam_kare"] == 96
    assert meta[0]["secim_durumu"] == "uyumlu"

    # 2) degisti: klibin take'i eski ama diskte var; yeni SECILDI farkli ve 64 kare
    assert meta[1]["dosya_var"] is True
    assert meta[1]["secili_take"] == "04_cekim/takes/sc01_sh02__new.mp4"
    assert meta[1]["secili_dosya_var"] is True
    assert meta[1]["secili_toplam_kare"] == 64
    assert meta[1]["secim_durumu"] == "degisti"

    # 3) dosya_yok: klibin take'i silinmis ama planin diskte SECILDI take'i var
    assert meta[2]["dosya_var"] is False
    assert meta[2]["secili_take"] == "04_cekim/takes/sc01_sh03__sel.mp4"
    assert meta[2]["secili_dosya_var"] is True
    assert meta[2]["secili_toplam_kare"] == 48
    assert meta[2]["secim_durumu"] == "dosya_yok"

    # 4) secim_yok: klibin take'i diskte var ama planin SECILDI take'i yok
    assert meta[3]["dosya_var"] is True
    assert meta[3]["secili_take"] is None
    assert meta[3]["secili_dosya_var"] is False
    assert meta[3]["secili_toplam_kare"] is None
    assert meta[3]["secim_durumu"] == "secim_yok"


def test_d01_guvenli_yol_bos_take_ve_eksik_secili_dosya(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    film = _make_project(tmp_path, monkeypatch)
    outside = tmp_path / "disari.mp4"
    outside.write_bytes(b"outside")
    escape_link = film / "04_cekim" / "takes" / "kacis.mp4"
    escape_link.symlink_to(outside)

    # sc01_sh02 icin SECILDI kaydi var ama dosyasi diskte yok -> secili_toplam_kare None olmali
    (film / "04_cekim" / "takes" / "sc01_sh02__cur.mp4").write_bytes(b"mp4")
    _write_take_log(
        film,
        [
            {"take": "sc01_sh02__kayip", "shot": "sc01_sh02", "katman": "kilit", "kapi": "GECTI", "kare": "120", "karar": "SECILDI"},
            {"take": "sc01_sh01__onizleme", "shot": "sc01_sh01", "katman": "blender", "kapi": "ONIZLEME", "kare": "50", "karar": "SECILDI"},
        ],
    )

    (film / "05_kurgu" / "edit.json").write_text(
        json.dumps({
            "fps": 24,
            "klipler": [
                {"shot": "sc01_sh01", "take": ""},
                {"shot": "sc01_sh01", "take": "../../disari.mp4"},
                {"shot": "sc01_sh01", "take": str(outside)},
                {"shot": "sc01_sh01", "take": "04_cekim/takes/kacis.mp4"},
                {"shot": "sc01_sh02", "take": "04_cekim/takes/sc01_sh02__cur.mp4"},
                {"shot": "sc01_sh02", "take": "04_cekim/takes/sc01_sh02__kayip.mp4"},
            ],
            "ses": [],
        }),
        encoding="utf-8",
    )

    meta = read_edit_overview("kurgu-w3")["clip_meta"]
    for idx in range(4):
        assert meta[idx]["dosya_var"] is False
        assert meta[idx]["secim_durumu"] == "dosya_yok"
        assert meta[idx]["secili_take"] is None  # ONIZLEME secim sayilmaz
        assert meta[idx]["secili_dosya_var"] is False
        assert meta[idx]["secili_toplam_kare"] is None

    # Klibin dosyasi var ama Dailies SECILDI dosyasi diskten silinmis -> secili_dosya_var=False
    assert meta[4]["dosya_var"] is True
    assert meta[4]["secili_take"] == "04_cekim/takes/sc01_sh02__kayip.mp4"
    assert meta[4]["secili_dosya_var"] is False
    assert meta[4]["secili_toplam_kare"] is None
    assert meta[4]["secim_durumu"] == "degisti"

    # Klibin dosyasi ile SECILDI take ayni silinmis dosya -> ikisi de diskte yok
    assert meta[5]["dosya_var"] is False
    assert meta[5]["secili_take"] == "04_cekim/takes/sc01_sh02__kayip.mp4"
    assert meta[5]["secili_dosya_var"] is False
    assert meta[5]["secili_toplam_kare"] is None
    assert meta[5]["secim_durumu"] == "dosya_yok"


def test_d01_secili_toplam_kare_ffprobe_gercek_video(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    film = _make_project(tmp_path, monkeypatch, fps=24)
    cur_mp4 = film / "04_cekim" / "takes" / "sc01_sh01__old.mp4"
    sel_mp4 = film / "04_cekim" / "takes" / "sc01_sh01__real.mp4"
    _make_real_mp4(cur_mp4, frames=72, fps=24)
    _make_real_mp4(sel_mp4, frames=36, fps=24)

    # take-log.csv'de 'kare' sutunu yok -> ffprobe ile gercek kare sayisi (36) okunmali
    _write_take_log(
        film,
        [{"take": "sc01_sh01__real", "shot": "sc01_sh01", "katman": "kilit", "kapi": "GECTI", "karar": "SECILDI"}],
        fieldnames=["take", "shot", "katman", "kapi", "karar"],
    )
    (film / "05_kurgu" / "edit.json").write_text(
        json.dumps({"fps": 24, "klipler": [{"shot": "sc01_sh01", "take": "04_cekim/takes/sc01_sh01__old.mp4"}], "ses": []}),
        encoding="utf-8",
    )

    r = TestClient(app).get("/api/projects/kurgu-w3/edit")
    assert r.status_code == 200
    c0 = r.json()["clip_meta"][0]
    assert c0["dosya_var"] is True
    assert c0["toplam_kare"] == 72
    assert c0["secili_take"] == "04_cekim/takes/sc01_sh01__real.mp4"
    assert c0["secili_toplam_kare"] == 36
    assert c0["secim_durumu"] == "degisti"


# ---------------------------------------------------------------- D-02: recommend_dailies_takes RED karar & kilit


def test_d02_recommend_elenen_karar_red_take_secmez(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    film = _make_project(tmp_path, monkeypatch)
    csv_path = _write_take_log(
        film,
        [
            {"take": "sc01_sh01__kilit__s1", "shot": "sc01_sh01", "katman": "kilit", "kapi": "GECTI", "gurultu": "2", "karar": "RED"},
            {"take": "sc01_sh01__taslak__s2", "shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "gurultu": "8", "karar": ""},
            {"take": "sc01_sh02__kilit__s1", "shot": "sc01_sh02", "katman": "kilit", "kapi": "GECTI", "gurultu": "1", "karar": " red "},
            {"take": "sc01_sh03__kilit__s1", "shot": "sc01_sh03", "katman": "kilit", "kapi": "RED", "gurultu": "1", "karar": ""},
            {"take": "sc01_sh04__taslak__s1", "shot": "sc01_sh04", "katman": "taslak", "kapi": "GECTI", "gurultu": "5", "karar": "SECILDI"},
            {"take": "sc01_sh04__kilit__s2", "shot": "sc01_sh04", "katman": "kilit", "kapi": "GECTI", "gurultu": "1", "karar": "RED"},
        ],
    )

    res = editors.recommend_dailies_takes("kurgu-w3", force=False)
    assert res["selected"] == {"sc01_sh01": "sc01_sh01__taslak__s2"}
    assert "sc01_sh02" not in res["selected"]
    assert "sc01_sh03" not in res["selected"]

    # force=True ile de elenen (karar=RED) kilit take secilmez
    res_force = editors.recommend_dailies_takes("kurgu-w3", force=True)
    assert res_force["selected"]["sc01_sh01"] == "sc01_sh01__taslak__s2"
    assert res_force["selected"]["sc01_sh04"] == "sc01_sh04__taslak__s1"
    assert "sc01_sh02" not in res_force["selected"]
    assert "sc01_sh03" not in res_force["selected"]

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        by_take = {r["take"]: r["karar"] for r in csv.DictReader(f)}
    assert by_take["sc01_sh01__kilit__s1"] == "RED"
    assert by_take["sc01_sh01__taslak__s2"] == "SECILDI"
    assert by_take["sc01_sh02__kilit__s1"].strip().upper() == "RED"
    assert by_take["sc01_sh04__kilit__s2"] == "RED"
    assert by_take["sc01_sh04__taslak__s1"] == "SECILDI"


def test_d02_recommend_take_log_kilidi_altinda_okur_ve_yazar(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    film = _make_project(tmp_path, monkeypatch)
    csv_path = _write_take_log(
        film,
        [
            {"take": "sc01_sh01__kilit__s1", "shot": "sc01_sh01", "katman": "kilit", "kapi": "GECTI", "gurultu": "2", "karar": ""},
            {"take": "sc01_sh01__taslak__s2", "shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "gurultu": "5", "karar": ""},
        ],
    )
    lock_path = csv_path.with_name(f"{csv_path.name}.lock")
    result_box: dict[str, Any] = {}
    started = threading.Event()
    finished = threading.Event()

    def _worker() -> None:
        started.set()
        result_box["res"] = editors.recommend_dailies_takes("kurgu-w3", force=False)
        finished.set()

    with lock_path.open("a+", encoding="utf-8") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        t = threading.Thread(target=_worker)
        t.start()
        assert started.wait(timeout=2.0)
        time.sleep(0.08)
        # Kilit tutulurken recommend henuz tamamlanmamis olmali (okuma kilit icinde)
        assert not finished.is_set()
        # Kilit altinda kilit take'i RED olarak isaretle, sonra kilidi birak
        _write_take_log(
            film,
            [
                {"take": "sc01_sh01__kilit__s1", "shot": "sc01_sh01", "katman": "kilit", "kapi": "GECTI", "gurultu": "2", "karar": "RED"},
                {"take": "sc01_sh01__taslak__s2", "shot": "sc01_sh01", "katman": "taslak", "kapi": "GECTI", "gurultu": "5", "karar": ""},
            ],
        )
        fcntl.flock(lf.fileno(), fcntl.LOCK_UN)

    t.join(timeout=5.0)
    assert finished.is_set()
    # Kilit acildiktan sonra guncel CSV okundugu icin RED edilen kilit degil taslak secilir
    assert result_box["res"]["selected"] == {"sc01_sh01": "sc01_sh01__taslak__s2"}
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        by_take = {r["take"]: r["karar"] for r in csv.DictReader(f)}
    assert by_take["sc01_sh01__kilit__s1"] == "RED"
    assert by_take["sc01_sh01__taslak__s2"] == "SECILDI"


# ---------------------------------------------------------------- D-05: edit.json surum, 409 ve kilitleme


def test_d05_edit_version_ve_optimistic_locking_put_edit(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    film = _make_project(tmp_path, monkeypatch)
    edit_path = film / "05_kurgu" / "edit.json"
    client = TestClient(app)

    # 1) Dosya yokken surum 'empty'
    r0 = client.get("/api/projects/kurgu-w3/edit")
    assert r0.status_code == 200
    assert r0.json()["version"] == "empty"

    # 2) Dosya yokken yanlis expected_version -> 409, dosya olusmaz
    r_bad_empty = client.put(
        "/api/projects/kurgu-w3/edit",
        json={"klipler": [{"shot": "sc01_sh01"}], "expected_version": "0123456789abcdef"},
    )
    assert r_bad_empty.status_code == 409
    assert r_bad_empty.json()["detail"] == "Kurgu baska yerde degisti; yeniden yukleyin."
    assert not edit_path.exists()

    # 3) expected_version='empty' ile ilk kayit basarili; edit.json icine version anahtari YAZILMAZ
    r1 = client.put(
        "/api/projects/kurgu-w3/edit",
        json={"klipler": [{"shot": "sc01_sh01", "giris": 0, "cikis": 48}], "expected_version": "empty"},
    )
    assert r1.status_code == 200, r1.text
    v1 = r1.json()["edit"]["version"]
    assert v1 == hashlib.sha256(edit_path.read_bytes()).hexdigest()[:16]
    disk1 = json.loads(edit_path.read_text(encoding="utf-8"))
    assert "version" not in disk1
    assert "expected_version" not in disk1

    # 4) Guncel surumle ikinci kayit basarili ve yeni surum doner
    r2 = client.put(
        "/api/projects/kurgu-w3/edit",
        json={"klipler": [{"shot": "sc01_sh01", "giris": 4, "cikis": 40}], "expected_version": v1},
    )
    assert r2.status_code == 200, r2.text
    v2 = r2.json()["edit"]["version"]
    assert v2 != v1
    assert v2 == hashlib.sha256(edit_path.read_bytes()).hexdigest()[:16]

    # 5) Bayat v1 ile tekrar yazma -> 409, dosya v2'de kalir
    r_stale = client.put(
        "/api/projects/kurgu-w3/edit",
        json={"klipler": [{"shot": "sc01_sh02"}], "expected_version": v1},
    )
    assert r_stale.status_code == 409
    assert r_stale.json()["detail"] == "Kurgu baska yerde degisti; yeniden yukleyin."
    assert hashlib.sha256(edit_path.read_bytes()).hexdigest()[:16] == v2

    # 6) expected_version gonderilmezse (eski istemci uyumlulugu) kayit gecer
    r_legacy = client.put(
        "/api/projects/kurgu-w3/edit",
        json={"klipler": [{"shot": "sc01_sh02", "giris": 0, "cikis": 24}]},
    )
    assert r_legacy.status_code == 200
    assert r_legacy.json()["edit"]["version"] == hashlib.sha256(edit_path.read_bytes()).hexdigest()[:16]


def test_d05_bozuk_edit_json_409_ve_uzerine_yazilmaz(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    film = _make_project(tmp_path, monkeypatch)
    edit_path = film / "05_kurgu" / "edit.json"
    client = TestClient(app)

    corrupt = "{bozuk json"
    edit_path.write_text(corrupt, encoding="utf-8")
    corrupt_ver = hashlib.sha256(corrupt.encode("utf-8")).hexdigest()[:16]

    for payload in (
        {"klipler": [{"shot": "sc01_sh01"}]},
        {"klipler": [{"shot": "sc01_sh01"}], "expected_version": corrupt_ver},
    ):
        r = client.put("/api/projects/kurgu-w3/edit", json=payload)
        assert r.status_code == 409
        assert r.json()["detail"] == "Kurgu dosyasi bozuk; uzerine yazilmadi. Dosyayi kontrol edip yeniden yukleyin."
        assert edit_path.read_text(encoding="utf-8") == corrupt

    # Gecerli JSON ama dict degilse (orn. []) yine bozuk sayilir ve ezilmez
    edit_path.write_text("[]", encoding="utf-8")
    r_arr = client.put("/api/projects/kurgu-w3/edit", json={"klipler": []})
    assert r_arr.status_code == 409
    assert r_arr.json()["detail"] == "Kurgu dosyasi bozuk; uzerine yazilmadi. Dosyayi kontrol edip yeniden yukleyin."
    assert edit_path.read_text(encoding="utf-8") == "[]"


def test_d05_save_edit_ve_sync_selected_edit_kilidi_altinda_calisir(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    film = _make_project(tmp_path, monkeypatch)
    edit_path = film / "05_kurgu" / "edit.json"
    lock_path = edit_path.with_name(f"{edit_path.name}.lock")
    _write_take_log(
        film,
        [{"take": "sc01_sh01__t1", "shot": "sc01_sh01", "katman": "kilit", "kapi": "GECTI", "karar": "SECILDI"}],
    )

    # A) save_edit: kilit tutulurken bekler, kilit altinda degisen dosyayi gorup 409 doner
    edit_path.write_text(json.dumps({"fps": 24, "klipler": [], "ses": []}), encoding="utf-8")
    v1 = hashlib.sha256(edit_path.read_bytes()).hexdigest()[:16]
    client = TestClient(app)

    put_res: dict[str, Any] = {}
    started = threading.Event()
    finished = threading.Event()

    def _put_worker() -> None:
        started.set()
        put_res["resp"] = client.put(
            "/api/projects/kurgu-w3/edit",
            json={"klipler": [{"shot": "sc01_sh01"}], "expected_version": v1},
        )
        finished.set()

    with lock_path.open("a+", encoding="utf-8") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        t = threading.Thread(target=_put_worker)
        t.start()
        assert started.wait(timeout=2.0)
        time.sleep(0.08)
        assert not finished.is_set()
        edit_path.write_text(json.dumps({"fps": 24, "klipler": [{"shot": "sc01_sh02"}], "ses": []}), encoding="utf-8")
        fcntl.flock(lf.fileno(), fcntl.LOCK_UN)

    t.join(timeout=5.0)
    assert finished.is_set()
    assert put_res["resp"].status_code == 409
    assert json.loads(edit_path.read_text(encoding="utf-8"))["klipler"] == [{"shot": "sc01_sh02"}]

    # B) sync_edit_clips_from_selected: okuma+yazma kilit altinda (force=False yarisi kazanmaz, force=True deadlock yapmaz)
    edit_path.write_text(json.dumps({"fps": 24, "klipler": [], "ses": []}), encoding="utf-8")
    sync_box: dict[str, Any] = {}
    s_started = threading.Event()
    s_finished = threading.Event()

    def _sync_worker() -> None:
        s_started.set()
        sync_box["res"] = editors.sync_edit_clips_from_selected("kurgu-w3", force=False)
        s_finished.set()

    with lock_path.open("a+", encoding="utf-8") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        t2 = threading.Thread(target=_sync_worker)
        t2.start()
        assert s_started.wait(timeout=2.0)
        time.sleep(0.08)
        assert not s_finished.is_set()
        manual = [{"shot": "sc01_sh02", "take": "04_cekim/takes/manual.mp4"}]
        edit_path.write_text(json.dumps({"fps": 24, "klipler": manual, "ses": []}), encoding="utf-8")
        fcntl.flock(lf.fileno(), fcntl.LOCK_UN)

    t2.join(timeout=5.0)
    assert s_finished.is_set()
    assert sync_box["res"]["synced"] is False
    assert json.loads(edit_path.read_text(encoding="utf-8"))["klipler"] == manual

    # force=True ayni kilit altinda deadlock olmadan atomik yazar ve .bak olusturur
    forced = editors.sync_edit_clips_from_selected("kurgu-w3", force=True)
    assert forced["synced"] is True
    assert forced["clip_count"] == 1
    assert edit_path.with_name("edit.json.bak").exists()
    assert json.loads(edit_path.read_text(encoding="utf-8"))["klipler"] == [
        {"shot": "sc01_sh01", "take": "04_cekim/takes/sc01_sh01__t1.mp4"}
    ]


# ---------------------------------------------------------------- E-03: _find_best_project_audio sayisal mix-v* sirasi


def test_e03_find_best_project_audio_mix_surumu_sayisal_siralar(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    film = _make_project(tmp_path, monkeypatch)
    mix_dir = film / "06_ses" / "mix"
    mix_dir.mkdir(parents=True)
    for ad in ("mix-v1.wav", "mix-v2.wav", "mix-v9.wav", "mix-v10.wav"):
        (mix_dir / ad).write_bytes(b"RIFF")

    assert editors._find_best_project_audio(film) == "06_ses/mix/mix-v10.wav"

    (mix_dir / "mix-vson.wav").write_bytes(b"RIFF")
    assert editors._find_best_project_audio(film) == "06_ses/mix/mix-v10.wav"

    # sync_edit_clips_from_selected de ayni sayisal en yeni miks surumunu secer
    res = editors.sync_edit_clips_from_selected("kurgu-w3", force=True)
    assert res["synced"] is True
    ed = json.loads((film / "05_kurgu" / "edit.json").read_text(encoding="utf-8"))
    assert ed["ses"][0]["dosya"] == "06_ses/mix/mix-v10.wav"


# ---------------------------------------------------------------- D-05 ek: sync_edit_clips_from_selected bozuk edit.json 409


@pytest.mark.parametrize("bozuk_icerik", ["{bozuk json", "[]", "null", '"metin"'])
def test_d05_sync_edit_clips_bozuk_edit_json_409_ve_ezmez(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    bozuk_icerik: str,
) -> None:
    film = _make_project(tmp_path, monkeypatch)
    _write_take_log(
        film,
        [{"take": "sc01_sh01__t1", "shot": "sc01_sh01", "katman": "kilit", "kapi": "GECTI", "karar": "SECILDI"}],
    )
    edit_path = film / "05_kurgu" / "edit.json"
    edit_path.write_text(bozuk_icerik, encoding="utf-8")
    beklenen = "Kurgu dosyasi bozuk; uzerine yazilmadi. Dosyayi kontrol edip yeniden yukleyin."

    for force in (False, True):
        with pytest.raises(HTTPException) as exc_info:
            editors.sync_edit_clips_from_selected("kurgu-w3", force=force)
        assert exc_info.value.status_code == 409
        assert exc_info.value.detail == beklenen
        assert edit_path.read_text(encoding="utf-8") == bozuk_icerik

    client = TestClient(app)
    r_sync = client.post("/api/projects/kurgu-w3/edit/sync-selected")
    assert r_sync.status_code == 409
    assert r_sync.json()["detail"] == beklenen
    assert edit_path.read_text(encoding="utf-8") == bozuk_icerik

    r_rough = client.post("/api/projects/kurgu-w3/edit/rough", json={"render_yok": True})
    assert r_rough.status_code == 409
    assert r_rough.json()["detail"] == beklenen
    assert edit_path.read_text(encoding="utf-8") == bozuk_icerik




