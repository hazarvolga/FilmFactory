#!/usr/bin/env python3
"""CX-7 fail-closed gercek render on-kontrol ve JUnit ozet dogrulama betigi.

Self-hosted macOS runner uzerinde gercek Blender ve Chrome/kod_render testleri
baslamadan once tum araclari, asgari surumleri ve pinli `capture.mjs` SHA-256
ozetini dogrular. Eksik/eski arac veya hash uyusmazliginda sifir disi cikis verir;
JUnit ozetinde 0 gecen test (yalniz skip) durumunda da sifir disi cikis verir.
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

REPO_KOK = Path(__file__).resolve().parents[1]
VARSAYILAN_AYAR = REPO_KOK / "configs" / "render-dogrulama.json"
BLENDER_APP_GLOB = "/Applications/Blender*.app/Contents/MacOS/Blender"
CHROME_ADAYLARI = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
)
CHROME_PATH_ADLARI = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

CalistirFn = Callable[[list[str], float], tuple[int, str]]


def ayar_yukle(yol: Path = VARSAYILAN_AYAR) -> dict[str, Any]:
    """Pinli render dogrulama yapilandirmasini okur ve temel alanlari dogrular."""
    veri = json.loads(yol.read_text(encoding="utf-8"))
    if not isinstance(veri, dict):
        raise TypeError(f"Gecersiz render dogrulama ayari: {yol}")
    surum = veri.get("blender_asgari_surum")
    if not (
        isinstance(surum, list)
        and len(surum) >= 2
        and all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in surum[:2])
    ):
        raise ValueError("blender_asgari_surum en az [major, minor] tam sayi listesi olmali")
    node_ana = veri.get("node_asgari_ana")
    if not (isinstance(node_ana, int) and not isinstance(node_ana, bool) and node_ana >= 1):
        raise ValueError("node_asgari_ana pozitif tam sayi olmali")
    sha = str(veri.get("capture_mjs_sha256") or "").strip().lower()
    if not SHA256_RE.fullmatch(sha):
        raise ValueError("capture_mjs_sha256 64 haneli kucuk harf hex olmali")
    return {
        "blender_asgari_surum": [int(surum[0]), int(surum[1])],
        "node_asgari_ana": int(node_ana),
        "capture_mjs_sha256": sha,
    }


def surum_ayristir(metin: str | None) -> tuple[int, int] | None:
    """`Blender 5.2.0` gibi metinden (major, minor) surumu ayristirir."""
    m = re.search(r"(\d+)\.(\d+)", str(metin or ""))
    return (int(m.group(1)), int(m.group(2))) if m else None


def node_ana_surum_ayristir(metin: str | None) -> int | None:
    """`v22.14.0` gibi Node surum metninden ana surum numarasini dondurur."""
    m = re.search(r"v?(\d+)\.\d+", str(metin or ""))
    return int(m.group(1)) if m else None


def dosya_sha256(yol: Path) -> str:
    """Dosyanin SHA-256 hex ozetini akis halinde hesaplar."""
    h = hashlib.sha256()
    with yol.open("rb") as f:
        for parca in iter(lambda: f.read(65536), b""):
            h.update(parca)
    return h.hexdigest()


def blender_bul(env: Mapping[str, str] | None = None, app_glob: str = BLENDER_APP_GLOB) -> str | None:
    """Blender ikilisini bulur: BLENDER_PATH > PATH > macOS Applications."""
    ortam = os.environ if env is None else env
    env_yol = str(ortam.get("BLENDER_PATH") or "").strip()
    if env_yol:
        return env_yol if os.path.isfile(env_yol) and os.access(env_yol, os.X_OK) else None
    path_str = ortam.get("PATH")
    for ad in ("blender", "Blender"):
        yol = shutil.which(ad, path=path_str)
        if yol:
            return yol
    for yol in sorted(glob.glob(app_glob), reverse=True):
        if os.path.isfile(yol) and os.access(yol, os.X_OK):
            return yol
    return None


def chrome_bul(env: Mapping[str, str] | None = None) -> str | None:
    """Chrome/Chromium ikilisini bulur: SINEMA_CHROME > macOS Applications > PATH."""
    ortam = os.environ if env is None else env
    env_yol = str(ortam.get("SINEMA_CHROME") or "").strip()
    if env_yol:
        return env_yol if os.path.isfile(env_yol) and os.access(env_yol, os.X_OK) else None
    for aday in CHROME_ADAYLARI:
        if os.path.isfile(aday) and os.access(aday, os.X_OK):
            return aday
    path_str = ortam.get("PATH")
    for ad in CHROME_PATH_ADLARI:
        yol = shutil.which(ad, path=path_str)
        if yol:
            return yol
    return None


def node_bul(env: Mapping[str, str] | None = None) -> str | None:
    """Node ikilisini PATH uzerinde bulur."""
    ortam = os.environ if env is None else env
    return shutil.which("node", path=ortam.get("PATH"))


def capture_bul(env: Mapping[str, str] | None = None) -> Path | None:
    """`CINECODE_CAPTURE` ortam degiskeninden capture.mjs yolunu dondurur."""
    ortam = os.environ if env is None else env
    ham = str(ortam.get("CINECODE_CAPTURE") or "").strip()
    if not ham:
        return None
    yol = Path(ham).expanduser()
    return yol if yol.is_file() else None


def komut_calistir(cmd: list[str], zaman_asimi: float = 15.0) -> tuple[int, str]:
    """Arac surum komutunu guvenle calistirir; hata durumunda sifir disi doner."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=zaman_asimi, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return (-1, str(exc))
    cikti = (r.stdout or r.stderr or "").strip()
    return (r.returncode, cikti)


