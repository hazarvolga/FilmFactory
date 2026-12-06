#!/usr/bin/env python3
"""sinema-studyo: shotlist.json -> yerel MiniMax H3 cekimleri (VideoTurko sd-cli, Metal).

  cekim_kuyrugu.py Filmler/<slug> --dry-run                    # prompt, kare, sure tahmini; hicbir sey calismaz
  cekim_kuyrugu.py Filmler/<slug>                              # tum engine=h3 cekimler, taslak katman
  cekim_kuyrugu.py Filmler/<slug> --sadece sc01_sh02 --seed 42,7,1234
  cekim_kuyrugu.py Filmler/<slug> --katman kilit --secilenler  # yalniz taslakta SECILDI take'i olan cekimler
  cekim_kuyrugu.py Filmler/<slug> --oncelik HERO,ESSENTIAL
  cekim_kuyrugu.py Filmler/<slug> --adim 8                     # adim on ayari 4|6|8 (varsayilan 6)

Katmanlar: taslak 640x384 (209/192 kare) [olculdu] · orta 960x544 (56) [denenmedi] · kilit 1344x768 (56) [olculdu].
Her take: 04_cekim/prompts, raw/<take>.avi, takes/<take>.mp4, sheets/<take>.jpg, logs/<take>.log, take-log.csv.
Take adi <shot>__<katman>__s<seed>__p<hash>; ayni ad varsa atlanir (kaldigi yerden devam), eski take silinmez.
6 disindaki adimda ada __a<adim> eklenir: ayni planin 6 adimli take'i ne ezilir ne de "var" sayilir.
Durdurmak icin: 04_cekim/DUR dosyasi olustur (siradaki cekimden once temiz durur).

Bolge kapisi (MiniMax H3 Community License V.4): shotlist.json "territory" bos, belirsiz ya da AB / UK / Guney Kore /
ABD iceriyorsa veya "h3_lisans_kabul" true degilse hicbir H3 cekimi yapilmaz.
Kalite ayarlari VideoTurko mac_uret.sh TAM_METAL=1 ile aynidir (6 adim, euler, hyperflow-h3-flash-6, cfg 1.0,
--rng cpu); seed serbesttir. Yonetmen --adim ile 4 (yalniz taslak, hizli deneme) ya da 8 secebilir; ikisi de
[denenmedi], sure tahmini 6 adima goredir. Ajan adimi kendiliginden dusurmez. Cikis kodu: 0 tamam, 1 hata, 2 durduruldu, 3 kapi/lisans engeli, 5 en az bir RED.
"""
import argparse
import csv
import datetime
import hashlib
import json
import math
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _asset_state  # noqa: E402
import _bellek_devri  # noqa: E402
import _diyalog_kilidi  # noqa: E402
import _isik_cevirici  # noqa: E402
import _kapi  # noqa: E402
import _karakter  # noqa: E402
import _kurtarma  # noqa: E402
import _look_dna  # noqa: E402
import _ortak  # noqa: E402
import _pickup  # noqa: E402
import _prompt_zengin  # noqa: E402
import _surec_agaci  # noqa: E402
import _uretim_kapilari  # noqa: E402

VT = _ortak.vt_root()
SD_CLI = VT / "engine_mac" / "bin" / "sd-cli"
MODEL = VT / "model"
VT_PY = VT / ".venv" / "bin" / "python"
DIKIS = VT / "scripts" / "dikis_denetim.py"
os.environ["PATH"] = "/opt/homebrew/bin:" + os.environ.get("PATH", "")

FPS = 24
KATMAN = {
    "taslak": {"w": 640, "h": 384, "budget": "0", "t2v": 209, "i2v": 192, "kanit": "olculdu"},
    "orta": {"w": 960, "h": 544, "budget": "0.5", "t2v": 56, "i2v": 56, "kanit": "olculmedi"},
    "kilit": {"w": 1344, "h": 768, "budget": "0.5", "t2v": 56, "i2v": 56, "kanit": "olculdu"},
}
KATMAN_ORAN = {
    "21:9": {"taslak": (768, 320), "orta": (1152, 480), "kilit": (1344, 576)},
    "2.39:1": {"taslak": (768, 320), "orta": (1152, 480), "kilit": (1344, 576)},
    "9:16": {"taslak": (384, 640), "orta": (544, 960), "kilit": (768, 1344)},
}
OLCUM_VARSAYILAN_KARELER = {
    "taslak": "56,124,192,209",
    "orta": "56,73,90,107,124",
    "kilit": "56,73,90",
}


GUVENLI_MOD_CHUNK_BUDGET = "0.03"
GUVENLI_MOD_SURE_CARPANI = 1.6
GUVENLI_MOD_BAYRAKLARI = (
    "-t", "8",
    "--flash-attn", "off,diffusion=on",
    "--offload-to-cpu",
    "--backend", "te=cpu",
)
STANDART_MOD_BAYRAKLARI = ("--flash-attn", "on", "--auto-fit", "on")


def kanit_norm(deger):
    """Katman kanit degerini API/skill sozlesmesine normalize eder ('olculdu' | 'olculmedi')."""
    return "olculdu" if str(deger or "").strip().lower() == "olculdu" else "olculmedi"


def olcum_modu_norm(deger, varsayilan="standart"):
    """Olcum/cekim modunu normalize eder ('standart' | 'guvenli')."""
    s = str(deger or "").strip().lower()
    if s == "guvenli":
        return "guvenli"
    if s == "standart":
        return "standart"
    return "guvenli" if str(varsayilan or "").strip().lower() == "guvenli" else "standart"


def olcum_katman_anahtari(katman, guvenli_mod=False):
    """Olcum JSON katman anahtari: standartta 'orta', guvenli modda 'orta_guvenli'."""
    return f"{katman}_guvenli" if guvenli_mod else str(katman)


def _oran_norm(aspect):
    """En-boy oranini bos/None icin '16:9' olarak normalize eder."""
    s = str(aspect or "16:9").strip()
    return s or "16:9"


def _katman_boyutu(katman, aspect=None):
    """Katman + oran icin hedef (w, h) piksel boyutunu doner."""
    oran = _oran_norm(aspect)
    if oran in KATMAN_ORAN and katman in KATMAN_ORAN[oran]:
        w, h = KATMAN_ORAN[oran][katman]
        return int(w), int(h)
    return int(KATMAN[katman]["w"]), int(KATMAN[katman]["h"])


def _olcum_oran_anahtari(katman, oran, w, h, guvenli_mod=False):
    """16:9 disi oran/cozunurluk olcumleri icin izole katman anahtari."""
    return f"{olcum_katman_anahtari(katman, guvenli_mod)}__{_oran_norm(oran)}__{int(w)}x{int(h)}"


def _olcum_provenance_uyumlu(kayit, *, w, h, oran="16:9", olcum_modu="standart", girdi_tipi=None):
    """Olcum veya katman kaydinin cozunurluk, oran, olcum_modu ve girdi_tipi baglamiyla eslestigini dogrular."""
    if not isinstance(kayit, dict):
        return False
    hedef_w, hedef_h = int(w), int(h)
    hedef_oran = _oran_norm(oran)
    hedef_mod = olcum_modu_norm(olcum_modu)
    if kayit.get("w") is not None or kayit.get("h") is not None:
        try:
            if int(kayit.get("w")) != hedef_w or int(kayit.get("h")) != hedef_h:
                return False
        except (TypeError, ValueError):
            return False
    coz = str(kayit.get("cozunurluk") or "").strip()
    if coz and coz != f"{hedef_w}x{hedef_h}":
        return False
    if kayit.get("oran") is not None and _oran_norm(kayit.get("oran")) != hedef_oran:
        return False
    if kayit.get("olcum_modu") is not None and olcum_modu_norm(kayit.get("olcum_modu")) != hedef_mod:
        return False
    if girdi_tipi is not None:
        kg = str(kayit.get("girdi_tipi") or kayit.get("mod") or "").strip().lower()
        if kg != str(girdi_tipi).strip().lower():
            return False
    return True


def sd_mod_argv(kt, guvenli_mod=False):
    """sd-cli icin mod bazli Metal/bellek bayraklari (TAM_METAL=1 varsayilan vs TAM_METAL=0 --guvenli-mod)."""
    if guvenli_mod:
        return [
            "--model-args", f"minimax_h3_attn_chunk_budget={GUVENLI_MOD_CHUNK_BUDGET}",
            "--mmap",
            *GUVENLI_MOD_BAYRAKLARI,
        ]
    return [
        "--model-args", f"minimax_h3_attn_chunk_budget={kt['budget']}",
        "--mmap",
        *STANDART_MOD_BAYRAKLARI,
    ]


def olcum_dosya_yolu():
    """Olculmus H3 katman tavanlari JSON yolu (SINEMA_H3_OLCUM veya configs/h3-katman-olcum.json)."""
    env_yol = os.environ.get("SINEMA_H3_OLCUM")
    if env_yol and env_yol.strip():
        return Path(env_yol.strip()).expanduser()
    kok = Path(os.environ.get("FILMFACTORY_ROOT") or Path(__file__).resolve().parents[3])
    return kok / "configs" / "h3-katman-olcum.json"


def _katman_kaydi_uygula(taban, kayit, *, varsayilan_mod="standart"):
    guncel = dict(taban)
    if isinstance(kayit, dict):
        for alan in ("w", "h", "t2v", "i2v"):
            if kayit.get(alan) is not None:
                try:
                    val = int(kayit[alan])
                    if val > 0:
                        guncel[alan] = val
                except (TypeError, ValueError):
                    pass
        if kayit.get("budget") is not None:
            guncel["budget"] = str(kayit["budget"])
        if "kanit" in kayit:
            guncel["kanit"] = kanit_norm(kayit.get("kanit"))
        guncel["olcum_modu"] = olcum_modu_norm(kayit.get("olcum_modu") or kayit.get("mod"), varsayilan=varsayilan_mod)
    else:
        guncel["olcum_modu"] = olcum_modu_norm(guncel.get("olcum_modu"), varsayilan=varsayilan_mod)
    return guncel


def katman_tablosu(olcum_yolu=None, *, api_bicimi=False, guvenli_mod=False):
    """Tek kaynak katman tavanlari: configs/h3-katman-olcum.json varsa olculmus degerleri ustune yazar."""
    varsayilan_mod = "guvenli" if guvenli_mod else "standart"
    tablo = {}
    for ad, deger in KATMAN.items():
        if guvenli_mod:
            tablo[ad] = {
                **deger,
                "budget": GUVENLI_MOD_CHUNK_BUDGET,
                "kanit": "olculmedi",
                "olcum_modu": "guvenli",
            }
        else:
            tablo[ad] = {
                **deger,
                "kanit": kanit_norm(deger.get("kanit")),
                "olcum_modu": "standart",
            }
    yol = Path(olcum_yolu) if olcum_yolu is not None else olcum_dosya_yolu()
    if yol.is_file():
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            veri = {}
        okunan = veri.get("katmanlar") if isinstance(veri, dict) else None
        if isinstance(okunan, dict):
            for ad in KATMAN:
                anahtar = olcum_katman_anahtari(ad, guvenli_mod)
                kayit = okunan.get(anahtar)
                if isinstance(kayit, dict) and _olcum_provenance_uyumlu(
                    kayit,
                    w=KATMAN[ad]["w"],
                    h=KATMAN[ad]["h"],
                    oran="16:9",
                    olcum_modu=varsayilan_mod,
                ):
                    tablo[ad] = _katman_kaydi_uygula(tablo[ad], kayit, varsayilan_mod=varsayilan_mod)
    if api_bicimi:
        return {
            ad: {
                "w": int(v["w"]),
                "h": int(v["h"]),
                "t2v": int(v["t2v"]),
                "i2v": int(v["i2v"]),
                "kanit": kanit_norm(v.get("kanit")),
                "olcum_modu": olcum_modu_norm(v.get("olcum_modu"), varsayilan=varsayilan_mod),
            }
            for ad, v in tablo.items()
        }
    return tablo


def katman_coz(katman, aspect=None, olcum_yolu=None, guvenli_mod=False):
    """Katman boyutunu ve tavanlarini shotlist en-boy oranina gore tek kaynaktan cozer."""
    oran = _oran_norm(aspect)
    hedef_w, hedef_h = _katman_boyutu(katman, oran)
    taban_w, taban_h = _katman_boyutu(katman, "16:9")
    if oran == "16:9" and (hedef_w, hedef_h) == (taban_w, taban_h):
        return dict(katman_tablosu(olcum_yolu=olcum_yolu, guvenli_mod=guvenli_mod)[katman])
    varsayilan_mod = "guvenli" if guvenli_mod else "standart"
    taban = KATMAN[katman]
    kt = {
        **taban,
        "w": hedef_w,
        "h": hedef_h,
        "budget": GUVENLI_MOD_CHUNK_BUDGET if guvenli_mod else taban["budget"],
        "kanit": "olculmedi" if guvenli_mod else kanit_norm(taban.get("kanit")),
        "olcum_modu": varsayilan_mod,
    }
    yol = Path(olcum_yolu) if olcum_yolu is not None else olcum_dosya_yolu()
    if yol.is_file():
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            veri = {}
        oran_tablo = veri.get("katmanlar_oran") if isinstance(veri, dict) else None
        if isinstance(oran_tablo, dict):
            o_anahtar = _olcum_oran_anahtari(katman, oran, hedef_w, hedef_h, guvenli_mod)
            kayit = oran_tablo.get(o_anahtar)
            if isinstance(kayit, dict) and _olcum_provenance_uyumlu(
                kayit,
                w=hedef_w,
                h=hedef_h,
                oran=oran,
                olcum_modu=varsayilan_mod,
            ):
                kt = _katman_kaydi_uygula(kt, kayit, varsayilan_mod=varsayilan_mod)
    return kt


_VM_PAGE_RE = re.compile(r"page size of (\d+) bytes")
_VM_LINE_RE = re.compile(r"^(.+?):\s+(\d+)\.?$")
_SWAP_PAIR_RE = re.compile(r"(total|used)\s*=\s*([\d.]+)\s*([KMGT])", re.IGNORECASE)
_RSS_BYTES_RE = re.compile(r"(\d+)\s+(?:maximum resident set size|peak memory footprint)")


def _birim_gb(deger, birim):
    olcek = {"K": 1 / (1024 * 1024), "M": 1 / 1024, "G": 1.0, "T": 1024.0}
    return float(deger) * olcek.get(str(birim).upper(), 0.0)


def sistem_bellek_durumu():
    """macOS vm_stat + sysctl vm.swapusage ile available/wired/compressed/swap GB olcumu."""
    sonuc = {
        "available_gb": None,
        "wired_gb": 0.0,
        "compressed_gb": 0.0,
        "swap_used_gb": 0.0,
        "swap_total_gb": 0.0,
        "measured": False,
    }
    try:
        vm = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=2.0, check=False)
        sayfa = 16384
        stats = {}
        for satir in (vm.stdout or "").splitlines():
            pm = _VM_PAGE_RE.search(satir)
            if pm:
                sayfa = int(pm.group(1))
                continue
            lm = _VM_LINE_RE.match(satir.strip())
            if lm:
                stats[lm.group(1).strip()] = int(lm.group(2))
        avail_keys = ("Pages free", "Pages inactive", "Pages speculative")
        if any(k in stats for k in avail_keys):
            gb = sayfa / (1024 ** 3)
            sonuc["available_gb"] = round(sum(stats.get(k, 0) for k in avail_keys) * gb, 2)
            sonuc["wired_gb"] = round(stats.get("Pages wired down", 0) * gb, 2)
            sonuc["compressed_gb"] = round(stats.get("Pages occupied by compressor", 0) * gb, 2)
            sonuc["measured"] = True
    except (OSError, subprocess.SubprocessError, ValueError):
        pass

    try:
        sw = subprocess.run(["sysctl", "vm.swapusage"], capture_output=True, text=True, timeout=2.0, check=False)
        for m in _SWAP_PAIR_RE.finditer(sw.stdout or ""):
            anahtar = m.group(1).lower()
            deger_gb = round(_birim_gb(m.group(2), m.group(3)), 2)
            if anahtar == "total":
                sonuc["swap_total_gb"] = deger_gb
            elif anahtar == "used":
                sonuc["swap_used_gb"] = deger_gb
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return sonuc


H3_WIRED_SIKISTIRICI_GB_MAX = 22.0   # gui/backend/guards.py H3_MAX_WIRED_COMPRESSED_GB ile ayni esik
H3_TAKAS_GB_MAX = 8.0                # gui/backend/guards.py H3_MAX_SWAP_USED_GB ile ayni esik


def bellek_baskisi_sorunu(durum=None, *, wired_comp_max=None, swap_max=None):
    """wired + sikistirici veya takas baskisi siniri asiyorsa acik Turkce neden dondurur (bos = guvenli)."""
    d = durum if durum is not None else sistem_bellek_durumu()
    if not isinstance(d, dict) or not d.get("measured", True):
        return ""
    ayar = _ortak.ayarlar()
    wc_sinir = float(wired_comp_max if wired_comp_max is not None else ayar.get("h3_wired_sikistirici_gb_max", H3_WIRED_SIKISTIRICI_GB_MAX))
    sw_sinir = float(swap_max if swap_max is not None else ayar.get("h3_takas_gb_max", H3_TAKAS_GB_MAX))
    wired = float(d.get("wired_gb") or 0.0)
    compressed = float(d.get("compressed_gb") or 0.0)
    swap_used = float(d.get("swap_used_gb") or 0.0)
    swap_total = float(d.get("swap_total_gb") or 0.0)
    toplam_wc = round(wired + compressed, 1)
    nedenler = []
    if toplam_wc > wc_sinir:
        nedenler.append(
            f"sabit (wired) {wired:.1f} GB + sıkıştırıcı {compressed:.1f} GB = {toplam_wc:.1f} GB "
            f"(sınır {wc_sinir:g} GB)"
        )
    if swap_used > sw_sinir:
        nedenler.append(f"takas (swap) {swap_used:.1f} GB / {swap_total:.1f} GB (sınır {sw_sinir:g} GB)")
    if not nedenler:
        return ""
    return (
        f"Bellek baskısı yüksek: {'; '.join(nedenler)} "
        f"[wired {wired:.1f} GB, sıkıştırıcı {compressed:.1f} GB, takas {swap_used:.1f} GB]. "
        "Plan başlatılmadı; MLX-Serve'i yeniden başlatın veya ağır uygulamaları kapatın"
    )


