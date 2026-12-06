"""_sosyal_merkez: sahte MCP sunucusuyla (gercek uygulama asla cagrilmaz)."""
import json
import os
import stat
import sys
import time
from pathlib import Path

import pytest

import _sosyal_merkez as sm

FAKE = Path(__file__).parent / "fake_sosyal_merkez_mcp.py"


@pytest.fixture()
def sahte(tmp_path, monkeypatch):
    sh = tmp_path / "sahte-mcp"
    sh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}"\n')
    sh.chmod(sh.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv(sm.IKILI_ENV, str(sh))
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "log.jsonl"))
    monkeypatch.setenv("FAKE_PID", str(tmp_path / "pid"))
    return tmp_path


def log(tmp):
    p = tmp / "log.jsonl"
    return [json.loads(s) for s in p.read_text().splitlines()] if p.exists() else []


def film_yap(tmp, *, master=True, lisans="- Kritik lisans engeli gorulmedi.\n", ai=None, brief=True):
    f = tmp / "film"
    (f / "08_teslim" / "masters").mkdir(parents=True)
    (f / "02_senaryo").mkdir()
    (f / "00_brief").mkdir()
    if master:
        (f / "08_teslim" / "masters" / "film.mp4").write_bytes(b"x")
    if lisans is not None:
        (f / "08_teslim" / "LICENSE_REPORT.md").write_text("# Rapor\n" + lisans)
    senaryo = {} if ai is None else {"dramaturji_ayar": ai}
    (f / "02_senaryo" / "senaryo.json").write_text(json.dumps(senaryo))
    if brief:
        (f / "00_brief" / "brief.md").write_text("# Brief: Yedi Saniye\n\n- Amaç (bu film): Bir kanca testi\n")
    return f


AI_TEMIZ = {"ai_kullanimi": True, "ai_etiket_onay": True, "telif_onay": True}


# ---------------------------------------------------------------- allowlist
@pytest.mark.parametrize("ad", ["publish_post", "approve_post", "reply_to_comment", "update_draft", "cancel_scheduled", "generate_content"])
def test_izinsiz_arac_surec_baslamadan_reddedilir(sahte, ad):
    with pytest.raises(sm.SosyalMerkezHata) as e:
        sm._cagir(ad, {})
    assert e.value.kod == "izinsiz"
    assert log(sahte) == []                      # surec hic acilmadi


def test_izinli_kume_tam_uc_arac():
    assert sm.IZINLI_ARACLAR == {"get_status", "list_accounts", "create_draft"}


def test_oturum_ici_ikinci_kilit(sahte):
    with sm._Oturum() as o, pytest.raises(sm.SosyalMerkezHata):
        o.arac("publish_post", {})
    assert all(c["ad"] != "publish_post" for c in log(sahte))


# ---------------------------------------------------------------- hesaplar, durum, ajan atfi
def test_hesaplar_ve_ajan_atfi(sahte):
    assert sm.hesaplar() == [{"id": 3, "platform": "youtube", "ad": "Kanal"}]
    assert {c["ajan"] for c in log(sahte)} == {"filmfactory"}


def test_durum_kurulu(sahte):
    assert sm.durum() == {"kurulu": True, "surum": "9.9.9"}


def test_uygulama_yok_acik_hata(monkeypatch, tmp_path):
    monkeypatch.setenv(sm.IKILI_ENV, str(tmp_path / "yok"))
    with pytest.raises(sm.SosyalMerkezHata) as e:
        sm.hesaplar()
    assert e.value.kod == "kurulu_degil" and "Sosyal Merkez" in str(e.value)
    d = sm.durum()
    assert d["kurulu"] is False and d["hata"]


def test_arac_hatasi_aciklanir(sahte, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "arac_hata")
    with pytest.raises(sm.SosyalMerkezHata) as e:
        sm.hesaplar()
    assert e.value.kod == "arac_hatasi" and "account:7" in str(e.value)


def _zaman_asimi_icin_hazir_oturum(monkeypatch, pid_dosya: Path):
    """initialize el sikismasini yuk altinda yaristan kurtarir; tools/call tam hedef zaman asimiyla sinanir.

    Sahte MCP sunucusu FAKE_PID dosyasini stdin dongusune girmeden once atomik yazar;
    dolayisiyla initialize yaniti dondugunde PID dosyasinin hazir oldugu olay tabanli garantilenir.
    """
    orig_enter = sm._Oturum.__enter__
    iz = {"baslangic": None, "pid": None}

    def _hazir_enter(self):
        hedef = self.zaman_asimi
        self.zaman_asimi = max(hedef, 10.0)
        try:
            oturum = orig_enter(self)
        finally:
            self.zaman_asimi = hedef
        assert pid_dosya.is_file() and pid_dosya.read_text(encoding="utf-8").strip().isdigit()
        iz["pid"] = oturum.proc.pid
        iz["baslangic"] = time.monotonic()
        return oturum

    monkeypatch.setattr(sm._Oturum, "__enter__", _hazir_enter)
    return iz


