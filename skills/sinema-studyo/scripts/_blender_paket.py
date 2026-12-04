"""Blender paketi ana makine tarafi: plan, job.json (surum 1), headless calistirma ve `@@JSON@@` ayristirma.

  qa        qa_check (+ scene_audit, + review_shots Workbench gorseli); .blend kaydi yok, rapor 03_previz/blender/qa/
  atmosfer  scene_mood (LOOK=0 kilidi) -> <shot>.atmosfer.blend ya da mekan/<id>.atmosfer.blend
  hava      precipitation (+ surface_weather, + lightning) ya da --kaldir -> <shot>.hava.blend
  turntable turntable (rig studio, 360 kare) + 4 aci PNG (on, uc_ceyrek, profil, arka); agir GPU isi, --onay ister

Kaynak .blend hic ezilmez: cikti her zaman girdiden farkli yoldur, var olan cikti once <ad>.bak.blend olur.
Upstream `--save` / CLI hic kullanilmaz; Blender ici tek giris `_blender_paket_ic.py`.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

import _blender_paket_hedef as hd
import _blender_paket_kurallar as kur
import _ortak

SCRIPTS = Path(__file__).resolve().parent
DAGITICI = SCRIPTS / "_blender_paket_ic.py"
VENDOR_DIR = SCRIPTS.parent / "vendor" / "blender-skills"
JOB_SURUM = 1
ISARET = "@@JSON@@"
ASGARI_SURUM = (5, 2)
HAFIF_BOS_RAM_GB = 8.0  # gui/backend/guards.py LIGHT_MIN_FREE_GB ile ayni (H3 disi GPU isi)
JOB_REL = "04_cekim/blender/_paket"
QA_REL = "03_previz/blender/qa"
ZAMAN_ASIMI_S = _ortak.zaman_asimi_oku("BLENDER_ZAMAN_ASIMI_S", 3600)
SN_KARE = {"workbench": 0.5, "eevee": 0.8}   # 1080p'ye gore kaba sure (sn/kare)
ACILIS_SN = 20                                 # Blender acilisi + glb ice aktarma
ISLEMLER = ("qa", "atmosfer", "hava", "turntable")
_ORTAK = {"sadece_plan"}
SECENEKLER = {
    "qa": {"plan", "mekan", "grup", "ad", "profil", "gorsel", "audit"} | _ORTAK,
    "atmosfer": {"plan", "mekan", "zaman", "bulut", "gorus_m", "yon", "uzerine_yaz", "renk_yaz"} | _ORTAK,
    "hava": {"plan", "tur", "siddet", "islaklik", "birikinti", "kar_kati", "simsek", "max_parcacik", "tohum", "kaldir",
             "girdi", "uzerine_yaz"} | _ORTAK,
    "turntable": {"grup", "ad", "motor", "boyut", "fon", "onay"} | _ORTAK,
}


def film_ici(film, yol) -> Path:
    return hd.film_ici(film, yol)


def surum_ayristir(metin: str | None) -> tuple[int, int] | None:
    m = re.search(r"(\d+)\.(\d+)", str(metin or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


def surum_uygun(metin: str | None) -> bool:
    surum = surum_ayristir(metin)
    return surum is not None and surum >= ASGARI_SURUM


def turntable_tahmin_dk(motor: str, kare_sayisi: int, boyut: tuple[int, int]) -> int:
    sn = SN_KARE[motor] * kare_sayisi * boyut[0] * boyut[1] / (1920 * 1080) + ACILIS_SN
    return max(1, math.ceil(sn / 60))


def _adim(betik: str, kw: dict) -> dict:
    return {"betik": betik, "kw": kur.kw_dogrula(betik, kw)}


def _qa(film: Path, s: dict) -> dict:
    etiket, girdi, tur = hd.qa_hedefi(film, s.get("plan"), s.get("mekan"), s.get("grup"), s.get("ad"))
    profil = hd.secim(s.get("profil") or "render", "profil", kur.QA_PROFILLERI)
    rapor = hd.film_ici(film, f"{QA_REL}/{etiket}.qa.json")
    adimlar = [_adim("qa_check", {"profile": profil})]
    if s.get("audit"):
        adimlar.append(_adim("scene_audit", {}))
    if s.get("gorsel"):
        out = hd.film_ici(film, f"{QA_REL}/{etiket}_review_solid.png")
        adimlar.append(_adim("review_shots", {"out": str(out), "mode": "solid", "res": 512}))
    return {"etiket": etiket, "girdi": girdi, "girdi_tur": tur, "cikti": None, "rapor": rapor, "adimlar": adimlar,
            "beklenen": [], "tahmin_dk": 1}


def _atmosfer(film: Path, s: dict) -> dict:
    etiket, girdi, cikti, sahne = hd.atmosfer_hedefi(film, s.get("plan"), s.get("mekan"))
    zaman = hd.secim(s.get("zaman"), "zaman", kur.ZAMANLAR)
    bulut = hd.oran(s.get("bulut", 0.0), "bulut")
    kw: dict[str, Any] = {"time": zaman, "overcast": bulut}
    if s.get("gorus_m") is not None:
        kw["fog_visibility"] = hd.oran(s["gorus_m"], "gorus_m", 1.0, 100000.0)
    if s.get("yon") is not None:
        kw["heading"] = hd.oran(s["yon"], "yon", 0.0, 360.0)
    return {"etiket": etiket, "girdi": girdi, "girdi_tur": "blend", "cikti": cikti, "adimlar": [_adim("scene_mood", kw)],
            "beklenen": ["ENV_Mood", "ENV_World"], "tahmin_dk": 1, "sahne": sahne, "zaman": zaman, "bulut": bulut,
            "renk_onerisi": kur.renk_onerisi(zaman, bulut), "renk_yaz": s.get("renk_yaz", True) is not False}


def _hava(film: Path, s: dict) -> dict:
    sid = hd.plan_kimlik(s.get("plan"))
    kaldir = bool(s.get("kaldir"))
    girdi, cikti = hd.hava_girdisi(film, sid, s.get("girdi"), kaldir)
    if kaldir:
        adimlar, beklenen = [_adim("surface_weather", {"remove": True})], []
    else:
        tur = kur.HAVA_TURLERI[hd.secim(s.get("tur"), "tur", tuple(kur.HAVA_TURLERI))]
        tohum = hd.tamsayi(s.get("tohum", 0), "tohum", 0, hd.TOHUM_UST)
        adimlar = [_adim("precipitation", {
            "type": tur, "intensity": hd.secim(s.get("siddet") or "moderate", "siddet", kur.SIDDETLER), "seed": tohum,
            "max_count": hd.tamsayi(s.get("max_parcacik", hd.MAX_PARCACIK_VARSAYILAN), "max_parcacik", 1,
                                    hd.MAX_PARCACIK_UST)})]
        yuzey = {k: hd.oran(s.get(a, 0.0), a) for a, k in (("islaklik", "wetness"), ("birikinti", "puddles"),
                                                           ("kar_kati", "snow"))}
        if any(yuzey.values()):
            adimlar.append(_adim("surface_weather", {k: v for k, v in yuzey.items() if v}))
        simsek = hd.tamsayi(s.get("simsek", 0), "simsek", 0, 10)
        beklenen = ["ENV_Weather", f"ENV_Weather_{tur.capitalize()}"]
        if simsek:
            adimlar.append(_adim("lightning", {"flashes": simsek, "seed": tohum}))
            beklenen.append("ENV_Storm_Flash")
    return {"etiket": sid, "girdi": girdi, "girdi_tur": "blend", "cikti": cikti, "adimlar": adimlar,
            "beklenen": beklenen, "tahmin_dk": 1}


def _turntable(film: Path, s: dict) -> dict:
    etiket, glb, cikti, klasor = hd.turntable_hedefi(film, s.get("grup"), s.get("ad"))
    motor = hd.secim(s.get("motor") or "workbench", "motor", hd.MOTORLAR)
    w, h = hd.boyut(s.get("boyut") or "768x768")
    acilar = kur.TURNTABLE_ACILARI
    tahmin = turntable_tahmin_dk(motor, len(acilar), (w, h))
    if not s.get("onay") and not s.get("sadece_plan"):
        raise ValueError(f"Agir GPU isi: onay gerekli. Tahmini sure ~{tahmin} dk ({len(acilar)} kare, {motor}, {w}x{h}). "
                         "Onaylarsaniz --onay ile tekrar calistirin.")
    render = {"motor": motor, "kareler": [1 + aci for _, aci in acilar], "klasor": str(klasor),
              "adlar": [ad for ad, _ in acilar], "boyut": [w, h]}
    kw = {"frames": 360, "backdrop": bool(s.get("fon"))}
    return {"etiket": etiket, "girdi": glb, "girdi_tur": "glb", "cikti": cikti, "adimlar": [_adim("turntable", kw)],
            "beklenen": ["LD_Lookdev"], "tahmin_dk": tahmin, "render": render, "otomatik_uzerine": True}


KURUCULAR: dict[str, Callable[[Path, dict], dict]] = {"qa": _qa, "atmosfer": _atmosfer, "hava": _hava,
                                                      "turntable": _turntable}


def komut(blender: str, job_yol: Path | str, girdi_blend: Path | str | None) -> list[str]:
    return [blender, "--background", "--factory-startup", *([str(girdi_blend)] if girdi_blend else []),
            "--python-exit-code", "1", "--python", str(DAGITICI), "--", str(job_yol)]


def plan_kur(film, islem: str, **secenek) -> dict:
    """Plani kurar, hic yazmaz. Cikti girdiyle ayni ya da (uzerine_yaz olmadan) var ise ValueError."""
    film = Path(film).resolve()
    hd.secim(islem, "islem", ISLEMLER)
    hd.kur_secenekleri_kontrol(secenek, SECENEKLER[islem])
    p = KURUCULAR[islem](film, secenek)
    girdi, cikti = p["girdi"], p["cikti"]
    if cikti is not None:
        if cikti == girdi:
            raise ValueError(f"Cikti .blend girdi ile ayni olamaz: {hd.goreli(film, girdi)}")
        if cikti.exists() and not secenek.get("uzerine_yaz") and not p.get("otomatik_uzerine"):
            raise ValueError(f"Cikti zaten var: {hd.goreli(film, cikti)}. Ezmek icin --uzerine-yaz verin (once .bak alinir).")
    rapor = p.get("rapor") or hd.film_ici(film, f"{JOB_REL}/{islem}-{p['etiket']}.sonuc.json")
    job_yol = hd.film_ici(film, f"{JOB_REL}/{islem}-{p['etiket']}.job.json")
    job = {"surum": JOB_SURUM, "islem": islem, "girdi": str(girdi), "girdi_tur": p["girdi_tur"],
           "cikti_blend": str(cikti) if cikti else None, "vendor_dir": str(VENDOR_DIR), "adimlar": p["adimlar"],
           "render": p.get("render"), "rapor": str(rapor), "look0": True, "film": str(film)}
    from _blender_sahne_kur import blender_bul
    return {
        "ok": True, "islem": islem, "girdi": hd.goreli(film, girdi), "girdi_tur": p["girdi_tur"],
        "cikti_blend": hd.goreli(film, cikti), "rapor": hd.goreli(film, rapor), "job": hd.goreli(film, job_yol),
        "komut": komut(blender_bul() or "blender", job_yol, girdi if p["girdi_tur"] == "blend" else None),
        "adimlar": [{"betik": a["betik"], "kw": a["kw"]} for a in p["adimlar"]],
        "beklenen_koleksiyonlar": p["beklenen"], "tahmin_dk": p["tahmin_dk"], "sahne": p.get("sahne"),
        "zaman": p.get("zaman"), "bulut": p.get("bulut"), "renk_onerisi": p.get("renk_onerisi"),
        "renk_yaz": p.get("renk_yaz", False), "uzerine_yaz_gerekir": bool(cikti and cikti.exists()),
        "film": str(film), "job_veri": job,
    }


def json_ayikla(stdout: str, stderr: str) -> dict:
    """Son `@@JSON@@` satiri. Yoksa, bozuksa ya da ok false ise stderr kuyruguyla RuntimeError."""
    kuyruk = (stderr or "").strip()[-600:]
    satir = next((s.strip() for s in reversed((stdout or "").splitlines()) if s.strip().startswith(ISARET)), None)
    if satir is None:
        raise RuntimeError(f"Blender ciktisinda {ISARET} satiri yok. Son hata: {kuyruk or '(bos)'}")
    try:
        veri = json.loads(satir[len(ISARET):])
    except ValueError as e:
        raise RuntimeError(f"Blender {ISARET} satiri bozuk JSON: {e}") from e
    if not isinstance(veri, dict):
        raise RuntimeError(f"Blender {ISARET} satiri bozuk: nesne bekleniyordu.")
    if veri.get("ok") is not True:
        raise RuntimeError(f"Blender paket isi basarisiz: {veri.get('error') or 'bilinmeyen hata'}. {kuyruk}".strip())
    return veri


def _surum_sor(blender: str) -> str | None:
    try:
        r = subprocess.run([blender, "--version"], capture_output=True, text=True, timeout=30)
        return (r.stdout.strip().splitlines() or [""])[0] or None
    except (OSError, subprocess.SubprocessError):
        return None


def _mlx_bosalt() -> str | None:
    """En iyi caba; hata yutulmaz, uyari metni olarak doner."""
    try:
        import oto
        oto._mlx_bosalt()
    except Exception as exc:  # noqa: BLE001 - is durmaz, kullaniciya uyari gider
        return f"MLX modelleri boşaltılamadı ({type(exc).__name__}): {exc}"
    return None


def bellek_kapisi(bosalt=None, bos_ram=None) -> list[str]:
    """Turntable oncesi (CLI ve ajan yolu): MLX bosalt, sonra hafif RAM kurali (GUI guards LIGHT_MIN_FREE_GB ile ayni)."""
    uyarilar = [u for u in [(bosalt or _mlx_bosalt)()] if u]
    if bos_ram is None:
        import _kapi
        bos_ram = _kapi.bos_ram_gb
    bos = bos_ram()
    if bos is None:
        return [*uyarilar, "Boş RAM ölçülemedi; hafif bellek kuralı denetlenemedi."]
    if bos < HAFIF_BOS_RAM_GB:
        raise RuntimeError(f"Bellek ön kontrolü (hafif kural) başarısız: boş RAM {bos:.1f} GB, en az "
                           f"{HAFIF_BOS_RAM_GB:g} GB gerekir. 'RAM / Modelleri Boşalt' ile belleği boşaltıp yeniden deneyin.")
    return uyarilar


def calistir_plan(plan: dict, blender: str | None = None, calistir=None, surum: str | None = None,
                  bellek=None) -> dict:
    """job.json yazar, gerekirse .bak alir, Blender'i calistirir, sonucu ayristirir ve rapora yazar.
    Turntable'da once bellek kapisi (gercek calistirmada her zaman; sahte calistirmada `bellek` verilirse)."""
    film = Path(plan["film"])
    job = plan["job_veri"]
    girdi, cikti = Path(job["girdi"]), (Path(job["cikti_blend"]) if job["cikti_blend"] else None)
    assert cikti is None or cikti.resolve() != girdi.resolve(), "cikti girdiyle ayni olamaz"
    if calistir is None:
        from _blender_sahne_kur import blender_bul
        blender = blender or blender_bul()
        if not blender:
            raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
        surum = surum or _surum_sor(blender)
    if (calistir is None or surum is not None) and not surum_uygun(surum):
        raise ValueError(f"Blender {ASGARI_SURUM[0]}.{ASGARI_SURUM[1]}+ gerekli (bulunan {surum or 'bilinmiyor'}).")
    uyarilar = []
    if job["islem"] == "turntable" and (calistir is None or bellek is not None):
        uyarilar = (bellek or bellek_kapisi)()  # hic yazmadan once (M5)
    if cikti is not None and cikti.exists():
        shutil.copy2(cikti, cikti.with_suffix(".bak.blend"))
    job_yol = hd.film_ici(film, plan["job"])
    _ortak.json_yaz(job_yol, job)
    if job.get("render"):
        Path(job["render"]["klasor"]).mkdir(parents=True, exist_ok=True)
    if cikti is not None:
        cikti.parent.mkdir(parents=True, exist_ok=True)
    cmd = komut(blender or "blender", job_yol, girdi if job["girdi_tur"] == "blend" else None)
    if calistir is not None:
        rc, out, err = calistir(cmd, job)
    else:
        p = _ortak.sinirli_calistir(cmd, ZAMAN_ASIMI_S, f"Blender paket ({job['islem']})")
        rc, out, err = p.returncode, p.stdout, p.stderr
    sonuc = json_ayikla(out, err)
    if rc != 0:
        raise RuntimeError(f"Blender basarisiz (cikis {rc}): {(err or out)[-600:]}")
    if cikti is not None and not cikti.is_file():
        raise RuntimeError(f"Blender cikti .blend kaydedilmedi: {hd.goreli(film, cikti)}")
    gorseller = []
    if job.get("render"):
        gorseller = [Path(job["render"]["klasor"]) / f"{ad}.png" for ad in job["render"]["adlar"]]
        eksik = [p.name for p in gorseller if not p.is_file()]
        if eksik:
            raise RuntimeError(f"Turntable gorselleri uretilmedi: {eksik}")
    _ortak.json_yaz(hd.film_ici(film, plan["rapor"]), sonuc)
    return {"ok": True, "islem": job["islem"], "girdi": plan["girdi"], "cikti_blend": plan["cikti_blend"],
            "rapor": plan["rapor"], "job": plan["job"], "beklenen_koleksiyonlar": plan["beklenen_koleksiyonlar"],
            "gorseller": [hd.goreli(film, p) for p in gorseller], "sonuc": sonuc, "uyarilar": uyarilar}