def _log_tepe_rss_gb(log_metni):
    """`/usr/bin/time -l` ciktisindaki en yuksek bellek izini (GB) okur."""
    en_buyuk = 0
    for m in _RSS_BYTES_RE.finditer(log_metni or ""):
        en_buyuk = max(en_buyuk, int(m.group(1)))
    return round(en_buyuk / (1024 ** 3), 2) if en_buyuk else 0.0


def izgaraya_yuvarla(hedef):
    """Kare sayisini en yakin 17k+5 degerine yuvarlar (en az 5)."""
    return 5 + 17 * max(0, round((max(5, int(hedef)) - 5) / 17))


def olcum_karelerini_coz(kare_metni=None, katman="orta"):
    """Virgulle ayrilmis kare listesini 17k+5 izgarasina oturtup tekillestirir."""
    ham = str(kare_metni or "").strip() or OLCUM_VARSAYILAN_KARELER.get(katman, "56,73,90")
    sonuc = []
    gorulen = set()
    for parca in ham.split(","):
        s = parca.strip()
        if not s:
            continue
        try:
            istenen = int(s)
        except ValueError:
            hata(f"--kare tamsayi listesi olmali: {s!r}", 2)
        if istenen < 5:
            hata(f"--kare en az 5 olmali: {istenen}", 2)
        izgara = izgaraya_yuvarla(istenen)
        if izgara in gorulen:
            continue
        gorulen.add(izgara)
        sonuc.append({"istenen_kare": istenen, "kare": izgara, "yuvarlandi": istenen != izgara})
    if not sonuc:
        hata("--kare listesi bos olamaz", 2)
    return sonuc
ADIM_SECENEK = (4, 6, 8)        # sd-cli sigma on ayarlari: hyperflow-h3-flash-4|6|8
ADIM_VARSAYILAN = 6             # [olculdu]; 4 ve 8 [denenmedi]


def adim_argv(adim):
    """Adim sayisi ve ona bagli sigma on ayari; ikisi birlikte degismezse cikti bozulur."""
    return ["--steps", str(adim), "--sampling-method", "euler", "--sigmas", f"hyperflow-h3-flash-{adim}",
            "--cfg-scale", "1.0"]


def adim_olculdu(adim):
    return adim == ADIM_VARSAYILAN


def adim_sorunu(adim, katman):
    """4 adim kaliteyi dusurur: yalniz taslak katmanda. Sorun yoksa ''."""
    if adim < ADIM_VARSAYILAN and katman != "taslak":
        return f"--adim {adim} yalniz taslak katmanda kullanilir ({katman} katmaninda kalite dusurulmez)"
    return ""


def take_adi(shot_id, katman, seed, prompt_hash, adim=ADIM_VARSAYILAN):
    """6 adimda eski ad; baska adimda sona __a<adim> (katman ikinci parcada kalir)."""
    ek = "" if adim == ADIM_VARSAYILAN else f"__a{adim}"
    return f"{shot_id}__{katman}__s{seed}__p{prompt_hash}{ek}"


LOG_SUTUN = _ortak.LOG_SUTUN


def hata(msg, kod=1):
    print("HATA: " + msg, file=sys.stderr)
    sys.exit(kod)


def kare_izgarasi(n):
    return n >= 5 and (n - 5) % 17 == 0


def sn_metni(sn):
    """Turkce ondalik: 2.333 -> '2,3', 8.0 -> '8'."""
    return f"{sn:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def _katman_onerisi(katman, sure, init):
    """Plan katmana sigmiyorsa daha uzun cekebilen katman onerisi ('' yoksa). Katman sinirlari degismez."""
    alan = "i2v" if init else "t2v"
    tavan = KATMAN.get(katman, {}).get(alan, 0)
    adaylar = [(ad, kt[alan]) for ad, kt in KATMAN.items() if ad != katman and kt[alan] > tavan]
    if not adaylar:
        return ""
    ad, en_uzun = max(adaylar, key=lambda x: x[1])
    return f"; öneri: {ad} katmanı en fazla {sn_metni(en_uzun / FPS)} sn çekebilir"


def kare_sec(shot, tavan, katman=None, init=False):
    """(kare, uyari). shot.frames varsa onu dogrular; yoksa duration_s x 24 17k+5 izgarasinin en yakin degerine
    yuvarlanir ve katman tavaniyla kirpilir. Kirpma acik Turkce uyari dondurur (take-log `not` alanina da yazilir)."""
    if shot.get("frames"):
        n = int(shot["frames"])
        if not kare_izgarasi(n):
            hata(f"{shot['id']}: frames={n} 17k+5 izgarasinda degil (5, 22, 39, 56, ... 209).")
        if n > tavan:
            return tavan, f"frames {n} -> {tavan} (katman tavani)"
        return n, ""
    sure = float(shot.get("duration_s") or 2.33)
    hedef = max(5, round(sure * FPS))
    n = 5 + 17 * max(0, round((hedef - 5) / 17))
    if n > tavan:
        ad = katman or "bu"
        uyari = (f"plan {sn_metni(sure)} sn, katman {ad} en fazla {sn_metni(tavan / FPS)} sn çekebiliyor "
                 f"({tavan} kare); klip plandan kısa kalır")
        return tavan, uyari + (_katman_onerisi(katman, sure, init) if katman else "")
    return n, ""


def sure_tahmini(katman, kare, i2v=False, guvenli_mod=False):
    carpan = (1.5 if i2v else 1.0) * (GUVENLI_MOD_SURE_CARPANI if guvenli_mod else 1.0)  # i2v 1.5x [olculdu]; guvenli mod ~1.6x
    if katman == "taslak":
        return carpan * max(45.0, 2.353 * kare - 62.8)   # 56 kare 69 sn, 209 kare 429 sn [olculdu]
    if katman == "kilit":
        return carpan * 560.0 * kare / 56                # 56 kare 560 sn [olculdu]; uzun kare [denenmedi]
    return carpan * 283.0 * kare / 56                    # orta [tahmin: alan oranindan]


RED_YENIDEN_CEKIM_ORANI = 0.35


def _izgara_tavan_ustu(hedef):
    """hedef kareden kucuk olmayan en kucuk 17k+5 degeri (en az 5)."""
    n = max(5, int(hedef))
    return 5 + 17 * max(0, (n - 5 + 16) // 17)


def parca_plani(shot, kt, *, init=False, zorla=False, katman=None):
    """Plan suresini katman tavanina gore parcalara boler (sessiz kirpma yerine 17k+5 zincirleme)."""
    sid = str((shot or {}).get("id") or "")
    kanit = kanit_norm(kt.get("kanit"))
    ilk_tavan = int(kt["i2v"] if init else kt["t2v"])
    devam_tavan = max(22, int(kt["i2v"]))

    if shot.get("frames"):
        hedef_kare = int(shot["frames"])
        if not kare_izgarasi(hedef_kare):
            hata(f"{sid}: frames={hedef_kare} 17k+5 izgarasinda degil (5, 22, 39, 56, ... 209).")
        sure = round(hedef_kare / FPS, 2)
    else:
        sure = float(shot.get("duration_s") or 2.33)
        hedef_kare = max(5, round(sure * FPS))

    izgara_kare = izgaraya_yuvarla(hedef_kare)

    if zorla:
        parcalar = [izgara_kare]
        gercek_kare = izgara_kare
        parcalandi = False
        kirpildi = False
        parca_notu = ""
        uyari = f"--zorla: {izgara_kare} kare bu katmanda olculmedi" if izgara_kare > ilk_tavan else ""
    elif hedef_kare <= ilk_tavan and izgara_kare <= ilk_tavan:
        parcalar = [izgara_kare]
        gercek_kare = izgara_kare
        parcalandi = False
        kirpildi = False
        parca_notu = ""
        uyari = ""
    else:
        parcalar = [ilk_tavan]
        toplam_net = ilk_tavan
        while toplam_net < hedef_kare:
            kalan_net = hedef_kare - toplam_net
            gerek = _izgara_tavan_ustu(kalan_net + 1)
            pk = min(devam_tavan, gerek)
            parcalar.append(pk)
            toplam_net += max(1, pk - 1)
        gercek_kare = hedef_kare
        parcalandi = True
        kirpildi = False
        if len(set(parcalar)) == 1:
            parca_notu = f"{len(parcalar)} parça x {sn_metni(parcalar[0] / FPS)} sn"
        else:
            parca_notu = f"{len(parcalar)} parça ({' + '.join(sn_metni(k / FPS) for k in parcalar)} sn)"
        uyari = f"plan {sn_metni(sure)} sn -> {parca_notu} (zincirli çekim)"

    parca_sure_sn = round((ilk_tavan if parcalandi else gercek_kare) / FPS, 2)
    return {
        "shot_id": sid,
        "duration_s": round(sure, 2),
        "gercek_sure_sn": round(gercek_kare / FPS, 2),
        "gercek_kare": gercek_kare,
        "tavan_kare": ilk_tavan,
        "parca_sayisi": len(parcalar),
        "parca_sure_sn": parca_sure_sn,
        "parca_kareleri": parcalar,
        "kirpildi": kirpildi,
        "parcalandi": parcalandi,
        "kanit": kanit,
        "olcum_modu": olcum_modu_norm(kt.get("olcum_modu")),
        "parca_notu": parca_notu,
        "uyari": uyari,
    }


def parca_sure_tahmini(katman, parcalar, ilk_init=False, guvenli_mod=False):
    """Parcalanmis take icin toplam sure tahmini (sn); devam parcalari i2v (1.5x), guvenli mod ~1.6x olarak hesaplanir."""
    return sum(
        sure_tahmini(katman, int(pk), i2v=(ilk_init if idx == 0 else True), guvenli_mod=guvenli_mod)
        for idx, pk in enumerate(parcalar or [])
    )


def sure_araligi_dk(taban_sn, oran=RED_YENIDEN_CEKIM_ORANI):
    """(min_dk, max_dk): taban tahmini ve RED yeniden cekim payli ust tahmin (dakika)."""
    min_dk = round(max(0.0, float(taban_sn)) / 60.0, 1)
    max_dk = round(max(0.0, float(taban_sn) * (1.0 + float(oran))) / 60.0, 1)
    return min_dk, max_dk


def _ses_akisi_var(video):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
         "-of", "csv=p=0", str(video)],
        capture_output=True, text=True, check=False,
    )
    return r.returncode == 0 and bool(r.stdout.strip())


def parcalari_birlestir(parca_videolar, hedef_kare, cikti_raw, fps=FPS):
    """Zincirlenmis parcalari devir karesini atarak (-fps_mode passthrough) hedef kareye birlestirir."""
    if len(parca_videolar) < 2:
        hata("parcalari_birlestir en az 2 parca gerektirir.")
    sesli = all(_ses_akisi_var(v) for v in parca_videolar)
    giris = []
    for v in parca_videolar:
        giris += ["-i", str(v)]
    filtreler = []
    for i in range(len(parca_videolar)):
        if i == 0:
            filtreler.append("[0:v]setpts=PTS-STARTPTS[v0]")
        else:
            filtreler.append(f"[{i}:v]trim=start_frame=1,setpts=PTS-STARTPTS[v{i}]")
    v_girisler = "".join(f"[v{i}]" for i in range(len(parca_videolar)))
    filtreler.append(
        f"{v_girisler}concat=n={len(parca_videolar)}:v=1:a=0,trim=end_frame={int(hedef_kare)},setpts=PTS-STARTPTS[v]"
    )
    cmd = ["ffmpeg", "-v", "error", "-y", *giris]
    if sesli:
        for i in range(len(parca_videolar)):
            if i == 0:
                filtreler.append("[0:a]aresample=48000,asetpts=PTS-STARTPTS[a0]")
            else:
                filtreler.append(f"[{i}:a]atrim=start={1.0 / fps:.6f},aresample=48000,asetpts=PTS-STARTPTS[a{i}]")
        a_girisler = "".join(f"[a{i}]" for i in range(len(parca_videolar)))
        filtreler.append(
            f"{a_girisler}concat=n={len(parca_videolar)}:v=0:a=1,atrim=end={int(hedef_kare) / fps:.6f},asetpts=PTS-STARTPTS[a]"
        )
        cmd += ["-filter_complex", ";".join(filtreler), "-map", "[v]", "-map", "[a]",
                "-fps_mode", "passthrough", "-c:v", "mjpeg", "-q:v", "2", "-pix_fmt", "yuvj420p",
                "-c:a", "pcm_s16le", str(cikti_raw)]
    else:
        cmd += ["-filter_complex", ";".join(filtreler), "-map", "[v]", "-an",
                "-fps_mode", "passthrough", "-c:v", "mjpeg", "-q:v", "2", "-pix_fmt", "yuvj420p",
                str(cikti_raw)]
    r = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if r.returncode != 0 or not Path(cikti_raw).exists() or Path(cikti_raw).stat().st_size == 0:
        hata(f"zincirli parcalar birlestirilemedi ({cikti_raw}): {r.stderr[-300:]}")
    return cikti_raw


def _devam_parcasi_istemi(base_prompt, shot):
    """Zincirlenmis sonraki parca icin mevcut kuyruk_istemi + <Picture 1> basligini ekler."""
    kuyruk = kuyruk_istemi(0.5, shot)
    prompt = base_prompt
    if "<Picture 1>" not in prompt:
        baslik = (
            "For the target video, at 0.00 seconds into the target video, "
            "<Picture 1> (from [Shot 1]) is fully referenced."
        )
        prompt = f"{baslik}\n\n{prompt}"
    if kuyruk and kuyruk not in prompt:
        prompt = f"{prompt}\n{kuyruk}"
    return prompt


def ref_mod_ozeti(shot, cont):
    """continuity.json'da `ref_mod` yolu tasiyan aktif karakter ve nesneleri listeler."""
    sonuc = []
    for grup, alan in (("characters", "characters"), ("objects", "props")):
        kayitlar = (cont or {}).get(grup) or {}
        for eid in (shot or {}).get(alan) or []:
            k = kayitlar.get(eid)
            if isinstance(k, dict) and str(k.get("ref_mod") or "").strip():
                sonuc.append({
                    "id": eid,
                    "grup": grup,
                    "ref_mod": str(k["ref_mod"]).strip(),
                    "tarif": _ortak.sureklilik_tarifi(k).strip().rstrip("."),
                })
    return sonuc


def ref_mod_ifadesi(refler):
    """Coklu referans (ref_mod) aktifse H3 istemi icin 'seen in picture N' kilidi uretir."""
    if not refler:
        return ""
    parca = [
        f"{r['id']} ({r['tarif'] or r['id']}) as seen in picture {i}"
        for i, r in enumerate(refler, 1)
    ]
    return "Reference lock: " + "; ".join(parca) + "."


def _ref_yolu(film, goreli, shot_id, alan, dry_run):
    """Planin ref_video / ref_image yolunu film klasoru icinde cozer; disina cikani ya da (gercek cekimde) olmayani reddeder."""
    kok = Path(film).resolve()
    yol = (kok / str(goreli)).resolve()
    if not yol.is_relative_to(kok):
        hata(f"{shot_id}: {alan} film klasorunun disina cikamaz: {goreli}")
    if not yol.exists():
        if not dry_run:
            hata(f"{shot_id}: {alan} yok: {yol}")
        print(f"    UYARI: {shot_id}: {alan} yok (dry-run, gercek cekimde durur): {yol}")
    return str(yol)


def ref_girdi_ozeti(shot, film, dry_run=False):
    """Plandaki `ref_video` (mp4 ya da kare klasoru) ve `ref_image` (yol ya da liste) -> H3 Ref2VA girdileri."""
    sid = (shot or {}).get("id", "?")
    video = (shot or {}).get("ref_video")
    gorseller = (shot or {}).get("ref_image") or []
    if isinstance(gorseller, str):
        gorseller = [gorseller]
    return {
        "video": _ref_yolu(film, video, sid, "ref_video", dry_run) if video else None,
        "gorseller": [_ref_yolu(film, g, sid, "ref_image", dry_run) for g in gorseller],
    }


def ref_argv(video_klasoru, gorseller):
    """sd-cli bayraklari: --ref-video <kare klasoru> ve her gorsel icin -r <png>."""
    argv = ["--ref-video", str(video_klasoru)] if video_klasoru else []
    for g in gorseller or []:
        argv += ["-r", str(g)]
    return argv