def on_kontrol(
    *,
    ayar_yolu: Path = VARSAYILAN_AYAR,
    env: Mapping[str, str] | None = None,
    repo_kok: Path = REPO_KOK,
    blender_yolu: str | None = None,
    chrome_yolu: str | None = None,
    node_yolu: str | None = None,
    calistir: CalistirFn = komut_calistir,
) -> dict[str, Any]:
    """Gercek render on kosullarini fail-closed denetler (eksik/eski/hash hatasi -> ok=False)."""
    ortam = os.environ if env is None else env
    ayar = ayar_yukle(ayar_yolu)
    asgari_blender = (ayar["blender_asgari_surum"][0], ayar["blender_asgari_surum"][1])
    asgari_node = ayar["node_asgari_ana"]
    beklenen_sha = ayar["capture_mjs_sha256"]

    hatalar: list[str] = []
    araclar: dict[str, Any] = {}

    b_yol = blender_bul(ortam) if blender_yolu is None else (blender_yolu or None)
    if not b_yol or not (os.path.isfile(b_yol) and os.access(b_yol, os.X_OK)):
        hatalar.append("Blender ikilisi bulunamadi (BLENDER_PATH/PATH).")
    else:
        araclar["blender"] = b_yol
        rc, cikti = calistir([b_yol, "--version"], 15.0)
        surum = surum_ayristir(cikti) if rc == 0 else None
        araclar["blender_surum"] = f"{surum[0]}.{surum[1]}" if surum else None
        if rc != 0 or surum is None:
            hatalar.append(f"Blender surumu okunamadi (rc={rc}): {cikti[:200]}")
        elif surum < asgari_blender:
            hatalar.append(
                f"Blender surumu eski: bulunan {surum[0]}.{surum[1]}, "
                f"gereken >= {asgari_blender[0]}.{asgari_blender[1]}."
            )

    c_yol = chrome_bul(ortam) if chrome_yolu is None else (chrome_yolu or None)
    if not c_yol or not (os.path.isfile(c_yol) and os.access(c_yol, os.X_OK)):
        hatalar.append("Chrome/Chromium ikilisi bulunamadi (SINEMA_CHROME/PATH).")
    else:
        araclar["chrome"] = c_yol
        rc, cikti = calistir([c_yol, "--version"], 15.0)
        araclar["chrome_surum"] = cikti.splitlines()[0] if rc == 0 and cikti else None
        if rc != 0:
            hatalar.append(f"Chrome/Chromium calistirilamadi (rc={rc}): {cikti[:200]}")

    n_yol = node_bul(ortam) if node_yolu is None else (node_yolu or None)
    if not n_yol or not (os.path.isfile(n_yol) and os.access(n_yol, os.X_OK)):
        hatalar.append("Node ikilisi bulunamadi (PATH).")
    else:
        araclar["node"] = n_yol
        rc, cikti = calistir([n_yol, "--version"], 15.0)
        ana = node_ana_surum_ayristir(cikti) if rc == 0 else None
        araclar["node_surum"] = cikti.splitlines()[0] if rc == 0 and cikti else None
        if rc != 0 or ana is None:
            hatalar.append(f"Node surumu okunamadi (rc={rc}): {cikti[:200]}")
        elif ana < asgari_node:
            hatalar.append(f"Node surumu eski: bulunan v{ana}, gereken >= {asgari_node}.")

    three_dir = repo_kok / "node_modules" / "three"
    araclar["three_dir"] = str(three_dir) if three_dir.is_dir() else None
    if not three_dir.is_dir():
        hatalar.append("node_modules/three bulunamadi (kokte `npm ci` gerekir).")

    cap_yol = capture_bul(ortam)
    if cap_yol is None:
        hatalar.append("CINECODE_CAPTURE tanimli degil veya gecerli bir capture.mjs dosyasini gostermiyor.")
    else:
        araclar["capture_mjs"] = str(cap_yol)
        gercek_sha = dosya_sha256(cap_yol)
        araclar["capture_sha256"] = gercek_sha
        if gercek_sha != beklenen_sha:
            hatalar.append(
                f"capture.mjs sha256 uyusmuyor: bulunan {gercek_sha}, pinli {beklenen_sha}."
            )

    return {
        "ok": len(hatalar) == 0,
        "hatalar": hatalar,
        "araclar": araclar,
        "ayar": ayar,
    }