def _surec_temizlendi_mi(pid: int) -> None:
    for _ in range(30):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    pytest.fail("sahte surec temizlenmedi")


def test_zaman_asimi_ve_surec_kalmaz(sahte, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "hang")
    pid_dosya = sahte / "pid"
    iz = _zaman_asimi_icin_hazir_oturum(monkeypatch, pid_dosya)
    with pytest.raises(sm.SosyalMerkezHata) as e:
        sm._cagir("list_accounts", {}, zaman_asimi=0.6)
    assert iz["baslangic"] is not None, "sahte surec initialize asamasini tamamlamadi"
    assert e.value.kod == "zaman_asimi" and time.monotonic() - iz["baslangic"] < 6
    pid = int(pid_dosya.read_text(encoding="utf-8").strip())
    assert pid == iz["pid"]
    _surec_temizlendi_mi(pid)


def test_zaman_asimi_yavas_baslangicta_pid_yarisina_girmez(sahte, monkeypatch):
    """Yuk altinda alt surec 0,6 sn'den yavas baslasa bile initialize senkronu PID dosyasini garantiler."""
    yavas = sahte / "yavas-sahte-mcp"
    yavas.write_text(f'#!/bin/sh\nsleep 0.75\nexec "{sys.executable}" "{FAKE}"\n', encoding="utf-8")
    yavas.chmod(yavas.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv(sm.IKILI_ENV, str(yavas))
    monkeypatch.setenv("FAKE_MODE", "hang")
    pid_dosya = sahte / "pid"
    iz = _zaman_asimi_icin_hazir_oturum(monkeypatch, pid_dosya)
    with pytest.raises(sm.SosyalMerkezHata) as e:
        sm._cagir("list_accounts", {}, zaman_asimi=0.6)
    assert iz["baslangic"] is not None
    assert e.value.kod == "zaman_asimi" and time.monotonic() - iz["baslangic"] < 6
    pid = int(pid_dosya.read_text(encoding="utf-8").strip())
    assert pid == iz["pid"]
    _surec_temizlendi_mi(pid)


def test_normal_cagri_sonrasi_surec_kalmaz(sahte):
    sm.hesaplar()
    pid = int((sahte / "pid").read_text())
    for _ in range(30):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    pytest.fail("surec calisiyor")


# ---------------------------------------------------------------- on kosullar
def test_on_kosullar_temiz(tmp_path):
    assert sm.on_kosullar(film_yap(tmp_path, ai=AI_TEMIZ)) == []


def test_on_kosul_master_yok(tmp_path):
    assert any("master" in b for b in sm.on_kosullar(film_yap(tmp_path, master=False, ai=AI_TEMIZ)))


def test_on_kosul_lisans_yok_ve_kritik(tmp_path):
    assert any("LICENSE_REPORT" in b for b in sm.on_kosullar(film_yap(tmp_path, lisans=None, ai=AI_TEMIZ)))
    f = tmp_path / "b"
    f.mkdir()
    k = film_yap(f, lisans="- KRITIK: h3_lisans_kabul true degil.\n", ai=AI_TEMIZ)
    assert any("KRITIK" in b for b in sm.on_kosullar(k))


def test_on_kosul_ai_beyani(tmp_path):
    assert any("AI_BEYAN_YOK" in b for b in sm.on_kosullar(film_yap(tmp_path)))
    a = tmp_path / "a"
    a.mkdir()
    eksik = film_yap(a, ai={"ai_kullanimi": True})
    kodlar = " ".join(sm.on_kosullar(eksik))
    assert "AI_ETIKET_ONAYSIZ" in kodlar and "AI_TELIF_ONAYSIZ" in kodlar
    b = tmp_path / "b"
    b.mkdir()
    assert sm.on_kosullar(film_yap(b, ai={"ai_kullanimi": False})) == []


def test_on_kosul_yol_gecisi_ve_kind(tmp_path):
    f = film_yap(tmp_path, ai=AI_TEMIZ)
    (tmp_path / "dis.mp4").write_bytes(b"x")
    assert any("disina" in b for b in sm.on_kosullar(f, "video", "../dis.mp4"))
    assert any("disina" in b for b in sm.on_kosullar(f, "video", str(tmp_path / "dis.mp4")))
    assert any("Gecersiz tur" in b for b in sm.on_kosullar(f, "story", "08_teslim/masters/film.mp4"))
    assert sm.on_kosullar(f, "video", "08_teslim/masters/film.mp4") == []


def test_dikey_kind_icin_dikey_medya(tmp_path, monkeypatch):
    f = film_yap(tmp_path, ai=AI_TEMIZ)
    monkeypatch.setattr(sm, "_boyut", lambda p: (1920, 1080))
    assert any("dikey" in b for b in sm.on_kosullar(f, "reel", "08_teslim/masters/film.mp4"))
    monkeypatch.setattr(sm, "_boyut", lambda p: (1080, 1920))
    assert sm.on_kosullar(f, "reel", "08_teslim/masters/film.mp4") == []
    monkeypatch.setattr(sm, "_boyut", lambda p: None)
    assert any("dogrulanamadi" in b for b in sm.on_kosullar(f, "short", "08_teslim/masters/film.mp4"))


# ---------------------------------------------------------------- govde
def test_varsayilan_govde(tmp_path):
    f = film_yap(tmp_path, ai=AI_TEMIZ)
    g = sm.varsayilan_govde(f)
    assert g.startswith("Yedi Saniye") and "Bir kanca testi" in g and "yapay zeka" in g
    a = tmp_path / "a"
    a.mkdir()
    assert "yapay zeka" not in sm.varsayilan_govde(film_yap(a, ai={"ai_kullanimi": False}))


# ---------------------------------------------------------------- taslak
def test_taslak_varsayilan_dry_run(sahte, tmp_path):
    f = film_yap(tmp_path, ai=AI_TEMIZ)
    r = sm.taslak(f, 3, "video", "Merhaba", "08_teslim/masters/film.mp4")
    assert r["dry_run"] is True
    c = [x for x in log(sahte) if x["ad"] == "create_draft"]
    assert len(c) == 1 and c[0]["args"]["dry_run"] is True
    assert c[0]["args"]["media_paths"] == [str((f / "08_teslim/masters/film.mp4").resolve())]


def test_gercek_taslak_onay_ister(sahte, tmp_path):
    f = film_yap(tmp_path, ai=AI_TEMIZ)
    with pytest.raises(sm.SosyalMerkezHata) as e:
        sm.taslak(f, 3, "video", "x", "08_teslim/masters/film.mp4", dry_run=False)
    assert e.value.kod == "izinsiz" and log(sahte) == []


def test_gercek_taslak_on_kosul_ister(sahte, tmp_path):
    f = film_yap(tmp_path)                                  # AI beyani yok
    with pytest.raises(sm.SosyalMerkezHata):
        sm.taslak(f, 3, "video", "x", "08_teslim/masters/film.mp4", dry_run=False, onay=True)
    assert log(sahte) == []


def test_gercek_taslak_basarili(sahte, tmp_path):
    f = film_yap(tmp_path, ai=AI_TEMIZ)
    r = sm.taslak(f, 3, "video", "x", "08_teslim/masters/film.mp4", "2026-12-01T18:00:00+03:00", dry_run=False, onay=True)
    assert r["id"] == 41
    a = [x for x in log(sahte) if x["ad"] == "create_draft"][0]["args"]
    assert a["dry_run"] is False and a["scheduled_at"].startswith("2026-12-01")


@pytest.mark.parametrize("kw", [dict(kind="story"), dict(govde=""), dict(hesap=True), dict(medya="../x.mp4"), dict(zaman="yarin")])
def test_taslak_gecersiz_girdi(sahte, tmp_path, kw):
    f = film_yap(tmp_path, ai=AI_TEMIZ)
    with pytest.raises(sm.SosyalMerkezHata) as e:
        sm.taslak(f, kw.get("hesap", 3), kw.get("kind", "video"), kw.get("govde", "g"), kw.get("medya", "08_teslim/masters/film.mp4"), kw.get("zaman"))
    assert e.value.kod == "gecersiz" and log(sahte) == []


# ---------------------------------------------------------------- CLI
def _cli(args):
    import subprocess
    return subprocess.run([sys.executable, str(Path(sm.__file__).parent / "sinema.py"), "sosyal", *args], capture_output=True, text=True, env=os.environ.copy())


def test_cli_hesaplar_ve_gercek_onaysiz(sahte, tmp_path):
    assert json.loads(_cli(["hesaplar"]).stdout)["hesaplar"][0]["id"] == 3
    f = film_yap(tmp_path, ai=AI_TEMIZ)
    d = _cli(["taslak", str(f), "--hesap", "3"])
    assert d.returncode == 0 and json.loads(d.stdout)["dry_run"] is True
    n = len(log(sahte))
    g = _cli(["taslak", str(f), "--hesap", "3", "--gercek"])
    assert g.returncode == 2 and len(log(sahte)) == n
    ok = _cli(["taslak", str(f), "--hesap", "3", "--gercek", "--onay"])
    assert ok.returncode == 0 and json.loads(ok.stdout)["taslak"]["id"] == 41