def hash_kaynak_kur(prompt, end_kaynak, ref, kuyruk_s=None, kuyruk_ref=False):
    """Prompt hash'inin girdisi. Referanssiz ve kuyruksuz planda eski deger aynen kalir (var olan take'ler ezilmez)."""
    kaynak = prompt + (f"\n__end__:{end_kaynak[1]}" if end_kaynak else "")
    if ref and (ref.get("video") or ref.get("gorseller")):
        kaynak += f"\n__ref__:{ref.get('video') or ''}|{'|'.join(ref.get('gorseller') or [])}"
    if kuyruk_s:
        kaynak += f"\n__tail__:{kuyruk_s:g}"
    if kuyruk_ref:
        kaynak += "\n__tailref__:1"
    return kaynak


KUYRUK_MIN_S, KUYRUK_MAX_S = 0.5, 1.0
GECIS_ESIK = 0.12
GECIS_KARE = (32, 18)


def kuyruk_suresi(shot):
    """`chain_tail_s` (0.5-1.0 sn) -> float ya da None; yalniz chain_from'lu planda gecerli."""
    deger = (shot or {}).get("chain_tail_s")
    if deger in (None, "", 0):
        return None
    try:
        sn = float(deger)
    except (TypeError, ValueError):
        hata(f"{shot.get('id')}: chain_tail_s sayi olmali ({KUYRUK_MIN_S:g}-{KUYRUK_MAX_S:g} sn): {deger!r}")
    if not shot.get("chain_from"):
        hata(f"{shot.get('id')}: chain_tail_s yalniz chain_from ile kullanilir.")
    if not KUYRUK_MIN_S <= sn <= KUYRUK_MAX_S:
        hata(f"{shot.get('id')}: chain_tail_s {KUYRUK_MIN_S:g}-{KUYRUK_MAX_S:g} sn arasinda olmali: {sn:g}")
    return sn


def kuyruk_referansi(shot):
    """`chain_tail_ref`: kuyrugun kareleri sd-cli'ye `--ref-video` olarak da verilir (I2VA + Ref2VA birlikte) [denenmedi].
    chain_tail_s ister; planin kendi ref_video'su ile birlikte olamaz (tek referans videosu)."""
    if not (shot or {}).get("chain_tail_ref"):
        return False
    if kuyruk_suresi(shot) is None:
        hata(f"{shot.get('id')}: chain_tail_ref icin chain_tail_s ({KUYRUK_MIN_S:g}-{KUYRUK_MAX_S:g} sn) gerekli.")
    if shot.get("ref_video"):
        hata(f"{shot.get('id')}: chain_tail_ref ile ref_video birlikte kullanilamaz (tek referans videosu).")
    return True


def kuyruk_istemi(kuyruk_s, onceki):
    """Hareket kuyrugu istem satiri [denenmedi]. sd-cli'ye kare verilmez (I2VA + Ref2VA birlikte olculmedi):
    onceki planin son karesi zaten acilis karesi (chain_from); bu satir yalniz hareketin yonunu ve hizini surdurur."""
    if not kuyruk_s:
        return ""
    bitis = str((onceki or {}).get("end_state") or (onceki or {}).get("end_prompt") or "").strip().rstrip(".")
    ek = f" The previous shot ended with: {bitis}." if bitis else ""
    return (f"motion_continuity: For the first {kuyruk_s:g} s, continue the exact movement direction, speed and camera "
            f"motion of the previous shot (picture 1 is its last frame); no sudden stop, jump or change of motion."
            f"{ek} Visual reference only; no audio carries over.")


def kare_farki(a, b):
    """Iki gri kare (bayt dizisi) arasindaki ortalama mutlak fark, 0-1; boyut uyusmazsa None."""
    if not a or len(a) != len(b):
        return None
    return round(sum(abs(x - y) for x, y in zip(a, b)) / (255 * len(a)), 4)


def _gri_kare(video, son=False):
    w, h = GECIS_KARE
    secim = ["-sseof", "-0.1"] if son else []
    r = subprocess.run(["ffmpeg", "-v", "error", *secim, "-i", str(video), "-frames:v", "1",
                        "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True)
    return r.stdout[: w * h] if r.returncode == 0 else b""


def gecis_farki(onceki_video, yeni_video):
    """Onceki take'in son karesi ile yeni take'in ilk karesi arasindaki fark (0-1); olculemezse None."""
    return kare_farki(_gri_kare(onceki_video, son=True), _gri_kare(yeni_video))


def ref_video_kareleri(kaynak, hedef, w, h, fps=24, son_s=None):
    """ref_video bir klasorse oldugu gibi, mp4 ise 24 fps ve katman boyutunda PNG karelerine acilir (H3 Ref2VA beklentisi).
    `son_s` verilirse yalniz videonun son son_s saniyesi acilir (hareket kuyrugu)."""
    kaynak = Path(kaynak)
    if kaynak.is_dir():
        return str(kaynak)
    hedef = Path(hedef)
    hedef.mkdir(parents=True, exist_ok=True)
    for eski in hedef.glob("*.png"):
        eski.unlink()
    vf = f"fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}"
    secim = ["-sseof", f"-{son_s:g}"] if son_s else []
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *secim, "-i", str(kaynak), "-vf", vf, str(hedef / "%05d.png")],
                       capture_output=True, text=True, check=False)
    if r.returncode != 0 or not any(hedef.glob("*.png")):
        hata(f"ref_video kareleri cikarilamadi ({kaynak}): {r.stderr[-300:]}")
    return str(hedef)


_ORBIT_RE = re.compile(r"\borbit(?:ing|al)?\b", re.IGNORECASE)
_GENIS_KADRAJ_RE = re.compile(r"\b(wide|ews|extreme wide|establishing|long shot)\b", re.IGNORECASE)
_ONDEN_YUZ_RE = re.compile(r"\b(facing camera|frontal face|looks? directly into (?:the )?(?:camera|lens))\b", re.IGNORECASE)
_MUZIK_IPUCU_RE = re.compile(
    r"\b(music|score|soundtrack|piano|strings|jazz|oud|synth|orchestra|cello|violin|guitar|drums?|brass|sax)\b",
    re.IGNORECASE,
)


def _h3_kamera_hareketi_duzenle(move):
    """MiniMax H3 resmi base_en.md kurali: orbit -> 'truck + pan with amplitude at speed, one continuous take'."""
    m = (move or "").strip()
    if not m:
        return ""
    if _ORBIT_RE.search(m) and "truck" not in m.lower():
        sag = "right" in m.lower() and "left" not in m.lower()
        yon = "truck right + pan left" if sag else "truck left + pan right"
        hiz = "at slow speed" if ("slow" in m.lower() or "gentle" in m.lower()) else "at steady medium speed"
        if "continuous" in m.lower():
            return f"{yon} with medium amplitude {hiz} ({m})"
        return f"{yon} with medium amplitude {hiz}, one continuous take ({m})"
    return m


def _h3_insan_kurallari(shot, cont):
    """MiniMax H3 resmi insan cilt ve uzak plan kurali (yalniz insan karakter varsa)."""
    chars = cont.get("characters") or {}
    insan_var = any(
        _karakter.karakter_turu(chars.get(cid)) == "insan"
        for cid in (shot.get("characters") or [])
        if cid in chars
    )
    if not insan_var:
        return []
    ek = ["Realistic matte skin, natural pores, subtle skin texture; avoid glossy, AI-beautified faces."]
    size = str(shot.get("size") or "")
    metin = f"{shot.get('angle') or ''} {shot.get('action') or ''}"
    if _GENIS_KADRAJ_RE.search(size) and not _ONDEN_YUZ_RE.search(metin):
        ek.append("In wide shots, show the character from behind or rear three-quarter view rather than a distant frontal face.")
    return ek


def _h3_ses_ayir(shot, cont):
    """VIDEO_PROMPT_WRITING_GUIDE_base_en.md 2 ses alanina ayirir: (overall_soundscape, non_diegetic_music)."""
    ses_ham = (shot.get("audio") or cont.get("audio_default") or "").strip()
    muzik_acik = (shot.get("music") or "").strip()
    if not ses_ham:
        soundscape = "Natural environmental ambience only; no dialogue, no speech, no voices."
        muzik = muzik_acik or "N/A"
        return soundscape, muzik
    no_music = "no music" in ses_ham.lower() or "non-diegetic music: n/a" in ses_ham.lower()
    if muzik_acik:
        return ses_ham, muzik_acik
    if not no_music and _MUZIK_IPUCU_RE.search(ses_ham):
        return ses_ham, ses_ham
    return ses_ham, "N/A"


def _h3_kare_basligi(shot):
    """I2VA / FL2VA icin VIDEO_PROMPT_WRITING_GUIDE_base_en.md <Picture 1>/<Picture 2> basligi."""
    ilk_var = bool(shot.get("keyframe") or shot.get("chain_from"))
    son_var = bool(shot.get("end_keyframe"))
    if ilk_var and son_var:
        return (
            "For the target video, at 0.00 seconds into the target video, "
            "<Picture 1> (from [Shot 1]) is fully referenced. "
            "At the end of the target video, <Picture 2> (from [Shot 1]) is fully referenced."
        )
    if ilk_var:
        return (
            "For the target video, at 0.00 seconds into the target video, "
            "<Picture 1> (from [Shot 1]) is fully referenced."
        )
    return ""


GERCEK_DUNYA_FIZIK_KILIDI = (
    "Real-world physics and rigid architecture: stone towers, shoreline buildings, walls, terrain, "
    "moon, and horizon stay completely solid, stationary, and undistorted with no rising, warping, "
    "or morphing structures; only natural dynamic elements move under real gravity."
)


def _fizik_kilidi_aktif(shot, cont):
    """Varsayilan 'gercekci' filmlerde aktif; continuity.fizik_profili='fantastik' ya da shot.fizik_kilidi=False ise kapanir."""
    if shot.get("fizik_kilidi") is False:
        return False
    profil = str((cont or {}).get("fizik_profili") or "gercekci").strip().lower()
    return profil not in ("fantastik", "fantasy", "serbest", "off")


H3_MAKS_KARAKTER = 7000      # H3'e giden son metin (sarmalayici + govde + kuyruk satiri) icin kesin ust sinir


def _cumle(s):
    s = (s or "").strip()
    if not s:
        return ""
    s = s[0].upper() + s[1:]
    return s if s.endswith((".", "!", "?")) else s + "."


def _durum_parcalari(shot, cont, film, yalniz_metin=False):
    """Plan varlik durumu (asset_state), sahnenin dinamik durumu ve mekan yerlesimi (kurucu ve zengin yol ortak).
    yalniz_metin: sozluk degerli asset_state kaydi Python repr'i olarak gitmesin (dinamik durum onu zaten ozetler)."""
    parca = []
    as_raw = shot.get("asset_state")
    if as_raw:
        as_map = cont.get("asset_states") or {}
        for anahtar in ([as_raw] if isinstance(as_raw, str) else list(as_raw)):
            v = as_map.get(anahtar)
            if v and (isinstance(v, str) or not yalniz_metin):
                parca.append(str(v).strip())
    dinamik = _asset_state.durum_ozeti(film, shot, cont)
    if dinamik and dinamik not in parca:
        parca.append(dinamik)
    yerlesim = _asset_state.spatial_layout_ozeti(cont, shot.get("location", ""))
    if yerlesim:
        parca.append(yerlesim)
    return parca


def zengin_kilit_kuyrugu(shot, cont, film=None):
    """Zengin prompta kodla eklenen belirlenimci kilitler (kurucuyla ayni kurallar): varlik ve sahne durumu, mekan
    yerlesimi, insan cilt/uzak plan kurali, gercek dunya fizik kilidi ve coklu referans kilidi. Model yazmaz."""
    durum = _durum_parcalari(shot, cont, film, yalniz_metin=True)
    kurallar = list(_h3_insan_kurallari(shot, cont))
    if _fizik_kilidi_aktif(shot, cont):
        kurallar.append(GERCEK_DUNYA_FIZIK_KILIDI)
    parca = [_cumle("; ".join(durum)), *(_cumle(k) for k in kurallar), ref_mod_ifadesi(ref_mod_ozeti(shot, cont))]
    return " ".join(x for x in parca if x)


def _kilit_ekle(govde, kuyruk):
    """Kilit paragrafini Avoid bolumunden once (yoksa sona) yerlestirir."""
    if not kuyruk:
        return govde
    isaret = "\n\nAvoid / Negative constraints:"
    if isaret in govde:
        bas, son = govde.split(isaret, 1)
        return f"{bas}\n\n{kuyruk}{isaret}{son}"
    return f"{govde}\n\n{kuyruk}"


def _zengin_h3(zengin, shot, cont, film, ek_uzunluk):
    """Taze zengin kayittan H3 metni: kilit kuyrugu + sarmalayici; son metin (cagiranin kuyruk satiri dahil)
    H3_MAKS_KARAKTER'i asamaz, govde butceye sigdirilir."""
    govde = str(zengin["metin"]).strip()
    if _prompt_zengin.h3_sarmali_mi(govde):
        return govde
    kuyruk = zengin_kilit_kuyrugu(shot, cont, film)
    butce = H3_MAKS_KARAKTER - ek_uzunluk - len(_h3_sarmala("", shot, cont)) - (len(kuyruk) + 2 if kuyruk else 0)
    sigan = _prompt_zengin.butceye_sigdir(zengin, butce)
    if len(sigan) < len(govde):
        print(f"    UYARI: {shot.get('id')}: zengin prompt H3 siniri icin {len(govde)} -> {len(sigan)} karaktere kisaltildi.", file=sys.stderr)
    return _h3_sarmala(_kilit_ekle(sigan, kuyruk), shot, cont)


def h3_uzunluk_uyarisi(shot_id, prompt):
    if len(prompt) > H3_MAKS_KARAKTER:
        print(f"    UYARI: {shot_id}: H3 promptu {len(prompt)} karakter (sinir {H3_MAKS_KARAKTER}); "
              "prompt_override ya da kurucu metni kisaltilmali.", file=sys.stderr)


def _karakter_adlari(cont):
    """continuity.json karakter kimlikleri ve adlari: isik ceviricisi beyaz listesi."""
    adlar = []
    for kimlik, kayit in (cont.get("characters") or {}).items():
        adlar.append(str(kimlik))
        if isinstance(kayit, dict):
            for alan in ("name", "ad", "display_name"):
                if kayit.get(alan):
                    adlar.append(str(kayit[alan]))
    return adlar


def _h3_sarmala(govde, shot, cont):
    """Hazir govdeyi H3 alanlarina sarar: (resim basligi) + integrated_multimodal_description + 2 ses alani."""
    soundscape, muzik = _h3_ses_ayir(shot, cont)
    baslik = _h3_kare_basligi(shot)
    on = (baslik + "\n\n") if baslik else ""
    return (
        f"{on}integrated_multimodal_description: [Shot 1] {govde}\n"
        f"overall_soundscape: {soundscape}\n"
        f"non_diegetic_music: {muzik}"
    )