def junit_ozet_dogrula(xml_yolu: Path, etiket: str = "render") -> dict[str, Any]:
    """Pytest JUnit XML ciktisini okur; >= 1 gecen test yoksa fail-closed hata doner."""
    if not xml_yolu.is_file():
        return {
            "ok": False,
            "etiket": etiket,
            "toplam": 0,
            "gecen": 0,
            "atlanan": 0,
            "basarisiz": 0,
            "hata_sayisi": 0,
            "atlananlar": [],
            "hata": f"JUnit XML bulunamadi: {xml_yolu}",
        }
    kok = ET.parse(xml_yolu).getroot()
    paketler = [kok] if kok.tag == "testsuite" else list(kok.findall("testsuite"))
    toplam = sum(int(p.attrib.get("tests", 0)) for p in paketler)
    atlanan = sum(int(p.attrib.get("skipped", 0)) for p in paketler)
    basarisiz = sum(int(p.attrib.get("failures", 0)) for p in paketler)
    hata_sayisi = sum(int(p.attrib.get("errors", 0)) for p in paketler)
    gecen = max(0, toplam - atlanan - basarisiz - hata_sayisi)

    atlananlar: list[dict[str, str]] = []
    for tc in kok.iter("testcase"):
        sk = tc.find("skipped")
        if sk is not None:
            sinif = tc.attrib.get("classname") or ""
            ad = tc.attrib.get("name") or ""
            tam_ad = f"{sinif}.{ad}" if sinif else ad
            atlananlar.append({"test": tam_ad, "neden": str(sk.attrib.get("message") or "").strip()})

    hata = None
    if basarisiz > 0 or hata_sayisi > 0:
        hata = f"[{etiket}] basarisiz={basarisiz} hata={hata_sayisi}; render dogrulamasi basarisiz."
    elif gecen < 1:
        hata = (
            f"[{etiket}] toplam={toplam} testten 0 test gecti (atlanan={atlanan}); "
            "sifir render ile yesil donulmez."
        )

    return {
        "ok": hata is None,
        "etiket": etiket,
        "toplam": toplam,
        "gecen": gecen,
        "atlanan": atlanan,
        "basarisiz": basarisiz,
        "hata_sayisi": hata_sayisi,
        "atlananlar": atlananlar,
        "hata": hata,
    }


def _ozet_yaz(veri: dict[str, Any], cikti_yolu: str | None) -> None:
    if not cikti_yolu:
        return
    hedef = Path(cikti_yolu)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_text(json.dumps(veri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="CX-7 fail-closed render on-kontrol ve JUnit ozet dogrulamasi.")
    ap.add_argument("--ayar", type=Path, default=VARSAYILAN_AYAR, help="Pinli render-dogrulama.json yolu")
    ap.add_argument("--junit", type=Path, default=None, help="Pytest JUnit XML dosyasini dogrula")
    ap.add_argument("--etiket", default="render", help="JUnit ozet etiketi (blender / kod_render)")
    ap.add_argument("--ozet-cikti", default=None, help="JSON ozet artefakt cikti yolu")
    ap.add_argument("--json", action="store_true", help="JSON cikti yaz")
    args = ap.parse_args(argv)

    if args.junit is not None:
        sonuc = junit_ozet_dogrula(args.junit, etiket=args.etiket)
        _ozet_yaz(sonuc, args.ozet_cikti)
        if args.json:
            print(json.dumps(sonuc, ensure_ascii=False, indent=2))
        else:
            print(
                f"[{sonuc['etiket']}] toplam={sonuc['toplam']} gecen={sonuc['gecen']} "
                f"atlanan={sonuc['atlanan']} basarisiz={sonuc['basarisiz']} hata={sonuc['hata_sayisi']}"
            )
            for item in sonuc["atlananlar"]:
                print(f"  SKIP {item['test']}: {item['neden']}")
            if sonuc["hata"]:
                print(f"HATA: {sonuc['hata']}", file=sys.stderr)
        return 0 if sonuc["ok"] else 1

    sonuc = on_kontrol(ayar_yolu=args.ayar)
    _ozet_yaz(sonuc, args.ozet_cikti)
    if args.json:
        print(json.dumps(sonuc, ensure_ascii=False, indent=2))
    else:
        if sonuc["ok"]:
            print("Render on-kontrol BASARILI:", json.dumps(sonuc["araclar"], ensure_ascii=False))
        else:
            for hata in sonuc["hatalar"]:
                print(f"HATA: {hata}", file=sys.stderr)
    return 0 if sonuc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