def prompt_kur(shot, cont, film=None, ek_uzunluk=0):
    """Oncelik: prompt_override (yonetmen) > taze prompt_zengin (sinema.py prompt) > kayitlardan kurucu.
    ek_uzunluk: cagiranin sona ekleyecegi satirin (hareket kuyrugu) uzunlugu; zengin yol butcesine girer."""
    if shot.get("prompt_override"):
        p = shot["prompt_override"].strip()
        if "integrated_multimodal_description:" not in p and "Audio:" not in p:
            return _h3_sarmala(p, shot, cont)
        return p
    zengin = _prompt_zengin.taze_kayit(film, shot, cont)
    if zengin:
        return _zengin_h3(zengin, shot, cont, film, ek_uzunluk)
    eksik = []
    karakter = []
    for c in shot.get("characters") or []:
        if c not in cont.get("characters", {}):
            eksik.append(f"characters.{c}")
        else:
            karakter.append(_ortak.sureklilik_tarifi(cont["characters"][c]))
    mekan = ""
    if shot.get("location"):
        if shot["location"] not in cont.get("locations", {}):
            eksik.append(f"locations.{shot['location']}")
        else:
            mekan = _ortak.sureklilik_tarifi(cont["locations"][shot["location"]])
    saat = ""
    if shot.get("time"):
        if shot["time"] not in cont.get("time_of_day", {}):
            eksik.append(f"time_of_day.{shot['time']}")
        else:
            saat = _ortak.sureklilik_tarifi(cont["time_of_day"][shot["time"]])
    if eksik:
        hata(f"{shot['id']}: continuity.json'da tanimsiz kilit(ler): {', '.join(eksik)}")
    if not shot.get("action") and not shot.get("slices"):
        hata(f"{shot['id']}: 'action' veya 'slices' (timed_slices) bos. Tek baskin aksiyon ya da zaman dilimleri yaz.")

    def cumle(s):
        s = (s or "").strip()
        if not s:
            return ""
        s = s[0].upper() + s[1:]
        return s if s.endswith((".", "!", "?")) else s + "."

    hareket = _h3_kamera_hareketi_duzenle(shot.get("move"))
    cagri = ", ".join(x for x in [shot.get("size"), shot.get("angle"), hareket] if x)
    yer = ", ".join(x for x in [mekan, saat] if x)
    durum_parca = _durum_parcalari(shot, cont, film)
    def _kural_gecerli(deger):
        t = str(deger or "").strip()
        k = t.rstrip(".,;:!? ").lower()
        if not k or k in ("yok", "none", "n/a", "null", "-", "no"):
            return False
        if any(p in k for p in ("characters always face", "in every shot", "karakterler her planda")):
            return False
        return True

    kar_var = bool(shot.get("characters"))
    kurallar = []
    gk = cont.get("gorsel_kurallar")
    if isinstance(gk, dict):
        for k in ("bakis_yonu", "anatomi", "fizik"):
            if k in ("bakis_yonu", "anatomi") and not kar_var:
                continue
            if k == "anatomi":      # karakter turune gore: hayvan/yaratik 'upright bipedal humanoid' kuralina sokulmaz
                kural = _karakter.anatomi_kurali(cont, shot.get("characters"), gk.get(k))
                if kural and _kural_gecerli(kural):
                    kurallar.append(kural)
            elif _kural_gecerli(gk.get(k)):
                kurallar.append(str(gk[k]).strip())
        for k, v in gk.items():
            if k not in ("bakis_yonu", "anatomi", "fizik") and _kural_gecerli(v):
                kurallar.append(str(v).strip())
    elif isinstance(gk, str) and _kural_gecerli(gk):
        kurallar.append(gk.strip())
    kurallar.extend(_h3_insan_kurallari(shot, cont))
    if _fizik_kilidi_aktif(shot, cont) and not any("rigid architecture" in x.lower() for x in kurallar):
        kurallar.append(GERCEK_DUNYA_FIZIK_KILIDI)
    rm_metni = ref_mod_ifadesi(ref_mod_ozeti(shot, cont))
    ek_kurallar = [cumle("; ".join(durum_parca)), " ".join(cumle(x) for x in kurallar), rm_metni]
    mood_ham = str(shot.get("mood") or "").strip()
    import _yorumcu
    mood_metni = mood_ham if (_kural_gecerli(mood_ham) and not _yorumcu._turkce_kalan(mood_ham, set())) else ""
    dna_veri = _look_dna.yukle(film) if film is not None else {}
    dna_parca = _look_dna.dna_prompt_parca(film, shot) if dna_veri else ""
    ek_yasaklar = dna_veri.get("yasakli_terimler") if isinstance(dna_veri.get("yasakli_terimler"), list) else []

    koru_adlar = _karakter_adlari(cont)

    def _dna_temiz(metin):
        # Yalniz isik alanlari (capture_lock/grade_lock) icin: action/slices anlatimina uygulanmaz
        if not dna_parca or not metin:
            return metin
        if _isik_cevirici.yasakli_terim_tara(metin, ek_yasaklar=ek_yasaklar, koru_adlar=koru_adlar):
            return _isik_cevirici.metin_temizle(metin, ek_yasaklar=ek_yasaklar, koru_adlar=koru_adlar)["metin"]
        return metin

    isik_parca = cumle(dna_parca) if dna_parca else cumle(shot.get("lighting"))
    cap_parca = cumle(_dna_temiz(cont.get("capture_lock")))
    grade_parca = cumle(_dna_temiz(cont.get("grade_lock")))
    if shot.get("slices"):
        # VideoTurko ISTEM_YAZIMI.md zaman dilimli (timed_slices) surekli cekim bicimi
        dilimler = " ".join(cumle(x) for x in shot["slices"] if x and str(x).strip())
        acilis = f"One continuous shot with no cuts, no edits and no transitions, {cagri}: " if cagri else "One continuous shot with no cuts, no edits and no transitions: "
        parcalar = [acilis + dilimler, cumle("; ".join(karakter)), cumle(yer),
                    isik_parca, cap_parca, grade_parca,
                    cumle(mood_metni), *ek_kurallar]
    else:
        parcalar = [cumle(cagri), cumle("; ".join(karakter)), cumle(shot["action"]), cumle(yer),
                    isik_parca, cap_parca, grade_parca,
                    cumle(mood_metni), *ek_kurallar]
    govde = " ".join(p for p in parcalar if p)
    if "watermark" not in govde.lower():
        govde += " No subtitles, watermarks, or logos."
    soundscape, muzik = _h3_ses_ayir(shot, cont)
    baslik = _h3_kare_basligi(shot)
    on = (baslik + "\n\n") if baslik else ""
    return (
        f"{on}integrated_multimodal_description: [Shot 1] {govde}\n"
        f"overall_soundscape: {soundscape}\n"
        f"non_diegetic_music: {muzik}"
    )


def pickup_planlari(film, shots, durumlar=("acik", "planlandi")):
    """_pickup kuyrugundaki bekleyen kayitlari cekim listesine (shot sozlugu) cevirir.

    Kaynak plan ezilmez: kaynak kopyalanir, id=pickup_id olur; zincir/keyframe kaynaktan devralinmaz.
    Kaynagi shotlist'te olmayan ya da zaten listede bulunan kayitlar atlanir."""
    mevcut = {s.get("id"): s for s in shots}
    yeni = []
    for k in _pickup.pickup_listele(film):
        pid = k.get("pickup_id")
        kaynak = mevcut.get(k.get("kaynak_shot"))
        if k.get("durum") not in durumlar or pid in mevcut or kaynak is None:
            continue
        pk = {a: v for a, v in kaynak.items() if a not in ("chain_from", "keyframe", "end_keyframe", "seeds", "frames")}
        pk.update(id=pid, pickup_id=pid, pickup_of=kaynak.get("id"), coverage_turu=k.get("coverage_turu"),
                  duration_s=k.get("hedef_sure_s"), priority=kaynak.get("priority") or "SUPPORT")
        pk["action"] = f"{kaynak.get('action', '')} [pickup {k.get('coverage_turu')}: {k.get('gerekce')}]".strip()
        yeni.append(pk)
    return yeni


def yeniden_dene(shot, hata_sinifi, cek, max_deneme=_kurtarma.MAX_DENEME):
    """Basarisiz plani 3-deneme minimal-diff ile tekrar cek (her denemede tek parametre).

    cek(guncel_shot, deneme_no) -> bool (basari). Basarida ya da max_deneme dolunca durur."""
    guncel, denemeler = shot, []
    for n in range(1, min(max_deneme, _kurtarma.MAX_DENEME) + 1):
        diff = _kurtarma.minimal_diff_plan(guncel, hata_sinifi, n)
        denemeler.append(diff)
        guncel = diff["guncel_shot"]
        if cek(guncel, n):
            return {"basarili": True, "denemeler": denemeler, "shot": guncel, "limit_asildi": False}
    return {"basarili": False, "denemeler": denemeler, "shot": guncel,
            "limit_asildi": True}


GURULTU_ESIK = 1.5
AKIS_ESIK = 0.05
GURULTU_EN_FAZLA_DENEME = 1     # Faz 1.3: gurultu RED'i yeniden cekimle nadiren duzelir; GPU saatini yakmaz


def red_sinifi(olc_kare, kare, gurultu, akis):
    """RED nedeni: 'donuk' (orta akis <= 0,05), 'kare' (kare sayisi uyusmuyor), 'gurultu' (gurultu > 1,5, akis iyi);
    gectiyse ''."""
    if akis <= AKIS_ESIK:
        return "donuk"
    if olc_kare != kare:
        return "kare"
    if gurultu > GURULTU_ESIK:
        return "gurultu"
    return ""


def _gurultu_degeri(olcum):
    try:
        return float(olcum.get("gurultu"))
    except (TypeError, ValueError):
        return float("inf")


def akilli_yeniden_dene(shot, ilk, cek, max_deneme=_kurtarma.MAX_DENEME):
    """RED nedenine gore yeniden deneme. ilk/cek sonucu: {'kapi', 'sinif', 'gurultu', 'take'}.

    donuk, kare ve HATA icin max_deneme'ye kadar surer; gurultu icin en fazla GURULTU_EN_FAZLA_DENEME deneme yapilir.
    Son deneme de yalniz gurultuden RED ise gurultu RED'li takelerin en dusuk gurultulusu `yedek` olur (SECILDI
    yonetmenindir; bu fonksiyon secmez)."""
    guncel, denemeler, son = shot, [], ilk
    gurultulu = [ilk] if ilk.get("sinif") == "gurultu" else []
    gurultu_deneme = 0
    for n in range(1, min(max_deneme, _kurtarma.MAX_DENEME) + 1):
        if son.get("sinif") == "gurultu":
            if gurultu_deneme >= GURULTU_EN_FAZLA_DENEME:
                break
            gurultu_deneme += 1
        diff = _kurtarma.minimal_diff_plan(guncel, "genel" if son.get("kapi") == "HATA" else "kalite", n)
        denemeler.append(diff)
        guncel = diff["guncel_shot"]
        son = cek(guncel, n)
        if son.get("kapi") == "GECTI":
            return {"basarili": True, "denemeler": denemeler, "shot": guncel, "yedek": "", "uyari": "", "son": son}
        if son.get("sinif") == "gurultu":
            gurultulu.append(son)
    yedek, uyari = "", ""
    if denemeler and son.get("sinif") == "gurultu" and gurultulu:
        en_iyi = min(gurultulu, key=_gurultu_degeri)
        yedek = en_iyi.get("take") or ""
        uyari = (f"{shot.get('id')}: gürültü sınırın üstünde ({_gurultu_degeri(en_iyi):.2f} > {GURULTU_ESIK:g}); "
                 f"en düşük gürültülü take YEDEK işaretlendi ({yedek}), yönetmen dailies'te karar versin.")
    return {"basarili": False, "denemeler": denemeler, "shot": guncel, "yedek": yedek, "uyari": uyari, "son": son}


RED_CIKIS_KODU = 5


def kosu_sonu(red, yedek):
    """(cikis kodu, uyari). Gercek RED cikis 5; yalniz gurultu RED'i olup YEDEK isaretlenen planlar hata degil uyari
    (yonetmen dailies'te karar verir, pilot dailies'e varir)."""
    if red:
        return RED_CIKIS_KODU, ""
    if yedek:
        return 0, (f"UYARI: {yedek} plan yalnız gürültüden RED aldı; en düşük gürültülü take YEDEK işaretlendi, "
                   "yönetmen dailies'te karar versin.")
    return 0, ""


def yedek_isaretle(film, take, not_ek):
    """take-log'da take'in kararini YEDEK yapar; karari zaten dolu (yonetmenin SECILDI/RED'i) ise dokunmaz."""
    p = Path(film) / "04_cekim" / "take-log.csv"
    if not p.exists():
        return False
    with _ortak.dosya_kilidi(p):
        with open(p, newline="", encoding="utf-8") as f:
            r = csv.DictReader(f)
            sutun, satirlar = list(r.fieldnames or []), list(r)
        hedef = next((x for x in satirlar if x.get("take") == take), None)
        if hedef is None or str(hedef.get("karar") or "").strip():
            return False
        yeni = [{**x, "karar": "YEDEK", "not": "; ".join(v for v in (x.get("not") or "", not_ek) if v)}
                if x is hedef else x for x in satirlar]
        _ortak.csv_atomik_yaz(p, sutun, yeni)
    return True


def plan_yeniden_kur(p, yeni_shot, cont, film=None):
    """Kurtarma onerisi uygulanmis shot ile plan girdisini yeniden kurar (yeni prompt, seed, take adi)."""
    ek = len(p["kuyruk_satiri"]) + 1 if p.get("kuyruk_s") else 0
    prompt = prompt_kur(yeni_shot, cont, film=film, ek_uzunluk=ek)
    if p.get("kuyruk_s"):
        prompt = prompt + "\n" + p["kuyruk_satiri"]
    h3_uzunluk_uyarisi(yeni_shot.get("id"), prompt)
    seed = int(yeni_shot.get("seed") if yeni_shot.get("seed") is not None else p["seed"])
    if film is not None:
        yasakli = yasakli_tohumlar(take_log_oku(film), yeni_shot.get("id"))
        if seed in yasakli:
            seed = yeni_kullanilmamis_tohum(seed, yasakli)
            yeni_shot = {**yeni_shot, "seed": seed}
    ph = hashlib.sha1(hash_kaynak_kur(prompt, p.get("end"), p.get("ref"), p.get("kuyruk_s"),
                                      p.get("kuyruk_ref", False)).encode("utf-8")).hexdigest()[:7]
    parca = p["take"].split("__")
    katman = parca[1]
    adim = int(parca[-1][1:]) if len(parca) > 4 and parca[-1][1:].isdigit() else ADIM_VARSAYILAN
    return {**p, "shot": yeni_shot, "seed": seed, "prompt": prompt, "ph": ph,
            "take": take_adi(yeni_shot["id"], katman, seed, ph, adim)}


def yasakli_tohumlar(log, shot_id):
    """Planin take-log kayitlarinda RED veya HATA/takilma gecmisi olan tohumlari dondurur."""
    yasak = set()
    for r in log or []:
        if r.get("shot") != shot_id:
            continue
        karar = str(r.get("karar") or "").strip().upper()
        kapi = str(r.get("kapi") or "").strip().upper()
        hata_s = str(r.get("hata_sinifi") or "").strip().lower()
        not_m = str(r.get("not") or "").lower()
        kotu = (
            karar == "RED"
            or kapi in ("RED", "HATA")
            or "takildi" in not_m
            or hata_s in ("takildi", "durduruldu", "donuk", "kare", "gurultu", "genel")
        )
        if not kotu:
            continue
        ham_seed = str(r.get("seed") or "").strip()
        if ham_seed.lstrip("-").isdigit():
            yasak.add(int(ham_seed))
    return yasak


def yeni_kullanilmamis_tohum(taban_tohum, yasakli):
    """Yasakli kumesinde olmayan deterministik yeni bir tam sayi tohum uretir."""
    aday = int(taban_tohum)
    while aday in yasakli:
        aday += 101
    return aday


def otomatik_tohumlar_sec(shot, log, *, mevcut_tohumlar=None):
    """Kullanici --seed vermediginde RED/HATA/takilma gecmisi olan tohumlari atlayarak tohum listesi secer."""
    ham = [int(x) for x in (shot.get("seeds") or [42])]
    yasakli = yasakli_tohumlar(log, shot.get("id")) | {int(x) for x in (mevcut_tohumlar or ())}
    secilen = []
    for s in ham:
        yeni = yeni_kullanilmamis_tohum(s, yasakli)
        secilen.append(yeni)
        yasakli.add(yeni)
    return secilen


def bolge_kapisi(sl):
    return _ortak.h3_bolge_sorunu(sl)


def take_log_oku(film):
    p = film / "04_cekim" / "take-log.csv"
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def take_log_yaz(film, satir):
    _ortak.take_log_yaz(film, satir)


def secili_take(log, shot_id, katman=None):
    adaylar = [r for r in log if r["shot"] == shot_id and r.get("karar", "").upper() == "SECILDI"
               and (katman is None or r["katman"] == katman)]
    return adaylar[-1] if adaylar else None


def _pozitif_sure(deger):
    try:
        v = float(deger)
        return v if math.isfinite(v) and v > 0 else 0.0
    except (TypeError, ValueError):
        return 0.0


def _video_medya_dogrula_yerel(dosya, *, ses_gerekli=False, kare_sayisi_gerekli=False, zaman_asimi=15.0):
    """_uretim_kapilari.video_medya_dogrula henuz mevcut degilse 3 kosullu yerel yedek dogrulama."""
    bos = {
        "gecerli": False,
        "hata": None,
        "sure": 0.0,
        "kare_sayisi": None,
        "video_akisi": None,
        "ses_akisi": None,
        "stderr": "",
    }
    try:
        p = Path(dosya)
        if not p.is_file() or p.stat().st_size == 0:
            return {**bos, "hata": f"medya dosyasi yok veya bos: {dosya}"}
    except (TypeError, ValueError, OSError) as exc:
        return {**bos, "hata": f"medya yolu okunamadi: {exc}"}

    if kare_sayisi_gerekli:
        cmd = [
            "ffprobe", "-v", "error", "-count_frames",
            "-show_entries",
            "format=duration:stream=index,codec_type,codec_name,codec_tag_string,pix_fmt,width,height,duration,nb_read_frames:stream_disposition=attached_pic",
            "-of", "json",
            str(p),
        ]
    else:
        cmd = [
            "ffprobe", "-v", "error", "-count_packets",
            "-show_entries",
            "format=duration:stream=index,codec_type,codec_name,codec_tag_string,pix_fmt,width,height,duration,nb_read_packets:stream_disposition=attached_pic",
            "-of", "json",
            str(p),
        ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=zaman_asimi, check=False)
    except FileNotFoundError:
        return {**bos, "hata": "ffprobe bulunamadi"}
    except subprocess.TimeoutExpired:
        return {**bos, "hata": f"ffprobe zaman asimi ({zaman_asimi:g} sn)"}
    except (OSError, subprocess.SubprocessError) as exc:
        return {**bos, "hata": f"ffprobe calistirilamadi: {exc}"}

    stderr = (r.stderr or "").strip()
    if r.returncode != 0:
        return {**bos, "hata": f"ffprobe cikis {r.returncode}: {stderr[:200] or 'okunamadi'}", "stderr": stderr}
    if stderr:
        return {**bos, "hata": f"ffprobe hata ciktisi: {stderr[:200]}", "stderr": stderr}

    try:
        veri = json.loads(r.stdout or "{}")
    except ValueError:
        return {**bos, "hata": "ffprobe JSON ciktisi bozuk", "stderr": stderr}
    if not isinstance(veri, dict):
        return {**bos, "hata": "ffprobe ciktisi gecersiz", "stderr": stderr}

    streams = veri.get("streams") if isinstance(veri.get("streams"), list) else []
    video_akisi = None
    ses_akisi = None
    for st in streams:
        if not isinstance(st, dict):
            continue
        ct = str(st.get("codec_type") or "").lower()
        disp = st.get("disposition") if isinstance(st.get("disposition"), dict) else {}
        if ct == "video" and int(disp.get("attached_pic") or 0) != 1 and video_akisi is None:
            video_akisi = st
        elif ct == "audio" and ses_akisi is None:
            ses_akisi = st

    fmt = veri.get("format") if isinstance(veri.get("format"), dict) else {}
    sure = _pozitif_sure(fmt.get("duration"))
    if sure <= 0.0 and isinstance(video_akisi, dict):
        sure = _pozitif_sure(video_akisi.get("duration"))

    sonuc = {
        "gecerli": False,
        "hata": None,
        "sure": sure,
        "kare_sayisi": None,
        "video_akisi": video_akisi,
        "ses_akisi": ses_akisi,
        "stderr": stderr,
    }
    if video_akisi is None:
        return {**sonuc, "hata": "gercek video akisi bulunamadi"}
    if ses_gerekli and ses_akisi is None:
        return {**sonuc, "hata": "ses akisi bulunamadi"}
    if sure <= 0.0:
        return {**sonuc, "hata": "video suresi pozitif degil"}

    if kare_sayisi_gerekli:
        ham = str(video_akisi.get("nb_read_frames") or "").strip()
        if not ham.isdigit() or int(ham) <= 0:
            return {**sonuc, "hata": "video kare sayisi okunamadi"}
        kare_n = int(ham)
        if ses_gerekli:
            ses_ham = str(ses_akisi.get("nb_read_frames") or "").strip()
            if not ses_ham.isdigit() or int(ses_ham) <= 0:
                return {**sonuc, "kare_sayisi": kare_n, "hata": "ses paketi/ornegi okunamadi"}
        return {**sonuc, "gecerli": True, "kare_sayisi": kare_n}

    v_paket = str(video_akisi.get("nb_read_packets") or "").strip()
    if not v_paket.isdigit() or int(v_paket) <= 0:
        return {**sonuc, "hata": "gercek video paketi okunamadi"}
    if ses_gerekli:
        a_paket = str(ses_akisi.get("nb_read_packets") or "").strip()
        if not a_paket.isdigit() or int(a_paket) <= 0:
            return {**sonuc, "hata": "gercek ses paketi okunamadi"}
    return {**sonuc, "gecerli": True}


def _video_medya_dogrula(dosya, *, ses_gerekli=False, kare_sayisi_gerekli=False, zaman_asimi=15.0):
    """Tek kaynak medya dogrulamasi: _uretim_kapilari.video_medya_dogrula varsa onu cagirir."""
    if hasattr(_uretim_kapilari, "video_medya_dogrula"):
        return _uretim_kapilari.video_medya_dogrula(
            dosya,
            ses_gerekli=ses_gerekli,
            kare_sayisi_gerekli=kare_sayisi_gerekli,
            zaman_asimi=zaman_asimi,
        )
    return _video_medya_dogrula_yerel(
        dosya,
        ses_gerekli=ses_gerekli,
        kare_sayisi_gerekli=kare_sayisi_gerekli,
        zaman_asimi=zaman_asimi,
    )


_TAKE_MP4_ONBELLEK: dict[tuple[str, int, int], bool] = {}
_TAKE_MP4_ONBELLEK_SINIR = 2048


def _take_mp4_onbellek_temizle():
    """Surec ici take medya dogrulama onbellegini temizler."""
    _TAKE_MP4_ONBELLEK.clear()


def _take_mp4_gecerli(mp4):
    """Mevcut take video dosyasinin bos/bozuk/kesik olmadigini tek kaynak medya dogrulamasi ve
    (yol, boyut, mtime_ns) surec ici onbellegiyle denetler."""
    try:
        p = Path(mp4)
        if not p.is_file():
            return False
        st = p.stat()
        if st.st_size <= 0:
            return False
        anahtar = (str(p.resolve()), int(st.st_size), int(st.st_mtime_ns))
    except (TypeError, ValueError, OSError):
        return False
    if anahtar in _TAKE_MP4_ONBELLEK:
        return _TAKE_MP4_ONBELLEK[anahtar]
    sonuc = _video_medya_dogrula(p, ses_gerekli=False, kare_sayisi_gerekli=False, zaman_asimi=15.0)
    gecerli = bool(isinstance(sonuc, dict) and sonuc.get("gecerli"))
    if len(_TAKE_MP4_ONBELLEK) >= _TAKE_MP4_ONBELLEK_SINIR:
        _TAKE_MP4_ONBELLEK.clear()
    _TAKE_MP4_ONBELLEK[anahtar] = gecerli
    return gecerli


def _take_video_yolu(film, take):
    """Take icin gecerli ham .avi veya son .mp4 yolunu doner; yoksa None."""
    take_ad = str(take or "").strip()
    if not take_ad or "/" in take_ad or "\\" in take_ad or ".." in take_ad:
        return None
    for aday in (
        Path(film) / "04_cekim" / "raw" / f"{take_ad}.avi",
        Path(film) / "04_cekim" / "takes" / f"{take_ad}.mp4",
    ):
        if _take_mp4_gecerli(aday):
            return aday
    return None


def _zincir_kaynak_take(film, log, shot_id, katman=None):
    """chain_from icin kullanilabilir kaynak take: once gecerli dosyali SECILDI, yoksa hedef katmanda gecerli GECTI."""
    katman_norm = str(katman or "").strip().lower() if katman else None

    def _uygun_secildi(r, aranan_katman):
        if r.get("shot") != shot_id or str(r.get("karar") or "").strip().upper() != "SECILDI":
            return False
        if aranan_katman and str(r.get("katman") or "").strip().lower() != aranan_katman:
            return False
        kapi = str(r.get("kapi") or "").strip().upper()
        if kapi in ("HATA", "ONIZLEME") or str(r.get("hata_sinifi") or "").strip().lower() == "durduruldu":
            return False
        return _take_video_yolu(film, r.get("take")) is not None

    for aranan in (katman_norm, None):
        if aranan is None and katman_norm is None:
            continue
        secililer = [r for r in (log or []) if _uygun_secildi(r, aranan)]
        if secililer:
            return secililer[-1]
    if katman_norm is None:
        secililer = [r for r in (log or []) if _uygun_secildi(r, None)]
        if secililer:
            return secililer[-1]

    gectiler = [
        r for r in (log or [])
        if r.get("shot") == shot_id
        and (katman_norm is None or str(r.get("katman") or "").strip().lower() == katman_norm)
        and str(r.get("kapi") or "").strip().upper() == "GECTI"
        and str(r.get("karar") or "").strip().upper() not in ("RED", "YEDEK")
        and str(r.get("hata_sinifi") or "").strip().lower() != "durduruldu"
        and _take_video_yolu(film, r.get("take")) is not None
    ]
    return gectiler[-1] if gectiler else None


def _zincir_sirala(shots):
    """Shot sirasini korurken ayni kosudaki chain_from kaynagini bagli plandan onceye alir."""
    by_id = {s["id"]: s for s in shots if isinstance(s, dict) and s.get("id")}
    sirali = []
    goruldu = set()
    aktif = set()

    def _ekle(s):
        sid = s.get("id")
        if not sid or sid in goruldu or sid in aktif:
            return
        aktif.add(sid)
        kaynak = str(s.get("chain_from") or "").strip()
        if kaynak and kaynak in by_id and kaynak not in goruldu:
            _ekle(by_id[kaynak])
        aktif.discard(sid)
        if sid not in goruldu:
            goruldu.add(sid)
            sirali.append(s)

    for s in shots:
        _ekle(s)
    return sirali


def kare_say(video, *, timeout=30.0):
    """Gercek video akisindaki kare sayisini ortak medya dogrulamasiyla guvenli dondurur; hata/timeout/kesik videoda None."""
    sonuc = _video_medya_dogrula(video, ses_gerekli=False, kare_sayisi_gerekli=True, zaman_asimi=timeout)
    if not isinstance(sonuc, dict) or not sonuc.get("gecerli"):
        return None
    n = sonuc.get("kare_sayisi")
    return int(n) if isinstance(n, int) and n > 0 else None


def son_kare(video, cikti):
    n = kare_say(video)
    if not n or n < 2:
        hata(f"son kare: kare sayisi okunamadi ({video})")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-vf", f"select=eq(n\\,{n - 1})",
                        "-fps_mode", "passthrough", "-frames:v", "1", "-update", "1", str(cikti)], capture_output=True, text=True)
    if r.returncode != 0 or not cikti.exists():
        hata(f"son kare yazilamadi: {r.stderr[-300:]}")


def goruntu_genislik(yol):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width",
                        "-of", "csv=p=0", str(yol)], capture_output=True, text=True)
    s = r.stdout.strip().splitlines()
    return int(s[0]) if r.returncode == 0 and s and s[0].isdigit() else None


def kilit_keyframe_kontrol(katman, init_kaynak, zorla=False):
    """Kilit katmaninda dusuk cozunurluklu (<1000 px) taslak keyframe kullanilmasini engeller (cikis kodu 3)."""
    if katman != "kilit" or zorla or not init_kaynak or init_kaynak[0] not in ("keyframe", "end_keyframe"):
        return
    w = goruntu_genislik(init_kaynak[1])
    if w is not None and w < 1000:
        hata(f"KILIT KEYFRAME KAPISI: '{init_kaynak[1]}' genisligi {w} px (<1000 px). "
             "Kilit katmaninda dusuk cozunurluklu taslak kare kullanilmaz; once yuksek cozunurluklu keyframe uret "
             "(gecmek icin --zorla).", kod=3)


def kare_hazirla(src, cikti, w, h):
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vf", vf, "-frames:v", "1", "-update", "1",
                        str(cikti)], capture_output=True, text=True)
    if r.returncode != 0:
        hata(f"baslangic karesi hazirlanamadi ({src}): {r.stderr[-300:]}")


_ILERLEME_RE = re.compile(r"(%|\bstep\b|\bframe|\bsampling|\bdecoding|\bencoding|\bloading)", re.IGNORECASE)
ILERLEME_ZAMAN_ASIMI_DK = 10.0


class Durduruldu(Exception):
    """SIGTERM (pilot Durdur): cekim temiz durur, yarim take birakilmaz."""


class Takildi(Exception):
    """sd-cli ilerlemesi belirlenen sure boyunca degismedi; surec grubu kesildi."""

    def __init__(self, sure_sn):
        self.sure_sn = float(sure_sn)
        self.bekleme_dk = self.sure_sn / 60.0
        if self.bekleme_dk >= 0.1:
            dk_metni = sn_metni(self.bekleme_dk)
        else:
            dk_metni = f"{self.bekleme_dk:.2f}".rstrip("0").rstrip(".").replace(".", ",") or "0,01"
        self.not_metni = f"takildi (ilerleme yok {dk_metni} dk)"
        super().__init__(self.not_metni)


def ilerleme_zaman_asimi_sn(cli_dk=None):
    """Ilerleme bekcisi zaman asimi (sn): CLI --takilma-dk > env > ayarlar > varsayilan 10 dk."""
    if cli_dk is not None:
        return max(0.0, float(cli_dk) * 60.0)
    env_sn = os.environ.get("SINEMA_H3_TAKILMA_SN")
    if env_sn and env_sn.strip():
        return max(0.0, float(env_sn.strip()))
    env_dk = os.environ.get("SINEMA_H3_TAKILMA_DK")
    if env_dk and env_dk.strip():
        return max(0.0, float(env_dk.strip()) * 60.0)
    dk = float(_ortak.ayarlar().get("h3_takilma_dk", ILERLEME_ZAMAN_ASIMI_DK))
    return max(0.0, dk * 60.0)


def _sigterm(_sig, _frame):
    raise Durduruldu()


def durdurma_isleyicisi_kur():
    """SIGTERM -> Durduruldu istisnasi. Eski isleyiciyi doner."""
    return signal.signal(signal.SIGTERM, _sigterm)


def yarim_birak(dosyalar):
    """Yarim kalan take dosyalarini silmeden `.yarim` uzantisina tasir (atlama denetimi onlari tamam saymaz)."""
    tasinan = []
    for d in dosyalar:
        d = Path(d)
        if d.exists():
            hedef = d.with_name(d.name + ".yarim")
            os.replace(d, hedef)
            tasinan.append(hedef)
    return tasinan


def durdurma_mesaji(kesilen_takeler):
    """Cekim SIGTERM ile durdu: take ortasinda kesildiyse yarim take'i adlandirir, take arasindaysa yarim take yok der."""
    if not kesilen_takeler:
        return "Çekim durduruldu (SIGTERM); take arasında durdu, kesilen take yok."
    return (f"Çekim durduruldu (SIGTERM); yarım take ({', '.join(kesilen_takeler)}) .yarim uzantısıyla bırakıldı, "
            "take-log'da 'durduruldu' olarak işaretlendi.")


def durduruldu_yaz(film, satir):
    """Durdurulan take icin take-log satiri: kapi=HATA, hata_sinifi=durduruldu."""
    take_log_yaz(film, {**satir, "kapi": "HATA", "hata_sinifi": "durduruldu",
                        "not": "; ".join(x for x in (satir.get("not") or "", "pilot Durdur ile kesildi; dosyalar .yarim")
                                         if x)})


def sd_cli_calistir(cmd, logf, heartbeat_s=15.0, out_stream=None, stall_timeout_s=None, bellek_ornek_cb=None):
    """sd-cli ciktisini log dosyasina kaydederken ilerleme satirlarini, nabzi ve takilma bekcisini izler."""
    out = out_stream if out_stream is not None else sys.stdout
    t0 = time.monotonic()
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    assert proc.stdout is not None
    try:
        return _sd_cli_izle(
            proc,
            logf,
            out,
            t0,
            heartbeat_s,
            stall_timeout_s=stall_timeout_s,
            bellek_ornek_cb=bellek_ornek_cb,
        )
    except Durduruldu:
        _surec_agaci.agaci_durdur(proc.pid)
        proc.wait()
        raise


def _sd_cli_izle(proc, logf, out, t0, heartbeat_s, stall_timeout_s=None, bellek_ornek_cb=None):
    son_bildirim = t0
    son_ilerleme = t0
    son_satir = ""
    son_ham_satir = ""
    fd = proc.stdout.fileno()
    buf = b""
    bekleme = min(1.0, max(0.05, heartbeat_s))
    if stall_timeout_s is not None and stall_timeout_s > 0:
        bekleme = min(bekleme, max(0.05, stall_timeout_s / 4.0))
    with open(logf, "w", encoding="utf-8") as lf:
        while True:
            ready, _, _ = select.select([fd], [], [], bekleme)
            simdi = time.monotonic()
            if bellek_ornek_cb is not None:
                bellek_ornek_cb()
            if ready:
                chunk = os.read(fd, 4096)
                if not chunk:
                    break
                buf += chunk
                while True:
                    nl = buf.find(b"\n")
                    cr = buf.find(b"\r")
                    pos_list = [p for p in (nl, cr) if p != -1]
                    if not pos_list:
                        break
                    pos = min(pos_list)
                    parca = buf[:pos].decode("utf-8", errors="replace")
                    buf = buf[pos + 1:]
                    if parca:
                        lf.write(parca + "\n")
                        lf.flush()
                        temiz = parca.strip()
                        if temiz and temiz != son_ham_satir:
                            son_ham_satir = temiz
                            son_ilerleme = simdi
                        if temiz and _ILERLEME_RE.search(temiz) and temiz != son_satir:
                            print(f"    [sd-cli] {temiz}", file=out, flush=True)
                            son_satir = temiz
                            son_bildirim = simdi
            else:
                if proc.poll() is not None:
                    break
                if simdi - son_bildirim >= heartbeat_s:
                    print(f"    [sd-cli] calisiyor... ({simdi - t0:.0f} sn)", file=out, flush=True)
                    son_bildirim = simdi
            if stall_timeout_s is not None and stall_timeout_s > 0 and (simdi - son_ilerleme) >= stall_timeout_s:
                lf.write(f"\n[BEKCI] ilerleme yok ({stall_timeout_s:.1f} sn); surec grubu sonlandiriliyor.\n")
                lf.flush()
                _surec_agaci.agaci_durdur(proc.pid, bekle_sn=1.5)
                try:
                    proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                raise Takildi(stall_timeout_s)
        if buf:
            kalan = buf.decode("utf-8", errors="replace")
            lf.write(kalan + ("\n" if not kalan.endswith("\n") else ""))
            lf.flush()
            temiz = kalan.strip()
            if temiz and _ILERLEME_RE.search(temiz) and temiz != son_satir:
                print(f"    [sd-cli] {temiz}", file=out, flush=True)
    return proc.wait()


def gpu_mesgul():
    r = subprocess.run(["pgrep", "-f", "sd-cli -M vid_gen"], capture_output=True, text=True)
    return bool(r.stdout.strip())


def kapi_olc(video, kare):
    if not VT_PY.exists() or not DIKIS.exists():
        return "CALISMADI", "", "", ""
    r = subprocess.run([str(VT_PY), "-I", str(DIKIS), str(video)], capture_output=True, text=True)
    m = re.search(r"kare=(\d+) gurultu=([0-9.]+).*orta akis=([0-9.]+)", r.stdout)
    if r.returncode in (3, 6) or not m:
        return "CALISMADI", "", "", ""
    olc, gur, ak = int(m.group(1)), float(m.group(2)), float(m.group(3))
    sinif = red_sinifi(olc, kare, gur, ak)
    return ("RED" if sinif else "GECTI"), f"{gur:.2f}", f"{ak:.2f}", sinif


def diyalog_kapisi(film, secili, dry_run, atla):
    """VO'su plana sigmayan cekimi durdurur (cikis 3); dry-run uyarir, `atla` gerekcesi kaydedilip gecilir."""
    sorun = _diyalog_kilidi.cekim_on_kontrol_sorunu(film, secili)
    if not sorun:
        return
    if dry_run:
        print(f"DIYALOG ZAMANLAMASI (dry-run, cekimde durdurur): {sorun}.", file=sys.stderr)
        return
    if atla and str(atla).strip():
        _diyalog_kilidi.atlama_kaydet(film, sorun, atla)
        print(f"DIYALOG ZAMANLAMASI yonetmen gerekcesiyle gecildi ({atla}): {sorun}.", file=sys.stderr)
        return
    hata(f"DIYALOG ZAMANLAMASI: {sorun}. Gerekirse yonetmen --diyalog-atla GEREKCE ile gecer.", 3)


# Hata sayilmayan cekim cikislari: 2 = DUR dosyasiyla temiz durus, 5 = en az bir take RED (cekim bitti).
CIKIS_SONUCLARI = {2: "durduruldu", 5: "tamam_red"}


def devirle_calistir(kos, film, bellek_devri, esik_gb):
    """Cekim dongusunu calistirir; `bellek_devri` aciksa MLX modellerini once bosaltip sonra geri yukler.
    Bosaltmadan SONRA bos RAM yeniden olculur; hala esik altindaysa cekim baslamaz (cikis 3, BELLEK atlanamaz)."""
    if not bellek_devri:
        return kos()

    def bellek_denetimli_kos():
        sorunlar = [
            x for x in (
                _kapi.bos_ram_sorunu(_kapi.bos_ram_gb(), _kapi.h3_bos_ram_esigi()),
                bellek_baskisi_sorunu(),
            )
            if x
        ]
        _kapi.uygula(film, "BELLEK", "; ".join(sorunlar), False, None, "cekim --bellek-devri")
        return kos()

    try:
        return _bellek_devri.devir(bellek_denetimli_kos, film=film, esik_gb=esik_gb,
                                   cikis_sonuclari=CIKIS_SONUCLARI)
    except _bellek_devri.BellekDevriHatasi as exc:
        hata(f"BELLEK DEVRI: {exc}", 3)


def bellek_devri_gerekli(film, plan, takes, istendi):
    """Cekilecek take yoksa ya da DUR varsa GPU isi baslamaz; MLX modelleri bosuna bosaltilmaz."""
    if not istendi:
        return False
    if not [p for p in plan if not _take_mp4_gecerli(takes / f"{p['take']}.mp4")]:
        print("Bellek devri atlandi: cekilecek take yok.")
        return False
    if (film / "04_cekim" / "DUR").exists():
        print("Bellek devri atlandi: DUR var.")
        return False
    return True


def _olcum_hata_ozeti(rc, log_metni, raw, hedef_kare=None, *, olculen_kare=None):
    if "retrying with temporal tiling" in log_metni:
        return "temporal tiling fallback: gecersiz cikti"
    if "Insufficient Memory" in log_metni or "OutOfMemory" in log_metni:
        return "OOM (Insufficient Memory)"
    if rc != 0:
        for satir in reversed(log_metni.splitlines()):
            s = satir.strip()
            if s and ("[E]" in s or "error" in s.lower()):
                return s[:180]
        return f"sd-cli cikis {rc}"
    if not raw.exists() or raw.stat().st_size == 0:
        return "cikti dosyasi olusmadi veya bos"
    kare_n = kare_say(raw) if olculen_kare is None else olculen_kare
    if kare_n is None or kare_n <= 0:
        return "cikti video akisi dogrulanamadi (bozuk video veya ffprobe okuyamadi)"
    if hedef_kare is not None:
        hedef = int(hedef_kare)
        if kare_n < hedef:
            return f"eksik kare uretildi: beklenen {hedef}, olculen {kare_n}"
        if kare_n > hedef:
            return f"fazla kare (supheli cikti): beklenen {hedef}, olculen {kare_n}"
    return ""


def _olcum_mevcut_oku(cikti_yol):
    """Mevcut olcum JSON dosyasini guvenli okur (yoksa veya bozuksa bos sozluk)."""
    p = Path(cikti_yol)
    if not p.is_file():
        return {}
    try:
        veri = json.loads(p.read_text(encoding="utf-8"))
        return veri if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def _olcum_artimli_kaydet(cikti_yol, katman, mod, kayit, *, guvenli_mod=False):
    """Her kare sonucu tamamlaninca mevcut diger katman/mod kayitlarini koruyarak atomik yazar."""
    cikti_yol = Path(cikti_yol)
    eski = _olcum_mevcut_oku(cikti_yol)
    eski_olcumler = [o for o in (eski.get("olcumler") or []) if isinstance(o, dict)]
    eski_katmanlar = eski.get("katmanlar") if isinstance(eski.get("katmanlar"), dict) else {}
    eski_katmanlar_oran = eski.get("katmanlar_oran") if isinstance(eski.get("katmanlar_oran"), dict) else {}

    olcum_modu = "guvenli" if guvenli_mod else "standart"
    hedef_anahtar = olcum_katman_anahtari(katman, guvenli_mod)
    taban_w, taban_h = _katman_boyutu(katman, "16:9")

    kayit_w = int(kayit.get("w") or taban_w)
    kayit_h = int(kayit.get("h") or taban_h)
    kayit_oran = _oran_norm(kayit.get("oran"))
    kayit_girdi = str(kayit.get("girdi_tipi") or kayit.get("mod") or mod).strip().lower()
    kayit_modu = olcum_modu_norm(kayit.get("olcum_modu"), varsayilan=olcum_modu)
    kayit_norm = {
        **kayit,
        "mod": kayit_girdi,
        "girdi_tipi": kayit_girdi,
        "olcum_modu": kayit_modu,
        "oran": kayit_oran,
        "w": kayit_w,
        "h": kayit_h,
        "cozunurluk": f"{kayit_w}x{kayit_h}",
    }

    katmanlar = katman_tablosu(olcum_yolu=cikti_yol, guvenli_mod=False)
    for k, v in eski_katmanlar.items():
        if k not in katmanlar and isinstance(v, dict):
            katmanlar[k] = dict(v)

    if hedef_anahtar not in katmanlar:
        katmanlar[hedef_anahtar] = dict(katman_tablosu(olcum_yolu=cikti_yol, guvenli_mod=guvenli_mod)[katman])

    katmanlar_oran = {k: dict(v) for k, v in eski_katmanlar_oran.items() if isinstance(v, dict)}
    tum_olcumler = [*eski_olcumler, kayit_norm]

    def _gecerli_olcum_kare(o, *, aranan_w, aranan_h, aranan_oran):
        if o.get("basarili") is not True or o.get("katman") != katman or o.get("kare") is None:
            return None
        if not _olcum_provenance_uyumlu(
            o,
            w=aranan_w,
            h=aranan_h,
            oran=aranan_oran,
            olcum_modu=olcum_modu,
            girdi_tipi=mod,
        ):
            return None
        try:
            hedef_k = int(o["kare"])
        except (TypeError, ValueError):
            return None
        if o.get("olculen_kare") is not None:
            try:
                if int(o["olculen_kare"]) != hedef_k:
                    return None
            except (TypeError, ValueError):
                return None
        return hedef_k

    kanonik_uyumlu = _olcum_provenance_uyumlu(
        kayit_norm,
        w=taban_w,
        h=taban_h,
        oran="16:9",
        olcum_modu=olcum_modu,
        girdi_tipi=mod,
    )

    if kayit_norm.get("basarili") is True and kanonik_uyumlu:
        kare_val = int(kayit_norm["kare"])
        eslesen = [
            k for o in tum_olcumler
            if (k := _gecerli_olcum_kare(o, aranan_w=taban_w, aranan_h=taban_h, aranan_oran="16:9")) is not None
        ]
        en_yuksek = max(eslesen) if eslesen else kare_val
        eski_hedef = eski_katmanlar.get(hedef_anahtar)
        if (
            isinstance(eski_hedef, dict)
            and kanit_norm(eski_hedef.get("kanit")) == "olculdu"
            and _olcum_provenance_uyumlu(eski_hedef, w=taban_w, h=taban_h, oran="16:9", olcum_modu=olcum_modu)
        ):
            try:
                eski_val = int(eski_hedef.get(mod) or 0)
                if eski_val > 0 and not any(
                    _gecerli_olcum_kare(o, aranan_w=taban_w, aranan_h=taban_h, aranan_oran="16:9") is not None
                    for o in eski_olcumler
                ):
                    en_yuksek = max(en_yuksek, eski_val)
            except (TypeError, ValueError):
                pass
        elif not guvenli_mod and kanit_norm(KATMAN[katman].get("kanit")) == "olculdu":
            en_yuksek = max(en_yuksek, int(KATMAN[katman].get(mod) or 0))
        mevcut_prov = dict(katmanlar[hedef_anahtar].get("provenance") or {})
        mevcut_prov[mod] = {
            "cozunurluk": f"{taban_w}x{taban_h}",
            "oran": "16:9",
            "olcum_modu": olcum_modu,
            "girdi_tipi": mod,
            "kare": en_yuksek,
        }
        katmanlar[hedef_anahtar] = {
            **katmanlar[hedef_anahtar],
            "w": taban_w,
            "h": taban_h,
            "oran": "16:9",
            "cozunurluk": f"{taban_w}x{taban_h}",
            mod: en_yuksek,
            "kanit": "olculdu",
            "olcum_modu": olcum_modu,
            "provenance": mevcut_prov,
        }
    elif kayit_norm.get("basarili") is True:
        # Farkli oran/cozunurluk (orn. 21:9 1152x480): ortak 16:9 tavanini ASLA artirmaz, kendi anahtarina yazilir
        o_anahtar = _olcum_oran_anahtari(katman, kayit_oran, kayit_w, kayit_h, guvenli_mod)
        kare_val = int(kayit_norm["kare"])
        eslesen_oran = [
            k for o in tum_olcumler
            if (k := _gecerli_olcum_kare(o, aranan_w=kayit_w, aranan_h=kayit_h, aranan_oran=kayit_oran)) is not None
        ]
        en_yuksek_oran = max(eslesen_oran) if eslesen_oran else kare_val
        taban_oran = dict(katmanlar_oran.get(o_anahtar) or {
            "w": kayit_w,
            "h": kayit_h,
            "oran": kayit_oran,
            "cozunurluk": f"{kayit_w}x{kayit_h}",
            "budget": GUVENLI_MOD_CHUNK_BUDGET if guvenli_mod else KATMAN[katman]["budget"],
            "t2v": int(KATMAN[katman]["t2v"]),
            "i2v": int(KATMAN[katman]["i2v"]),
            "kanit": "olculmedi",
            "olcum_modu": olcum_modu,
        })
        mevcut_prov = dict(taban_oran.get("provenance") or {})
        mevcut_prov[mod] = {
            "cozunurluk": f"{kayit_w}x{kayit_h}",
            "oran": kayit_oran,
            "olcum_modu": olcum_modu,
            "girdi_tipi": mod,
            "kare": en_yuksek_oran,
        }
        katmanlar_oran[o_anahtar] = {
            **taban_oran,
            "w": kayit_w,
            "h": kayit_h,
            "oran": kayit_oran,
            "cozunurluk": f"{kayit_w}x{kayit_h}",
            mod: en_yuksek_oran,
            "kanit": "olculdu",
            "olcum_modu": olcum_modu,
            "provenance": mevcut_prov,
        }
    else:
        katmanlar[hedef_anahtar] = {
            **katmanlar[hedef_anahtar],
            "olcum_modu": olcum_modu,
        }

    sonuc = {
        "surum": 1,
        "guncelleme": datetime.datetime.now().isoformat(timespec="seconds"),
        "katmanlar": katmanlar,
        "olcumler": tum_olcumler,
    }
    if katmanlar_oran:
        sonuc["katmanlar_oran"] = katmanlar_oran
    _ortak.json_yaz(cikti_yol, sonuc)
    return sonuc


def olcum_calistir(film, sl, cont, shots, a):
    """Tek kisa plan uzerinde verilen kare sayilarini olcer ve KATMAN kanit JSON'unu artimli atomik yazar."""
    guvenli_mod = bool(getattr(a, "guvenli_mod", False))
    olcum_modu = "guvenli" if guvenli_mod else "standart"
    hedef_anahtar = olcum_katman_anahtari(a.katman, guvenli_mod)
    oran = _oran_norm(sl.get("aspect") or sl.get("aspect_ratio"))
    kt = katman_coz(a.katman, oran, guvenli_mod=guvenli_mod)
    cozunurluk = f"{kt['w']}x{kt['h']}"
    kare_listesi = olcum_karelerini_coz(a.kare, a.katman)
    shot = shots[0]
    cikti_yol = Path(a.cikti).expanduser() if a.cikti else olcum_dosya_yolu()
    for item in kare_listesi:
        if item["yuvarlandi"]:
            print(f"UYARI: {item['istenen_kare']} kare 17k+5 izgarasinda degil -> {item['kare']} kareye yuvarlandi.")
    mod = "i2v" if shot.get("keyframe") and (film / shot["keyframe"]).is_file() else "t2v"
    print(
        f"Olcum: {film.name} | plan: {shot['id']} | katman: {hedef_anahtar} ({cozunurluk}, {oran}, {mod}, {olcum_modu}) | "
        f"kareler: {', '.join(str(x['kare']) for x in kare_listesi)} | cikti: {cikti_yol}"
    )
    if a.dry_run:
        return

    engel = bolge_kapisi(sl)
    if engel:
        hata(f"BOLGE/LISANS KAPISI: {engel}.", 3)
    for p in (SD_CLI, MODEL):
        if not p.exists():
            hata(f"VideoTurko kurulu degil: {p}")
    if gpu_mesgul():
        hata("baska bir sd-cli calisiyor; ayni anda tek GPU isi.")

    olcum_dir = film / "04_cekim" / "olcum"
    olcum_dir.mkdir(parents=True, exist_ok=True)
    prompt = prompt_kur(shot, cont, film=film)
    pfile = olcum_dir / f"{shot['id']}__olcum_prompt.txt"
    pfile.write_text(prompt + "\n", encoding="utf-8")

    init_png = None
    if mod == "i2v":
        init_png = olcum_dir / f"{shot['id']}__olcum_init.png"
        kare_hazirla((film / shot["keyframe"]).resolve(), init_png, kt["w"], kt["h"])

    basarili_var = False
    for item in kare_listesi:
        kare = item["kare"]
        durum = sistem_bellek_durumu()
        baski = bellek_baskisi_sorunu(durum)
        if baski:
            neden = f"bellek siniri ({baski})"
            kayit = {
                "zaman": datetime.datetime.now().isoformat(timespec="seconds"),
                "film": film.name,
                "shot": shot["id"],
                "katman": a.katman,
                "katman_anahtar": hedef_anahtar,
                "mod": mod,
                "girdi_tipi": mod,
                "olcum_modu": olcum_modu,
                "guvenli_mod": guvenli_mod,
                "oran": oran,
                "w": kt["w"],
                "h": kt["h"],
                "cozunurluk": cozunurluk,
                "kare": kare,
                "istenen_kare": item["istenen_kare"],
                "olculen_kare": None,
                "basarili": False,
                "sure_sn": 0.0,
                "tepe_rss_gb": 0.0,
                "tepe_wired_gb": round(float(durum.get("wired_gb") or 0.0), 2),
                "tepe_compressed_gb": round(float(durum.get("compressed_gb") or 0.0), 2),
                "tepe_swap_gb": round(float(durum.get("swap_used_gb") or 0.0), 2),
                "hata": neden,
                "neden": neden,
            }
            _olcum_artimli_kaydet(cikti_yol, a.katman, mod, kayit, guvenli_mod=guvenli_mod)
            print(
                f"  [{hedef_anahtar} {kare} kare] BELLEK SINIRI ({baski}); "
                "daha buyuk karelere gecilmeden durduruldu."
            )
            break

        raw = olcum_dir / f"{shot['id']}__{hedef_anahtar}__{kare}k.avi"
        logf = olcum_dir / f"{shot['id']}__{hedef_anahtar}__{kare}k.log"
        if raw.exists():
            raw.unlink()
        cmd = [
            str(SD_CLI), "-M", "vid_gen",
            "--diffusion-model", str(MODEL / "minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf"),
            "--llm", str(MODEL / "qwen3vl_32b_minimax_h3-Q4_K_M.gguf"),
            "--vae", str(MODEL / "minimax_h3_sol_vae_fp16.safetensors"),
            "--audio-vae", str(MODEL / "minimax_h3_audio_vae_fp32.safetensors"),
            "--prompt-file", str(pfile),
            "-W", str(kt["w"]), "-H", str(kt["h"]), "--video-frames", str(kare), "--fps", str(FPS),
            *adim_argv(a.adim),
            "--rng", "cpu", "--seed", str(int(a.seed.split(",")[0]) if a.seed else 42),
            *sd_mod_argv(kt, guvenli_mod=guvenli_mod),
            "--compression-quality", "100", "-o", str(raw),
        ]
        if init_png:
            cmd += ["--init-img", str(init_png)]

        tepe = {
            "wired_gb": float(durum.get("wired_gb") or 0.0),
            "compressed_gb": float(durum.get("compressed_gb") or 0.0),
            "swap_used_gb": float(durum.get("swap_used_gb") or 0.0),
        }

        def _bellek_ornek():
            d = sistem_bellek_durumu()
            tepe["wired_gb"] = max(tepe["wired_gb"], float(d.get("wired_gb") or 0.0))
            tepe["compressed_gb"] = max(tepe["compressed_gb"], float(d.get("compressed_gb") or 0.0))
            tepe["swap_used_gb"] = max(tepe["swap_used_gb"], float(d.get("swap_used_gb") or 0.0))

        t0 = time.monotonic()
        rc = sd_cli_calistir(["/usr/bin/time", "-l"] + cmd, logf, bellek_ornek_cb=_bellek_ornek)
        sure_sn = round(time.monotonic() - t0, 2)
        _bellek_ornek()

        log_metni = logf.read_text(encoding="utf-8", errors="replace") if logf.exists() else ""
        olculen_kare = kare_say(raw) if (rc == 0 and raw.exists() and raw.stat().st_size > 0) else None
        hata_metni = _olcum_hata_ozeti(rc, log_metni, raw, hedef_kare=kare, olculen_kare=olculen_kare)
        basarili = not hata_metni
        if basarili:
            basarili_var = True
        rss_gb = _log_tepe_rss_gb(log_metni)
        if raw.exists():
            raw.unlink()

        kayit = {
            "zaman": datetime.datetime.now().isoformat(timespec="seconds"),
            "film": film.name,
            "shot": shot["id"],
            "katman": a.katman,
            "katman_anahtar": hedef_anahtar,
            "mod": mod,
            "girdi_tipi": mod,
            "olcum_modu": olcum_modu,
            "guvenli_mod": guvenli_mod,
            "oran": oran,
            "w": kt["w"],
            "h": kt["h"],
            "cozunurluk": cozunurluk,
            "kare": kare,
            "istenen_kare": item["istenen_kare"],
            "olculen_kare": olculen_kare,
            "basarili": basarili,
            "sure_sn": sure_sn,
            "tepe_rss_gb": rss_gb,
            "tepe_wired_gb": round(tepe["wired_gb"], 2),
            "tepe_compressed_gb": round(tepe["compressed_gb"], 2),
            "tepe_swap_gb": round(tepe["swap_used_gb"], 2),
            "hata": hata_metni,
            "neden": hata_metni,
        }
        _olcum_artimli_kaydet(cikti_yol, a.katman, mod, kayit, guvenli_mod=guvenli_mod)
        durum_str = "BASARILI" if basarili else f"HATA ({hata_metni})"
        print(
            f"  [{hedef_anahtar} {kare} kare] {durum_str} | {sure_sn:.1f} sn | "
            f"RSS {rss_gb:.2f} GB | wired {kayit['tepe_wired_gb']:.1f} GB | swap {kayit['tepe_swap_gb']:.1f} GB"
        )

    print(f"Olcum JSON yazildi: {cikti_yol}")
    if not basarili_var:
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film", help="film klasoru (Filmler/<slug>)")
    ap.add_argument("--katman", default="taslak", choices=sorted(KATMAN))
    ap.add_argument("--sadece", help="virgulle cekim id'leri")
    ap.add_argument("--oncelik", help="virgulle oncelikler (HERO,ESSENTIAL,SUPPORT,RECOVERY,OPTIONAL)")
    ap.add_argument("--seed", help="virgulle seed listesi (cekimin seeds alanini ezer)")
    ap.add_argument("--secilenler", action="store_true", help="yalniz taslakta SECILDI take'i olan cekimler")
    ap.add_argument("--zorla", action="store_true", help="olculmemis kare tavanini asmaya izin ver")
    ap.add_argument("--adim", type=int, default=ADIM_VARSAYILAN, choices=ADIM_SECENEK,
                    help="adim on ayari (varsayilan 6 [olculdu]; 4 yalniz taslak, 8 [denenmedi])")
    ap.add_argument("--kapi-atla", metavar="GEREKCE", help="kapiyi yonetmenin acik gerekcesiyle atla; onaylar.json ve durum raporuna yazilir")
    ap.add_argument("--yeniden-dene", type=int, default=_kurtarma.MAX_DENEME, choices=range(0, _kurtarma.MAX_DENEME + 1),
                    metavar="N", help="basarisiz/RED take icin kurtarma (minimal-diff) deneme sayisi, 0-3 (varsayilan 3; 0 kapatir)")
    ap.add_argument("--diyalog-atla", metavar="GEREKCE",
                    help="VO'su plana sigmayan cekimi yonetmen gerekcesiyle gec (06_ses/diyalog_kilidi.json'a yazilir)")
    ap.add_argument("--bellek-devri", action="store_true",
                    help="cekimden once MLX-Serve modellerini bosalt, bitince geri yukle (00_proje/bellek_devri.json)")
    ap.add_argument("--olcum", action="store_true",
                    help="tek kisa plan uzerinde katman kare tavanini olc ve JSON kanitina yaz")
    ap.add_argument("--kare", help="--olcum icin virgulle kare listesi (orn. 97,121,145; 17k+5 izgarasina oturtulur)")
    ap.add_argument("--cikti", help="--olcum cikti JSON yolu (varsayilan configs/h3-katman-olcum.json)")
    ap.add_argument("--takilma-dk", type=float, default=None,
                    help="sd-cli ilerlemesi N dakika degismezse sureci kes (varsayilan 10 dk; 0 kapatir)")
    ap.add_argument("--hata-durdur", action="store_true",
                    help="bir plan HATA verirse sonraki planlara gecmeden kuyrugu durdur")
    ap.add_argument("--guvenli-mod", action="store_true",
                    help="dusuk bellekli TAM_METAL=0 modu (CPU offload, te=cpu, attn_chunk_budget=0.03)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if adim_sorunu(a.adim, a.katman):
        hata(adim_sorunu(a.adim, a.katman), 2)

    film = _ortak.film_yolu(a.film)
    sl_yol, cont_yol = film / "03_previz" / "shotlist.json", film / "continuity.json"
    for p in (sl_yol, cont_yol):
        if not p.exists():
            hata(f"bulunamadi: {p} (once film_baslat.py)")
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    cont = json.loads(cont_yol.read_text(encoding="utf-8"))
    kt = katman_coz(a.katman, sl.get("aspect") or sl.get("aspect_ratio"), guvenli_mod=bool(a.guvenli_mod))
    log = take_log_oku(film)
    sl = {**sl, "shots": [*sl.get("shots", []), *pickup_planlari(film, sl.get("shots", []))]}

    diger = sorted({s.get("engine") for s in sl.get("shots", []) if s.get("engine", _ortak.varsayilan_motor()) not in ("h3", "kod", "still")})
    if diger:
        print(f"Not: {', '.join(diger)} motorlu cekimler motor.py ile cekilir: "
              f"python3 {_ortak.SCRIPTS / 'motor.py'} {film} --motor <ad>")
    shots = [s for s in sl.get("shots", []) if s.get("engine", _ortak.varsayilan_motor()) == "h3"]
    if a.sadece:
        ids = {x.strip() for x in a.sadece.split(",")}
        bilinmeyen = ids - {s["id"] for s in shots}
        if bilinmeyen:
            hata(f"shotlist'te engine=h3 olarak yok: {', '.join(sorted(bilinmeyen))}")
        shots = [s for s in shots if s["id"] in ids]
    if a.oncelik:
        op = {x.strip().upper() for x in a.oncelik.split(",")}
        shots = [s for s in shots if str(s.get("priority", "")).upper() in op]
    if a.secilenler:
        shots = [s for s in shots if secili_take(log, s["id"], "taslak")]
    if not shots:
        print("Calisacak H3 cekimi yok (filtreleri kontrol et).")
        return
    if a.olcum:
        olcum_calistir(film, sl, cont, shots, a)
        return

    engel = bolge_kapisi(sl)
    if engel:
        print(f"BOLGE/LISANS KAPISI: {engel}.", file=sys.stderr)
        print("H3 yerine kod, still veya lisansi uygun bir bulut motoru kullan; ya da brief'i netlestir.", file=sys.stderr)
        if not a.dry_run:
            sys.exit(3)
        print("(dry-run: plan yine de gosteriliyor)\n")
    _kapi.uygula(film, "BRIEF", _kapi.brief_sorunu(film), a.dry_run, a.kapi_atla, "cekim")
    # 2.4.0 kapilari (_kapi.py): storyboard onayi, kilitte RED take, MLX-Serve bellegi
    sb_blok, sb_uyari = _kapi.storyboard_sorunu_kipe_gore(film)
    if sb_uyari:
        print(f"STORYBOARD UYARISI (otomatik kip, cekim durmaz): {sb_uyari}.", file=sys.stderr)
    _kapi.uygula(film, "STORYBOARD", sb_blok, a.dry_run, a.kapi_atla, "cekim")
    secili = {s["id"] for s in shots}
    _kapi.uygula(film, "NIYET", _kapi.niyet_sorunu(film, secili), a.dry_run, a.kapi_atla, "cekim",
                 en_az=_kapi.NIYET_SURUM)
    _kapi.uygula(film, "BITIS KARESI", _kapi.bitis_karesi_sorunu(film, secili), a.dry_run, a.kapi_atla, "cekim",
                 en_az=_kapi.NIYET_SURUM)
    kf_kontrol, kf_kayit = _kapi.keyframe_sorunu_kademeli(film, secili)
    _kapi.uygula(film, "KEYFRAME KONTROL", kf_kontrol, a.dry_run, a.kapi_atla, "cekim")
    _kapi.uygula(film, "KEYFRAME", kf_kayit, a.dry_run, a.kapi_atla, "cekim")
    diyalog_kapisi(film, secili, a.dry_run, a.diyalog_atla)
    if a.katman == "kilit":
        _kapi.uygula(film, "RED TAKE", _kapi.red_secim_sorunu(log, {s["id"] for s in shots}),
                     a.dry_run, a.kapi_atla, "cekim kilit")
    esik = float(_ortak.ayarlar().get("h3_mlx_rss_gb_max", _kapi.MLX_RSS_GB_MAX))
    if a.bellek_devri:
        print("BELLEK: --bellek-devri acik; MLX modelleri cekimden hemen once bosaltilip bitince geri yuklenecek.")
    else:
        bellek_sorun = "; ".join(
            x for x in (
                _kapi.bellek_sorunu(_kapi.mlx_rss_gb(), _kapi.bos_ram_gb(), esik, _kapi.h3_bos_ram_esigi()),
                bellek_baskisi_sorunu(),
            )
            if x
        )
        _kapi.uygula(film, "BELLEK", bellek_sorun, a.dry_run, a.kapi_atla, "cekim")

    if not a.dry_run:
        for p in (SD_CLI, MODEL):
            if not p.exists():
                hata(f"VideoTurko kurulu degil: {p}")
        if gpu_mesgul():
            hata("baska bir sd-cli calisiyor; ayni anda tek GPU isi.")

    shots = _zincir_sirala(shots)
    plan = []
    tum_planlar = {x.get("id"): x for x in sl.get("shots", []) if isinstance(x, dict)}
    onceden = set()   # bu kosuda daha once cekilecek planlar: zincir onlarin bu kosudaki take'inden devam eder
    for s in shots:
        init_kaynak = None
        if s.get("chain_from"):
            onceki = _zincir_kaynak_take(film, log, s["chain_from"], a.katman)
            if onceki is None and a.dry_run:
                onceki = secili_take(log, s["chain_from"], a.katman) or secili_take(log, s["chain_from"])
            if onceki and (s["chain_from"] not in onceden or str(onceki.get("karar") or "").strip().upper() == "SECILDI"):
                init_kaynak = ("zincir", onceki["take"])
            elif s["chain_from"] in onceden:
                init_kaynak = ("zincir_kosu", s["chain_from"])
            elif onceki:
                init_kaynak = ("zincir", onceki["take"])
            elif not a.dry_run:
                hata(f"{s['id']}: chain_from={s['chain_from']} icin gecerli SECILDI/GECTI take yok ve bu kosuda once cekilmiyor; "
                     "once o plani cek ya da take sec (take-log karar).")
            else:
                init_kaynak = ("zincir", f"<{s['chain_from']} SECILDI take>")
        elif s.get("keyframe"):
            kf = (film / s["keyframe"]).resolve()
            if not kf.exists() and not a.dry_run:
                hata(f"{s['id']}: keyframe yok: {kf}")
            init_kaynak = ("keyframe", str(kf))
            if not a.dry_run:
                kilit_keyframe_kontrol(a.katman, init_kaynak, a.zorla)
        end_kaynak = None
        if s.get("end_keyframe"):
            ekf = (film / s["end_keyframe"]).resolve()
            if not ekf.exists() and not a.dry_run:
                hata(f"{s['id']}: end_keyframe yok: {ekf}")
            end_kaynak = ("end_keyframe", str(ekf))
            if not a.dry_run:
                kilit_keyframe_kontrol(a.katman, end_kaynak, a.zorla)
        pp = parca_plani(s, kt, init=bool(init_kaynak), zorla=a.zorla, katman=a.katman)
        kare, uyari = pp["gercek_kare"], pp["uyari"]
        kuyruk_s = kuyruk_suresi(s)
        kuyruk_satiri = kuyruk_istemi(kuyruk_s, tum_planlar.get(s["chain_from"])) if kuyruk_s else ""
        prompt = prompt_kur(s, cont, film=film, ek_uzunluk=len(kuyruk_satiri) + 1 if kuyruk_s else 0)
        if kuyruk_s:
            prompt = prompt + "\n" + kuyruk_satiri
        h3_uzunluk_uyarisi(s["id"], prompt)
        ref = ref_girdi_ozeti(s, film, a.dry_run)
        kuyruk_ref = kuyruk_referansi(s)
        hash_kaynak = hash_kaynak_kur(prompt, end_kaynak, ref, kuyruk_s, kuyruk_ref)
        ph = hashlib.sha1(hash_kaynak.encode("utf-8")).hexdigest()[:7]
        seeds = [int(x) for x in a.seed.split(",")] if a.seed else otomatik_tohumlar_sec(s, log)
        onceden.add(s["id"])
        ref_mods = ref_mod_ozeti(s, cont)
        for seed in seeds:
            plan.append({"shot": s, "seed": seed, "kare": kare, "parcalar": pp["parca_kareleri"],
                         "parca_notu": pp["parca_notu"], "uyari": uyari, "prompt": prompt, "ph": ph,
                         "init": init_kaynak, "end": end_kaynak, "ref_mods": ref_mods, "ref": ref,
                         "kuyruk_s": kuyruk_s, "kuyruk_satiri": kuyruk_satiri, "kuyruk_ref": kuyruk_ref,
                         "take": take_adi(s["id"], a.katman, seed, ph, a.adim)})

    toplam = 0.0
    mod_etiket = f", {olcum_modu_norm(kt.get('olcum_modu'))}" if a.guvenli_mod else ""
    print(f"Film: {film.name} | oran: {sl.get('aspect', '16:9')} | katman: {a.katman} {kt['w']}x{kt['h']} [{kt['kanit']}{mod_etiket}] | {len(plan)} take\n")
    for p in plan:
        var = _take_mp4_gecerli(film / "04_cekim" / "takes" / f"{p['take']}.mp4")
        tah = 0 if var else parca_sure_tahmini(a.katman, p["parcalar"], bool(p["init"]), guvenli_mod=bool(a.guvenli_mod))
        toplam += tah
        durum = "VAR (atlanacak)" if var else f"~{tah / 60:.1f} dk"
        init = f" | baslangic: {p['init'][0]}" if p["init"] else ""
        if p.get("end"):
            init += f" -> bitis: {p['end'][0]}"
        ref = p.get("ref") or {}
        if ref.get("video") or ref.get("gorseller"):
            init += (f" | ref: video={'var' if ref.get('video') else 'yok'}, "
                     f"gorsel={len(ref.get('gorseller') or [])}")
        if p.get("kuyruk_ref"):
            init += f" | kuyruk ref: son {p['kuyruk_s']:g} sn"
        if p.get("parca_notu"):
            init += f" | {p['parca_notu']}"
        print(f"- {p['take']}: {p['kare']} kare ({p['kare'] / FPS:.2f} sn){init} | {durum}")
        if p["uyari"]:
            print(f"    UYARI: {p['uyari']}")
        if p.get("kuyruk_ref"):
            print("    UYARI: kuyruk referansi [denenmedi]: Ref2VA kare kodlamasi sureyi uzatir; tahmin bunu icermez.")
        if a.dry_run:
            print(f"    PROMPT: {p['prompt']}")
    min_dk, max_dk = sure_araligi_dk(toplam)
    print(f"\nToplam GPU tahmini: ~{min_dk:.1f} dk (RED yeniden cekim payiyla: ~{min_dk:.1f}-{max_dk:.1f} dk)")
    if not adim_olculdu(a.adim):
        print(f"Not: {a.adim} adim [denenmedi]; sure tahmini 6 adima goredir, gercek sure farkli cikar.")
    if a.dry_run:
        return

    d = {k: film / "04_cekim" / k for k in ("prompts", "raw", "takes", "sheets", "devir", "logs")}
    for x in d.values():
        x.mkdir(parents=True, exist_ok=True)
    red = 0
    kosu_take = {}    # plan id -> bu kosuda ilk cikan (ya da zaten var olan) take; zincir_kosu bunu kullanir
    olcumler = {}     # take -> {'kapi', 'sinif', 'gurultu', 'take'} (Faz 1.3 akilli yeniden deneme)

    def olcum(take, kapi):
        return olcumler.get(take) or {"kapi": kapi, "sinif": "genel" if kapi == "HATA" else "", "gurultu": "",
                                      "take": take}

    takilma_sn = ilerleme_zaman_asimi_sn(a.takilma_dk)

    def _sd_cmd(pfile_yol, kare_sayisi, raw_yol, seed_deger, init_gorsel, end_gorsel, ref_klasor, ref_gorseller):
        cmd = [str(SD_CLI), "-M", "vid_gen",
               "--diffusion-model", str(MODEL / "minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf"),
               "--llm", str(MODEL / "qwen3vl_32b_minimax_h3-Q4_K_M.gguf"),
               "--vae", str(MODEL / "minimax_h3_sol_vae_fp16.safetensors"),
               "--audio-vae", str(MODEL / "minimax_h3_audio_vae_fp32.safetensors"),
               "--prompt-file", str(pfile_yol),
               "-W", str(kt["w"]), "-H", str(kt["h"]), "--video-frames", str(kare_sayisi), "--fps", str(FPS),
               *adim_argv(a.adim),
               "--rng", "cpu", "--seed", str(seed_deger),
               *sd_mod_argv(kt, guvenli_mod=bool(a.guvenli_mod)),
               "--compression-quality", "100", "-o", str(raw_yol)]
        if init_gorsel:
            cmd += ["--init-img", str(init_gorsel)]
        if end_gorsel:
            cmd += ["--end-img", str(end_gorsel)]
        if ref_klasor or ref_gorseller:
            cmd += ref_argv(ref_klasor, ref_gorseller)
        return cmd

    def _take_sonrasi(p, raw, mp4, zincir_video, sure, not_parcalari):
        satir = {"zaman": datetime.datetime.now().isoformat(timespec="seconds"), "shot": p["shot"]["id"],
                 "katman": a.katman, "genislik": kt["w"], "yukseklik": kt["h"], "kare": p["kare"], "seed": p["seed"],
                 "prompt_hash": p["ph"], "baslangic_karesi": p["init"][0] if p["init"] else "",
                 "sure_sn": f"{sure:.0f}", "take": p["take"],
                 "not": "; ".join(x for x in not_parcalari if x)}
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vf", f"scale=iw:ih:{_ortak.REC709_DONUSUM}",
                        "-fps_mode", "passthrough", *_ortak.rec709_h264(14), "-c:a", "aac", "-b:a", "192k", str(mp4)], check=True)
        adim = max(1, p["kare"] // 8)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vf",
                        f"select='not(mod(n\\,{adim}))',scale=320:-2,tile=4x2", "-frames:v", "1", "-q:v", "3",
                        str(d["sheets"] / f"{p['take']}.jpg")], check=False)
        kapi, gur, ak, sinif = kapi_olc(raw, p["kare"])
        satir.update(kapi=kapi, gurultu=gur, orta_akis=ak, hata_sinifi=sinif)
        olcumler[p["take"]] = {"kapi": kapi, "sinif": sinif, "gurultu": gur, "take": p["take"]}
        if zincir_video:
            fark = gecis_farki(zincir_video, raw)
            satir["gecis_farki"] = "" if fark is None else f"{fark:.3f}"
            if fark is not None and fark > GECIS_ESIK:
                print(f"    UYARI: gecis farki {fark:.3f} (esik {GECIS_ESIK:g}): kesimde sicrama gorunebilir; paftaya bak.")
        take_log_yaz(film, satir)
        neden = f" [{sinif}]" if sinif else ""
        print(f"    {kapi}{neden} (gurultu={gur or '-'} orta_akis={ak or '-'}) {sure:.0f} sn -> takes/{mp4.name}")
        return kapi

    def cek_tek(p, etiket):
        "Tek take cek (gerekirse parcalari zincirleyip birlestirir); kapi sonucu (GECTI|RED) ya da HATA doner."
        parcalar = list(p.get("parcalar") or [p["kare"]])
        parca_etiketi = f" ({p['parca_notu']})" if p.get("parca_notu") else ""
        print(f"[{etiket}] {p['take']}: cekiliyor ({p['kare']} kare{parca_etiketi})...", flush=True)
        pfile = d["prompts"] / f"{p['shot']['id']}__p{p['ph']}.txt"
        pfile.write_text(p["prompt"] + "\n", encoding="utf-8")
        if p.get("ref_mods"):
            (d["prompts"] / f"{p['take']}__ref_mods.json").write_text(
                json.dumps({"take": p["take"], "shot": p["shot"]["id"], "ref_mods": p["ref_mods"]},
                           ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

        init_png = None
        zincir_video = None
        if p["init"]:
            ham = d["devir"] / f"{p['take']}__kaynak.png"
            if p["init"][0] == "zincir":
                onceki = p["init"][1]
                kaynak = d["raw"] / f"{onceki}.avi"
                if not kaynak.exists():
                    kaynak = d["takes"] / f"{onceki}.mp4"
                son_kare(kaynak, ham)
                zincir_video = kaynak
            else:
                shutil.copyfile(p["init"][1], ham)
            init_png = d["devir"] / f"{p['take']}__init.png"
            kare_hazirla(ham, init_png, kt["w"], kt["h"])

        end_png = None
        if p.get("end"):
            eham = d["devir"] / f"{p['take']}__end_kaynak.png"
            shutil.copyfile(p["end"][1], eham)
            end_png = d["devir"] / f"{p['take']}__end.png"
            kare_hazirla(eham, end_png, kt["w"], kt["h"])

        mp4 = d["takes"] / f"{p['take']}.mp4"
        raw = d["raw"] / f"{p['take']}.avi"
        logf = d["logs"] / f"{p['take']}.log"
        ref = p.get("ref") or {}
        ref_klasor = None
        if ref.get("video"):
            ref_klasor = ref_video_kareleri(ref["video"], d["devir"] / f"{p['take']}__refvideo", kt["w"], kt["h"])
        elif p.get("kuyruk_ref") and zincir_video:
            ref_klasor = ref_video_kareleri(zincir_video, d["devir"] / f"{p['take']}__kuyruk", kt["w"], kt["h"],
                                            son_s=p["kuyruk_s"])

        not_parcalari = [
            "" if adim_olculdu(a.adim) else f"adim={a.adim}",
            "guvenli-mod" if a.guvenli_mod else "",
            f"kuyruk_ref={p['kuyruk_s']:g}sn" if p.get("kuyruk_ref") else "",
            p.get("parca_notu") or "",
            p.get("uyari") or "" if not p.get("parca_notu") else "",
        ]
        t0 = time.time()
        parca_raws = []
        try:
            if len(parcalar) == 1:
                cmd = _sd_cmd(pfile, parcalar[0], raw, p["seed"], init_png, end_png, ref_klasor, ref.get("gorseller"))
                return _cek_ve_olc(p, cmd, raw, mp4, logf, zincir_video, t0, not_parcalari)

            for idx, pkare in enumerate(parcalar, 1):
                if idx > 1:
                    if (film / "04_cekim" / "DUR").exists():
                        print("DUR dosyasi bulundu: parca arasi temiz durdu.")
                        sys.exit(2)
                    baski = bellek_baskisi_sorunu()
                    if baski:
                        _kapi.uygula(film, "BELLEK", baski, False, None, "cekim parca-arasi")
                parca_raw = d["raw"] / f"{p['take']}__parca{idx:02d}.avi"
                parca_log = d["logs"] / f"{p['take']}__parca{idx:02d}.log"
                if idx == 1:
                    parca_pfile = pfile
                    parca_init = init_png
                else:
                    pham = d["devir"] / f"{p['take']}__parca{idx:02d}_kaynak.png"
                    son_kare(parca_raws[-1], pham)
                    parca_init = d["devir"] / f"{p['take']}__parca{idx:02d}_init.png"
                    kare_hazirla(pham, parca_init, kt["w"], kt["h"])
                    parca_pfile = d["prompts"] / f"{p['shot']['id']}__p{p['ph']}__parca{idx:02d}.txt"
                    parca_pfile.write_text(_devam_parcasi_istemi(p["prompt"], p["shot"]) + "\n", encoding="utf-8")
                parca_end = end_png if idx == len(parcalar) else None
                print(f"    [parca {idx}/{len(parcalar)}] {pkare} kare...", flush=True)
                cmd = _sd_cmd(parca_pfile, pkare, parca_raw, p["seed"], parca_init, parca_end,
                              ref_klasor if idx == 1 else None, ref.get("gorseller"))
                rc = sd_cli_calistir(["/usr/bin/time", "-l"] + cmd, parca_log, stall_timeout_s=takilma_sn)
                log_metni = parca_log.read_text(encoding="utf-8", errors="replace") if parca_log.exists() else ""
                if rc != 0 or not parca_raw.exists() or parca_raw.stat().st_size == 0:
                    satir = {"zaman": datetime.datetime.now().isoformat(timespec="seconds"), "shot": p["shot"]["id"],
                             "katman": a.katman, "genislik": kt["w"], "yukseklik": kt["h"], "kare": p["kare"],
                             "seed": p["seed"], "prompt_hash": p["ph"],
                             "baslangic_karesi": p["init"][0] if p["init"] else "",
                             "sure_sn": f"{time.time() - t0:.0f}", "take": p["take"], "kapi": "HATA",
                             "not": f"parca {idx}/{len(parcalar)} sd-cli cikis {rc}; log: {parca_log.name}"}
                    take_log_yaz(film, satir)
                    print(f"    HATA: parca {idx}/{len(parcalar)} sd-cli cikis kodu {rc}.")
                    return "HATA"
                if "retrying with temporal tiling" in log_metni:
                    satir = {"zaman": datetime.datetime.now().isoformat(timespec="seconds"), "shot": p["shot"]["id"],
                             "katman": a.katman, "genislik": kt["w"], "yukseklik": kt["h"], "kare": p["kare"],
                             "seed": p["seed"], "prompt_hash": p["ph"],
                             "baslangic_karesi": p["init"][0] if p["init"] else "",
                             "sure_sn": f"{time.time() - t0:.0f}", "take": p["take"], "kapi": "HATA",
                             "not": f"parca {idx}/{len(parcalar)} temporal tiling fallback: gecersiz cikti"}
                    take_log_yaz(film, satir)
                    print("HATA: logda 'retrying with temporal tiling': cikti gecersiz (bellek). Katmani/kareyi dusur.",
                          file=sys.stderr)
                    return "HATA"
                parca_raws.append(parca_raw)

            parcalari_birlestir(parca_raws, p["kare"], raw, fps=FPS)
            return _take_sonrasi(p, raw, mp4, zincir_video, time.time() - t0, not_parcalari)
        except Takildi as exc:
            yarim_birak([*parca_raws, raw, mp4])
            satir = {"zaman": datetime.datetime.now().isoformat(timespec="seconds"), "shot": p["shot"]["id"],
                     "katman": a.katman, "genislik": kt["w"], "yukseklik": kt["h"], "kare": p["kare"],
                     "seed": p["seed"], "prompt_hash": p["ph"],
                     "baslangic_karesi": p["init"][0] if p["init"] else "",
                     "sure_sn": f"{time.time() - t0:.0f}", "take": p["take"],
                     "kapi": "HATA", "hata_sinifi": "takildi",
                     "not": "; ".join(x for x in (*not_parcalari, exc.not_metni) if x)}
            take_log_yaz(film, satir)
            olcumler[p["take"]] = {"kapi": "HATA", "sinif": "takildi", "gurultu": "", "take": p["take"]}
            print(f"    HATA: {p['take']} {exc.not_metni}; surec grubu sonlandirildi.", file=sys.stderr, flush=True)
            return "HATA"
        except Durduruldu:
            kesilen_takeler.append(p["take"])
            yarim_birak([*parca_raws, raw, mp4])
            durduruldu_yaz(film, {"zaman": datetime.datetime.now().isoformat(timespec="seconds"),
                                  "shot": p["shot"]["id"], "katman": a.katman, "kare": p["kare"], "seed": p["seed"],
                                  "prompt_hash": p["ph"], "take": p["take"], "sure_sn": f"{time.time() - t0:.0f}"})
            print(f"    DURDURULDU: {p['take']} yarim kaldi; dosyalar .yarim uzantisiyla birakildi.", flush=True)
            raise

    def _cek_ve_olc(p, cmd, raw, mp4, logf, zincir_video, t0, not_parcalari):
        rc = sd_cli_calistir(["/usr/bin/time", "-l"] + cmd, logf, stall_timeout_s=takilma_sn)
        sure = time.time() - t0
        satir = {"zaman": datetime.datetime.now().isoformat(timespec="seconds"), "shot": p["shot"]["id"],
                 "katman": a.katman, "genislik": kt["w"], "yukseklik": kt["h"], "kare": p["kare"], "seed": p["seed"],
                 "prompt_hash": p["ph"], "baslangic_karesi": p["init"][0] if p["init"] else "",
                 "sure_sn": f"{sure:.0f}", "take": p["take"],
                 "not": "; ".join(x for x in not_parcalari if x)}
        log_metni = logf.read_text(encoding="utf-8", errors="replace")
        if rc != 0 or not raw.exists() or raw.stat().st_size == 0:
            satir.update(kapi="HATA", **{"not": f"sd-cli cikis {rc}; log: {logf.name}"})
            take_log_yaz(film, satir)
            print(f"    HATA: sd-cli cikis kodu {rc}. Son satirlar:\n" + "\n".join(log_metni.splitlines()[-12:]))
            return "HATA"
        if "retrying with temporal tiling" in log_metni:
            satir.update(kapi="HATA", **{"not": "temporal tiling fallback: gecersiz cikti"})
            take_log_yaz(film, satir)
            print("HATA: logda 'retrying with temporal tiling': cikti gecersiz (bellek). Katmani/kareyi dusur.",
                  file=sys.stderr)
            return "HATA"
        return _take_sonrasi(p, raw, mp4, zincir_video, sure, not_parcalari)

    yedekli = 0
    hatali = 0
    kesilen_takeler = []        # SIGTERM take ortasinda geldiyse kesilen take adlari

    def kos():
        nonlocal red, yedekli, hatali
        for i, p in enumerate(plan, 1):
            if (film / "04_cekim" / "DUR").exists():
                print("DUR dosyasi bulundu: kuyruk temiz durdu.")
                sys.exit(2)
            mp4 = d["takes"] / f"{p['take']}.mp4"
            if _take_mp4_gecerli(mp4):
                kosu_take.setdefault(p["shot"]["id"], p["take"])
                print(f"[{i}/{len(plan)}] {p['take']}: var, atlandi")
                continue
            ara_baski = bellek_baskisi_sorunu()
            if ara_baski:
                _kapi.uygula(film, "BELLEK", ara_baski, False, None, "cekim plan-arasi")
            if p["init"] and p["init"][0] == "zincir_kosu":
                kaynak_take = kosu_take.get(p["init"][1])
                if not kaynak_take:
                    hata(f"{p['shot']['id']}: zincir kaynagi {p['init'][1]} bu kosuda cekilemedi; zincir kurulamadi.")
                p = {**p, "init": ("zincir", kaynak_take)}
            kapi = cek_tek(p, f"{i}/{len(plan)}")
            if kapi in ("RED", "HATA") and a.yeniden_dene > 0:
                def _dene(yeni_shot, n, p=p):
                    yp = plan_yeniden_kur(p, yeni_shot, cont, film)
                    print(f"    Kurtarma denemesi {n}/{a.yeniden_dene}: {yp['take']}")
                    sonuc = cek_tek(yp, f"{i}/{len(plan)} yeniden-{n}")
                    if sonuc == "GECTI":
                        kosu_take[p["shot"]["id"]] = yp["take"]
                    return olcum(yp["take"], sonuc)
                kur = akilli_yeniden_dene(p["shot"], olcum(p["take"], kapi), _dene, a.yeniden_dene)
                for adim_diff in kur["denemeler"]:
                    print(f"    {adim_diff['diff_ozeti']}")
                if kur["basarili"]:
                    kapi = "GECTI"
                else:
                    kapi = kur["son"].get("kapi") or kapi
                    if kur["yedek"]:
                        yedek_isaretle(film, kur["yedek"], "gürültü sınırın üstünde, yönetmen dailies'te karar versin")
                        print(f"    UYARI: {kur['uyari']}")
                        yedekli += 1
                        kapi = "YEDEK"         # RED sayimina girmez (cikis 5 degil)
                    else:
                        print(f"    {p['shot']['id']}: {len(kur['denemeler'])} kurtarma denemesi sonuc vermedi; "
                              f"kurtarma plani: sinema.py kurtarma oner {film.name} --shot {p['shot']['id']} "
                              "--hata genel --deneme 4")
            if kapi == "HATA":
                hatali += 1
                if a.hata_durdur:
                    sys.exit(1)
                continue
            if kapi == "RED":
                red += 1
            kosu_take.setdefault(p["shot"]["id"], p["take"])
            if kapi == "GECTI" and p["shot"].get("pickup_id"):
                _pickup.pickup_durum_guncelle(film, p["shot"]["pickup_id"], "uretildi")


        print("\nBitti. Paftalar: 04_cekim/sheets/ · karar icin take-log.csv 'karar' sutunu (SECILDI/YEDEK/RED).")
        if hatali:
            print(f"{hatali} plan HATA ile sonuclandi; take-log.csv ve logs/ klasorunu inceleyin.", file=sys.stderr)
            sys.exit(1)
        kod, uyari = kosu_sonu(red, yedekli)
        if uyari:
            print(uyari)
        if red:
            print(f"{red} take kalite kapisindan RED aldi: paftaya gozle bak (yogun dokuda yanlis alarm olabilir).")
        if kod:
            sys.exit(kod)

    durdurma_isleyicisi_kur()
    try:
        devirle_calistir(kos, film, bellek_devri_gerekli(film, plan, d["takes"], a.bellek_devri), esik)
    except Durduruldu:
        print(durdurma_mesaji(kesilen_takeler), file=sys.stderr)
        sys.exit(143)


if __name__ == "__main__":
    main()
