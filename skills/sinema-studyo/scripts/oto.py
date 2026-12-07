#!/usr/bin/env python3
"""sinema-studyo oto: 3 durakli otonom pilot ve adim-adim rehber durum makinesi.

  sinema.py oto durum  <film> [--json]
  sinema.py oto baslat <film> [--durak 1|2|3] [--dry-run] [--json]
  sinema.py oto adim   <film> [--onayla] [--not "..."] [--dry-run] [--json]
  sinema.py oto durdur <film> [--json]
  sinema.py oto devam  <film> [--durak 1|2|3] [--dry-run] [--json]

Yalniz mevcut sinema.py komutlarini sirayla calistirir; paralel uretim mantigi yazmaz.
Otomatik onaylar `--kaynak otomatik` ile kaydedilir. H3 lisans beyani (h3_lisans_kabul)
ve `--kapi-atla` pilot tarafindan ASLA kullanilmaz.
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
import subprocess
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
import _gecis  # noqa: E402
import _girdi_turu  # noqa: E402
import _kapi  # noqa: E402
import _karakter  # noqa: E402
import _karakter_yapilandir  # noqa: E402
import _kart_profil  # noqa: E402
import _kurtarma  # noqa: E402
import _pickup  # noqa: E402
import _plan_bagla  # noqa: E402
import _plan_ice  # noqa: E402
import _prompt_zengin  # noqa: E402  (H3 prompt zenginlestirme adimi)
import _uretim_kapilari  # noqa: E402
import _kart_oner  # noqa: E402
import _miks_kaynak  # noqa: E402
import _ses_gecis  # noqa: E402
import _mlx_istemci  # noqa: E402
import _oto_kritik  # noqa: E402
import _omurga_kapi  # noqa: E402  (A3: pilotun giris/cikis kapilari)
import _dogrulayici  # noqa: E402  (A6: look adimi look_belirli ile denetlenir)
import _stil  # noqa: E402
import _sureklilik  # noqa: E402
import _sureklilik_kalite  # noqa: E402
import _referans  # noqa: E402  (karakter sayfasi: tur kapisi onden panelde)
import _renk  # noqa: E402  (Faz A: renk katmani teslim adimlari)
import _tarif  # noqa: E402
import _tarif_denetim  # noqa: E402
import _uretim_durum  # noqa: E402  (KILIT 1 gecmisi: Studio ile ayni okuyucu)
from _ses_zaman import belirgin_tepe, ses_yeniden_yerlestir  # noqa: E402

VIDEO_UZANTI = frozenset({".mp4", ".mov", ".mkv"})
KATMAN_SECENEK = ("taslak", "orta", "kilit")
# Faz 1.5a (inceleme I1): H3 disi kalemler bitti, H3 cekimi yonetmenin lisans onayini bekliyor (hata degil).
LISANS_BEKLIYOR = "lisans_bekliyor"
LISANS_BEKLIYOR_UYARI = (
    "H3 çekimi bekliyor: H3 lisansı kabul edilmedi (h3_lisans_kabul onaylanmadı). "
    "H3 dışı planlar çekildi; Başlangıç ekranında lisansı kabul edin."
)
MUZIK_BEKLIYOR = "muzik_bekliyor"
MUZIK_BEKLIYOR_ONEK = "Müzik bekliyor:"
_MLX_ERISIM_ISARETLERI = (
    "mlx-serve'e ulasilamadi",
    "mlx-serve erisilemiyor",
    "mlx-serve'e erisilemiyor",
    "mlx-serve kapali",
    "mlx-serve acik mi",
    "connection refused",
    "failed to establish a new connection",
    "connectionerror",
    "urlopen error",
    "errno 61",
    "127.0.0.1:11234",
    "localhost:11234",
    "yerel ses/muzik sunucusu",
)
ADIM_SECENEK = (4, 6, 8)
BOYUT_SECENEK = ("1920x1080", "2560x1440", "3840x2160", "1080x1920", "1440x2560", "2160x3840")
DIKEY_ESLEME = {"1920x1080": "1080x1920", "2560x1440": "1440x2560", "3840x2160": "2160x3840"}
BOYUT_ETIKET = {"1920x1080": "1080p", "1080x1920": "1080p", "2560x1440": "1440p", "1440x2560": "1440p",
                "3840x2160": "4k", "2160x3840": "4k", "1920x804": "1080p", "3840x1608": "4k"}
KATMAN_DK = {"taslak": 1.7, "orta": 6.0, "kilit": 14.0}
GUVENLI_MOD_SURE_CARPANI = 1.6
# Durak 2 GPU tahmini (MLX): ACE-Step muzik adayi basina, ses efekti ve konusma (Kokoro) basina yaklasik dakika (F14)
MUZIK_ADAY_DK = 1.5
BLENDER_GENISLIK, BLENDER_YUKSEKLIK = 1280, 720     # demo/prova boyutu: hizli, temiz (LOOK=0)
BLENDER_EEVEE_SN_KARE = 0.8                         # blender_kopru.tahmin_dk ile ayni kaba olcut (1080p'de sn/kare)
SFX_EFEKT_DK = 0.3
SES_KONUSMA_DK = 0.2
# kurgu stili take puani: orta_akis bu degerde tavan yapar, hizli stil +, sakin stil - bu kadar puan alir
STIL_AKIS_TAVAN = 0.5
STIL_HAREKET_PUANI = 4.0
KATMAN_PUAN = {"kilit": 40.0, "blender": 38.0, "unity": 37.0, "harici": 35.0, "orta": 30.0, "kod": 25.0, "taslak": 10.0}
DURAK1_ADIMLAR = (
    "brief",
    "sinopsis",
    "sahneler",
    "senaryo",           # gecis 1 -> oneri-terfi -> sureklilik -> gecis 2 -> onay (iki gecisli hat, Dalga B1)
    "sureklilik",        # senaryo adimi icinde yurur; tek basina yalniz eski filmlerde calisir
    "baglanti",          # denetim + lining --yaz
    "plan_taslagi",
    "niyet",             # Turkce plan notu -> Ingilizce kadraj/aksiyon/baslangic (keyframe istemi bunlardan kurulur)
    "kaynaklar",         # gerceklik kritik nesne: gercek kaynak gorsel (Commons) + yapi karti; kaynak yoksa uyari
    "referanslar",       # her kimlik icin onizleme adayi + otomatik on-kilit
    "keyframes",         # her AI plani icin keyframe adayi
    "ses_taslagi",
    "storyboard_tahta",
)
# Omurga kapili (yeni) filmde Karar A'nin girdileri (look, gercek kaynaklar, kimlik referanslari) karardan ONCE
# uretilir: yonetmen hikaye, look ve kimlikleri tek ekranda onaylar. Eski filmlerin sirasi degismez.
OMURGA_DURAK1_ADIMLAR = (
    "brief", "sinopsis", "sahneler", "senaryo", "sureklilik", "baglanti",
    "look",              # sinema.py dna oner --yaz: yalniz bos alanlar; kilitli DNA'ya dokunmaz
    "kaynaklar", "referanslar",
    "plan_taslagi", "niyet", "keyframes", "ses_taslagi", "storyboard_tahta",
)
# Karar A'dan sonraki Durak 1 adimlari: biri bile yurumeden once Karar A aranir (plan elle yapilmis olsa da).
KARAR_A_SONRASI = frozenset({"plan_taslagi", "niyet", "keyframes", "ses_taslagi", "storyboard_tahta"})
SUREKLILIK_GRUPLARI = (("characters", "karakter", "--karakter"), ("locations", "mekan", "--mekan"),
                       ("objects", "nesne", "--nesne"), ("time_of_day", "isik", "--saat"))
PLAN_ICERIK_ALANLARI = ("action", "notes_tr", "start_state", "prompt", "keyframe")


def _json_oku_sessiz(yol, varsayilan=None):
    p = Path(yol)
    if not p.exists():
        return json.loads(json.dumps(varsayilan)) if varsayilan is not None else {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return json.loads(json.dumps(varsayilan)) if varsayilan is not None else {}


def _oto_oku(film):
    return _json_oku_sessiz(
        Path(film) / "oto.json",
        {
            "durum": "hazir",
            "aktif_durak": 1,
            "durdur_istendi": False,
            "baglanti_tamam": False,
            "son_hata": None,
            "uyarilar": [],
            "guncelleme": None,
            "gecmis": [],
        },
    )


def _oto_yaz(film, veri):
    veri["guncelleme"] = datetime.datetime.now().isoformat(timespec="seconds")
    _ortak.json_yaz(Path(film) / "oto.json", veri)


def _sinema_calistir(komut, args):
    cmd = [sys.executable, str(_ortak.SCRIPTS / "sinema.py"), komut, *[str(x) for x in args]]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def _take_log_satirlari(film):
    p = Path(film) / "04_cekim" / "take-log.csv"
    if not p.exists():
        return []
    try:
        with p.open(newline="", encoding="utf-8") as f:
            return [r for r in csv.DictReader(f) if str(r.get("kapi") or "").strip().upper() != "ONIZLEME"]
    except Exception:  # noqa: BLE001
        return []


def _aspect_coz(shotlist):
    return str((shotlist or {}).get("aspect") or (shotlist or {}).get("aspect_ratio") or "16:9").strip()


def _varsayilan_cozunurluk(shotlist):
    oran = _aspect_coz(shotlist)
    if oran == "9:16":
        return [1080, 1920]
    if oran == "1:1":
        return [1080, 1080]
    return [1920, 1080]


def _kaynak_norm(kayit):
    if not isinstance(kayit, dict):
        return None
    onay = kayit.get("onay") if isinstance(kayit.get("onay"), dict) else {}
    k = str(onay.get("kaynak") or kayit.get("kaynak") or "").strip().lower()
    if k in ("yonetmen", "otomatik"):
        return k
    if str(kayit.get("durum") or "").strip().lower() == "onayli" or kayit.get("onayli"):
        return "yonetmen"
    return None


def _otomatik_onay_sayisi(hikaye, onaylar):
    say = 0
    for bolum in ("sinopsis", "senaryo"):
        b = hikaye.get(bolum)
        if isinstance(b, dict) and b.get("durum") == "onayli" and _kaynak_norm(b) == "otomatik":
            say += 1
    onay_bolum = onaylar.get("onaylar") if isinstance(onaylar.get("onaylar"), dict) else onaylar
    sb = onay_bolum.get("storyboard")
    if isinstance(sb, dict) and _kaynak_norm(sb) == "otomatik":
        say += 1
    for grup in ("keyframe", "niyet", "tema"):
        for kayit in (onay_bolum.get(grup) or {}).values():
            if isinstance(kayit, dict) and _kaynak_norm(kayit) == "otomatik":
                say += 1
    return say


def _niyet_otomatik_mi(kart):
    if not isinstance(kart, dict):
        return False
    k = kart.get("kaynak")
    if isinstance(k, dict):
        return any(v in ("model", "taslak", "tarif") for v in k.values())
    return k in ("model", "taslak", "tarif")


def _h3_plani_var(shotlist):
    """Filmde H3 ile uretilecek plan var mi (plan yoksa muhafazakar: var). Arayuz H3 ifadelerini/seceneklerini buna gore gosterir."""
    shots = shotlist.get("shots") or []
    return any(str(s.get("engine") or "h3").lower() == "h3" for s in shots) if shots else True


def _h3_lisans_gerekli(shotlist):
    shots = shotlist.get("shots") or []
    uses_h3 = any(str(s.get("engine") or "h3").lower() == "h3" for s in shots) if shots else True
    if not uses_h3:
        return False
    return shotlist.get("h3_lisans_kabul") is not True


def _cue_sayisi(film):
    for rel in ("06_ses/cue_sheet.json", "06_ses/muzik/cue_sheet.json"):
        cs = _json_oku_sessiz(Path(film) / rel, {})
        if cs.get("cues"):
            return len(cs["cues"])
    return 0


def _video_var(klasor):
    d = Path(klasor)
    if not d.is_dir():
        return False
    return any(p.is_file() and p.suffix.lower() in VIDEO_UZANTI for p in d.iterdir())


def _sablon_plan(shot):
    """film_baslat ornegi gibi icerigi bos, senaryodan gelmemis plan."""
    return not shot.get("taslak") and not any(str(shot.get(k) or "").strip() for k in PLAN_ICERIK_ALANLARI)


def _anlatim_oku(film):
    p = Path(film) / "00_brief" / "anlatim.md"
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def _dogrudan_yol(film):
    """Kayitli anlatim turu plan_listesi/tam_senaryo ve metinden plan satirlari cikiyorsa True: sinopsis sikistirmasi atlanir,
    sahneler LLM yerine `hikaye plan-ice-aktar` ile kurulur. Alan kayitli degilse (eski film) her zaman False."""
    hikaye = _json_oku_sessiz(Path(film) / "02_senaryo" / "hikaye.json", {}) or {}
    tur = (hikaye.get("anlatim_tur") or {}).get("tur") if isinstance(hikaye.get("anlatim_tur"), dict) else None
    return tur in ("plan_listesi", "tam_senaryo") and bool(_plan_ice.satirlari_ayir(_anlatim_oku(film))[0]), tur


def _anlatim_turet(film):
    """Anlatim yoksa brief alanlarindan kisa bir anlatim yazar (GUI'de brief formu elle doldurulunca; kok neden 11).
    Var olan anlatim ezilmez."""
    var = _anlatim_oku(film)
    if var:
        return var
    satirlar = []
    brief_p = Path(film) / "00_brief" / "brief.md"
    for ham in (brief_p.read_text(encoding="utf-8").splitlines() if brief_p.exists() else []):
        satir = ham.strip().lstrip("-").strip().replace("**", "")
        if ":" not in satir:
            continue
        anahtar, deger = (x.strip() for x in satir.split(":", 1))
        if deger and any(k in anahtar.lower() for k in ("amac", "amaç", "zorunlu", "ton", "ses", "izleyici", "muzik", "müzik")):
            satirlar.append(f"{anahtar.split('(')[0].strip()}: {deger}")
    metin = "\n".join(satirlar)
    if metin:
        yol = Path(film) / "00_brief" / "anlatim.md"
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(metin, encoding="utf-8")
    return metin


def _sureklilik_kimlikleri(film):
    cont = _json_oku_sessiz(Path(film) / "continuity.json", {}) or {}
    out = []
    for grup, tur, bayrak in SUREKLILIK_GRUPLARI:
        for kid, kayit in (cont.get(grup) or {}).items():
            k = kayit if isinstance(kayit, dict) else {}
            if _sureklilik.placeholder_mi(kid, _ortak.sureklilik_tarifi(k)):
                continue        # model dolgu kaydi (none, unknown_setting): gorsel uretilmez
            out.append({"grup": grup, "tur": tur, "bayrak": bayrak, "id": kid, "ref": k.get("ref"),
                        "kaynak": k.get("kaynak") or "yonetmen", "ref_kaynak": k.get("kaynak") if k.get("ref") else None})
    return out


_KEYFRAME_BAYAT_IZLERI = ("keyframe_bayat", "keyframe_bayat_neden")


def _keyframe_yonetmen_korumali(film, shot, onaylar=None):
    """Yonetmenin secip kilitledigi veya onayladigi keyframe mi? (True, neden) | (False, '')."""
    if not isinstance(shot, dict):
        return False, ""
    if str(shot.get("keyframe_kaynak") or "").strip().lower() == "yonetmen":
        return True, "yonetmen kaynagi"
    if shot.get("keyframe_kilitli") or shot.get("kilitli"):
        return True, "kilitli kare"
    sid = str(shot.get("id") or "").strip()
    if sid:
        onay_veri = onaylar if onaylar is not None else (_json_oku_sessiz(Path(film) / "onaylar.json", {}) or {})
        kf_onaylar = (onay_veri.get("onaylar") or {}).get("keyframe") if isinstance(onay_veri, dict) else {}
        kayit = kf_onaylar.get(sid) if isinstance(kf_onaylar, dict) else None
        if isinstance(kayit, dict) and _kapi.onay_kaynagi(kayit) == "yonetmen":
            return True, "yonetmen onayli kare"
    return False, ""


def _keyframe_bayat_nedeni(film, shot, cont):
    """Mevcut keyframe girdi imzasi veya bag degisikligi nedeniyle bayatsa neden metni, degilse None."""
    kf = _diskte_keyframe(film, shot)
    if not kf:
        return None
    film = Path(film)
    yan = _json_oku_sessiz(film / f"{kf}.json", {}) or {}
    if not isinstance(yan, dict):
        yan = {}
    kayitli_imza = str(shot.get("keyframe_girdi_imzasi") or "").strip() or str(yan.get("girdi_imzasi") or "").strip()
    guncel_imza = _plan_bagla.keyframe_girdi_imzasi(shot, cont)
    if kayitli_imza and kayitli_imza != guncel_imza:
        return str(shot.get("keyframe_bayat_neden") or "girdi imzasi degisti")
    if shot.get("keyframe_bayat") is True or str(shot.get("keyframe_durum") or "").strip().lower() == "bayat":
        return str(shot.get("keyframe_bayat_neden") or "kimlik baglari veya girdiler degisti")
    yan_uyarilar = yan.get("uyarilar") if isinstance(yan.get("uyarilar"), list) else []
    if any("plan kimliklere bagli degil" in str(u) for u in yan_uyarilar) and not _plan_bagla.plan_bagsiz_mi(shot):
        return "plan once bagsiz uretildi, simdi kimliklere bagli"
    return None


def _keyframe_bayat_isaretle(film, shot_id, neden):
    """Mevcut keyframe'i ve kaynagini ezmeden yalniz bayat bilgisini shotlist.json'a yazar."""
    yol = Path(film) / "03_previz" / "shotlist.json"
    guncel = _json_oku_sessiz(yol, {}) or {}
    guncel["shots"] = [
        {**x, "keyframe_bayat": True, "keyframe_durum": "bayat", "keyframe_bayat_neden": neden}
        if isinstance(x, dict) and x.get("id") == shot_id else x
        for x in guncel.get("shots") or []
    ]
    _ortak.json_yaz(yol, guncel)


def _diskte_keyframe(film, shot):
    """Planda kayitli keyframe varsa onu, yoksa 03_previz/keyframes/<id>__*.png altindaki en yeni dosyayi doner."""
    film = Path(film)
    kf = str(shot.get("keyframe") or "").strip()
    if kf:
        return kf
    sid = str(shot.get("id") or "").strip()
    if not sid:
        return None
    kf_dir = film / "03_previz" / "keyframes"
    if not kf_dir.is_dir():
        return None
    matches = sorted(kf_dir.glob(f"{sid}__*.png"), key=lambda p: p.stat().st_mtime)
    if not matches:
        return None
    return matches[-1].relative_to(film).as_posix()


_STDERR_URL_KIMLIK_RE = re.compile(r"(https?://)([^/\s:@]+):([^/\s@]+)@", re.IGNORECASE)
_STDERR_QUERY_GIZLI_RE = re.compile(
    r"([?&](?:api_?key|token|secret|password|passwd|auth|access_token|key)=)([^&\s'\"]+)",
    re.IGNORECASE,
)
_STDERR_BEARER_RE = re.compile(r"\b(Bearer\s+)([A-Za-z0-9._~+/=-]{6,})", re.IGNORECASE)
_STDERR_ENV_GIZLI_RE = re.compile(
    r"\b([A-Za-z0-9_]*(?:API_?KEY|TOKEN|SECRET|PASSWORD|PASSWD|AUTH_?KEY|CREDENTIAL|AUTHORIZATION)[A-Za-z0-9_]*)(\s*[:=]\s*)('[^']*'|\"[^\"]*\"|[^\s,;]+)",
    re.IGNORECASE,
)
_STDERR_TOKEN_ONEK_RE = re.compile(
    r"\b(?:sk-ant-[A-Za-z0-9_-]{6,}|sk-[A-Za-z0-9_-]{8,}|AIza[A-Za-z0-9_-]{10,}|"
    r"gh[pousr]_[A-Za-z0-9]{10,}|xox[baprs]-[A-Za-z0-9-]+|hf_[A-Za-z0-9]{8,})\b"
)
_STDERR_TRACEBACK_RE = re.compile(r"^(?:Traceback \(most recent call last\):|File \".+\", line \d+|\^+~*$)")


def _gizli_maskele(metin):
    s = str(metin or "")
    s = _STDERR_URL_KIMLIK_RE.sub(r"\1[REDACTED]@", s)
    s = _STDERR_QUERY_GIZLI_RE.sub(r"\1[REDACTED]", s)
    s = _STDERR_BEARER_RE.sub(r"\1[REDACTED]", s)
    s = _STDERR_ENV_GIZLI_RE.sub(r"\1\2[REDACTED]", s)
    s = _STDERR_TOKEN_ONEK_RE.sub("[REDACTED]", s)
    return s


def stderr_ozetle(metin, limit=300):
    """Alt surec stderr/hata ciktisindan son anlamli hata satirlarini cikarir; gizli anahtar/ortam
    bilgilerini maskeler ve en fazla `limit` (varsayilan 300) karakter dondurur."""
    ham = str(metin or "").strip()
    if not ham:
        return ""
    temiz = _gizli_maskele(ham)
    satirlar = []
    for raw in temiz.splitlines():
        s = re.sub(r"\s+", " ", raw).strip()
        if not s or _STDERR_TRACEBACK_RE.match(s):
            continue
        # Yalniz maskelenmis ortam/baslik satiri ("OPENAI_API_KEY=[REDACTED]") tek basina hata ozeti olmasin
        if re.fullmatch(r"[A-Za-z0-9_.\- ]+[:=]\s*(?:Bearer\s+)?\[REDACTED\]", s):
            continue
        satirlar.append(s)
    if not satirlar:
        yedek = [re.sub(r"\s+", " ", raw).strip() for raw in temiz.splitlines() if raw.strip()]
        if not yedek:
            return ""
        satirlar = [yedek[-1]]
    secilen = satirlar[-1]
    if len(satirlar) >= 2 and len(secilen) < max(40, limit // 2):
        onceki = satirlar[-2]
        if len(onceki) + 3 + len(secilen) <= limit:
            secilen = f"{onceki} | {secilen}"
    if len(secilen) > limit:
        return secilen[:max(1, limit - 3)].rstrip() + "..."
    return secilen


def _bayat_blender_bayragini_temizle(film, oto_veri=None, shots=None, takes=None):
    """Filmde bekleyen Blender plani kalmadiginda (orn. motor H3'e dondugunde) oto.json'daki bayat
    blender_cekim_bekliyor bayragini ve ilgili duraklatma/uyari izlerini temizler."""
    film = Path(film)
    veri = dict(oto_veri) if isinstance(oto_veri, dict) else _oto_oku(film)
    if not veri.get("blender_cekim_bekliyor") and not veri.get("blender_cekim_onay"):
        return veri, False
    if shots is None:
        sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {"shots": []}) or {}
        shots = sl.get("shots") if isinstance(sl.get("shots"), list) else []
    if takes is None:
        takes = _take_log_satirlari(film)
    blender_planlar = _blender_planlari(shots)
    blender_eksik = _blender_eksik(film, shots, takes)
    if blender_eksik:
        return veri, False
    degisti = False
    was_waiting = bool(veri.get("blender_cekim_bekliyor"))
    if "blender_cekim_bekliyor" in veri:
        veri.pop("blender_cekim_bekliyor", None)
        degisti = True
    if not blender_planlar and "blender_cekim_onay" in veri:
        veri.pop("blender_cekim_onay", None)
        degisti = True
    eski_uyarilar = list(veri.get("uyarilar") or [])
    yeni_uyarilar = [u for u in eski_uyarilar if not str(u).startswith("Blender cekimi onay bekliyor")]
    if yeni_uyarilar != eski_uyarilar:
        veri["uyarilar"] = yeni_uyarilar
        degisti = True
    if (was_waiting and veri.get("durum") == "duraklatildi"
            and not veri.get("durdur_istendi")
            and not veri.get("referans_bekliyor")
            and not veri.get("blender_sahne_bekliyor")
            and not veri.get("h3_bekleme_nedeni")
            and not veri.get("muzik_bekleme_nedeni")):
        veri["durum"] = "hazir"
        degisti = True
    if degisti and (film / "oto.json").is_file():
        _oto_yaz(film, veri)
    return veri, degisti


def _h3_bolge_sorunu(sl):
    """H3 icin yasakli veya acikca bos gosterim bolgesi varsa neden metni, yoksa None."""
    if not isinstance(sl, dict):
        return None
    bolgeler = _ortak.bolge_listesi(sl.get("territory"))
    yasakli = sorted(set(bolgeler) & _ortak.H3_YASAKLI_BOLGE)
    if yasakli:
        return f"yasaklı gösterim bölgesi ({', '.join(yasakli)})"
    if "territory" in sl and not bolgeler:
        return "gösterim bölgesi belirtilmedi"
    return None


def _h3_ram_sorunu():
    """H3 icin bos RAM sert kapi denetimi; sorun varsa neden metni, yoksa None."""
    esik = _kapi.h3_bos_ram_esigi()
    bos = _kapi.bos_ram_gb()
    if not _kapi.bos_ram_sorunu(bos, esik):
        return None
    if bos is None:
        return f"bellek engeli ({_kapi.BOS_RAM_OLCULEMEDI}, en az {esik:g} GB gerekli)"
    return f"bellek engeli (boş {bos:.1f} GB < {esik:g} GB)"


def durum_hesapla(film):
    """Film dosyalarindan + oto.json'dan guncel pilot durumunu ve adim listesini hesaplar."""
    film = Path(film).resolve()
    oto = _oto_oku(film)
    hikaye = _json_oku_sessiz(film / "02_senaryo" / "hikaye.json", {})
    senaryo = _json_oku_sessiz(film / "02_senaryo" / "senaryo.json", {})
    shotlist = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {})
    onaylar = _json_oku_sessiz(film / "onaylar.json", {})
    edit = _json_oku_sessiz(film / "05_kurgu" / "edit.json", {})
    takes = _take_log_satirlari(film)

    brief_satir = _ortak.brief_dolu_satir(film / "00_brief" / "brief.md")
    anlatim_var = _anlatim_oku(film) != ""
    brief_tamam = brief_satir >= _ortak.BRIEF_MIN_ALAN and anlatim_var

    sin_dosya = (film / "02_senaryo" / "sinopsis.md").exists()
    sin_meta = hikaye.get("sinopsis") if isinstance(hikaye.get("sinopsis"), dict) else {}
    sin_onayli = sin_dosya and sin_meta.get("durum") == "onayli"
    dogrudan, anlatim_tur = _dogrudan_yol(film)

    sahneler = senaryo.get("sahneler") if isinstance(senaryo.get("sahneler"), list) else []
    sahneler_var = len(sahneler) > 0

    sen_meta = hikaye.get("senaryo") if isinstance(hikaye.get("senaryo"), dict) else {}
    sen_onayli = sahneler_var and sen_meta.get("durum") == "onayli"
    sen_detayli = sahneler_var and any(
        isinstance(s, dict) and (
            s.get("detay") is True
            or s.get("olay")
            or s.get("replik")
            or s.get("metin")
            or s.get("diyalog")
            or s.get("aksiyon")
            or s.get("gorsel")
        )
        for s in sahneler
    )

    shots = shotlist.get("shots") if isinstance(shotlist.get("shots"), list) else []
    gercek_planlar = [s for s in shots if isinstance(s, dict) and not _sablon_plan(s)]
    plan_var = len(gercek_planlar) > 0      # film_baslat'in bos ornek plani plan sayilmaz (kok neden 3)
    cue_say = _cue_sayisi(film)
    ses_var = cue_say > 0

    previz_dir = film / "03_previz"
    tahta_var = previz_dir.is_dir() and any(previz_dir.glob("storyboard*.png"))

    _shots_bl = shotlist.get("shots") if isinstance(shotlist.get("shots"), list) else []
    blender_planlari = _blender_planlari(_shots_bl)
    blender_eksik = _blender_eksik(film, _shots_bl, takes)
    oto, _ = _bayat_blender_bayragini_temizle(film, oto, _shots_bl, takes)
    ai_planlar = [s for s in gercek_planlar if str(s.get("engine") or "h3").lower() == "h3"]
    cekilen_shotlar = {r.get("shot") for r in takes if r.get("shot")}
    h3_eksik_durum = [s["id"] for s in ai_planlar if s.get("id") and s["id"] not in cekilen_shotlar]
    cekim_tamam = len(takes) > 0 and not blender_eksik and not h3_eksik_durum
    _, cs_d = _cue_sheet_oku(film)
    cues_d = cs_d.get("cues") or []
    muzik_secili = sum(1 for c in cues_d if c.get("secili"))
    muzik_tamam = bool(oto.get("muzik_tamam")) or (bool(cues_d) and muzik_secili == len(cues_d))
    sfx_items = _sfx_ogeleri(film)
    sfx_hazir = sum(1 for i in sfx_items if (film / i["out"]).is_file())
    sfx_tamam = bool(oto.get("sfx_tamam")) or (bool(sfx_items) and sfx_hazir == len(sfx_items))
    # kisayol yalniz cekilmis (eski) filmler icin: denetimsiz "tamam" kayitsiz ogeleri gizliyordu (kok neden 4)
    baglanti_tamam = bool(oto.get("baglanti_tamam")) or (sen_onayli and plan_var and cekim_tamam)
    cont = _json_oku_sessiz(film / "continuity.json", {}) or {}
    kimlikler = _sureklilik_kimlikleri(film)
    karakterler_var = bool(isinstance(cont.get("characters"), dict) and cont.get("characters"))
    sureklilik_tamam = (
        len(kimlikler) > 0
        and _bos_kadro_engeli(film) is None
        and (karakterler_var or oto.get("sureklilik_tamam") is not False)
    )
    refsiz = [k for k in kimlikler if not k["ref"]]
    # Kimlik referansi yalniz AI video (H3) icin gerekir: hic AI plani olmayan (yalniz kod ile uretilen) filmde
    # referans onizlemesi uretilmez ve adim tamam sayilir (keyframe adimi da ayni kuralla gecer).
    referans_gereksiz = bool(gercek_planlar) and not ai_planlar
    # Yeni filmde referanslar plandan once (Karar A'nin girdisi): plan yokken kimliklerin hepsi referansli mi.
    referanslar_tamam = ((plan_var or _adim_durumu_kipi(film) == "engelle")
                         and (referans_gereksiz or (bool(kimlikler) and not refsiz)))
    karesiz = [s for s in ai_planlar if not _diskte_keyframe(film, s)]
    bayat_yenilenebilir = []
    bayat_korumali = []
    for s in ai_planlar:
        if _diskte_keyframe(film, s) and _keyframe_bayat_nedeni(film, s, cont):
            if _keyframe_yonetmen_korumali(film, s, onaylar=onaylar)[0]:
                bayat_korumali.append(s)
            else:
                bayat_yenilenebilir.append(s)
    bayat_planlar = [s["id"] for s in (*bayat_yenilenebilir, *bayat_korumali) if s.get("id")]
    kritik_n, kaynakli_n, kaynaksiz_n, bekleyen_n = _oto_kritik.kaynak_durumu(film)
    kartsiz = [s for s in ai_planlar if not s.get("niyet")]
    niyet_tamam = plan_var and not kartsiz
    keyframes_tamam = plan_var and not karesiz and not bayat_yenilenebilir
    kurgu_tamam = bool(edit.get("klipler")) and _video_var(film / "05_kurgu" / "rough")
    master_tamam = _video_var(film / "08_teslim" / "masters")
    lisans_tamam = (film / "08_teslim" / "LICENSE_REPORT.md").exists()

    def _adim(aid, ad, durak, sekme, durum, kaynak, ozet):
        return {
            "id": aid,
            "ad": ad,
            "durak": durak,
            "sekme": sekme,
            "durum": durum,
            "kaynak": kaynak,
            "ozet": ozet,
        }

    adimlar = [
        _adim(
            "brief", "Brief", 1, "brief",
            "tamam" if brief_tamam else "bekliyor",
            "yonetmen" if brief_tamam else None,
            f"{brief_satir}/{_ortak.BRIEF_MIN_ALAN} satir dolu" + ("" if anlatim_var else " · anlatim yok"),
        ),
        _adim(
            "sinopsis", "Sinopsis", 1, "brief",
            "tamam" if (sin_onayli or dogrudan) else ("hazir" if sin_dosya else "bekliyor"),
            _kaynak_norm(sin_meta) if sin_onayli else None,
            f"Atlandi ({anlatim_tur}): metniniz ozetlenmez, dogrudan plan ve sahneye cevrilir" if dogrudan
            else ("Onayli" if sin_onayli else ("Taslak hazir, onay bekliyor" if sin_dosya else "Henuz uretilmedi")),
        ),
        _adim(
            "sahneler", "Sahne Listesi", 1, "brief",
            "tamam" if sahneler_var else "bekliyor",
            None,
            f"{len(sahneler)} sahne" if sahneler_var else "Henuz olusturulmadi",
        ),
        _adim(
            "senaryo", "Senaryo", 1, "brief",
            "tamam" if sen_onayli else ("hazir" if sen_detayli else "bekliyor"),
            _kaynak_norm(sen_meta) if sen_onayli else None,
            "Onayli" if sen_onayli else ("Taslak hazir, onay bekliyor" if sen_detayli else "Henuz yazilmadi"),
        ),
        _adim(
            "sureklilik", "Sureklilik Onerisi", 1, "mimari",
            "tamam" if sureklilik_tamam else "bekliyor",
            "otomatik" if any(k["kaynak"] == "otomatik" for k in kimlikler) else None,
            f"{len(kimlikler)} kimlik (karakter, mekan, nesne, saat)" if kimlikler else "Henuz onerilmedi",
        ),
        _adim(
            "baglanti", "Baglanti Denetimi", 1, "mimari",
            "tamam" if baglanti_tamam else "bekliyor",
            None,
            "Temiz" if baglanti_tamam else "Denetlenmedi",
        ),
        _adim(
            "plan_taslagi", "Plan Taslagi", 1, "storyboard",
            "tamam" if plan_var else "bekliyor",
            None,
            f"{len(gercek_planlar)} plan" if plan_var else "Henuz uretilmedi",
        ),
        _adim(
            "niyet", "Niyet Kartlari", 1, "storyboard",
            "tamam" if niyet_tamam else "bekliyor",
            "otomatik" if any(_niyet_otomatik_mi(s.get("niyet")) for s in ai_planlar) else None,
            f"{len(ai_planlar) - len(kartsiz)}/{len(ai_planlar)} AI plani kartli" if ai_planlar else "AI plani yok",
        ),
        _adim(
            "kaynaklar", "Gercek Kaynaklar", 1, "mimari",
            "tamam" if (sureklilik_tamam and not bekleyen_n) else "bekliyor",
            "otomatik" if any(_oto_kritik.kritik_nesneler(film).get(n, {}).get("kaynak_secim") == "otomatik" for n in kaynakli_n) else None,
            (f"{len(kaynakli_n)}/{len(kritik_n)} kritik nesne kaynakli" + (f", {len(kaynaksiz_n)} kaynaksiz" if kaynaksiz_n else ""))
            if kritik_n else ("Kritik nesne yok" if sureklilik_tamam else "Sureklilik bekleniyor"),
        ),
        _adim(
            "referanslar", "Referans Onizlemeleri", 1, "mimari",
            "tamam" if referanslar_tamam else "bekliyor",
            "otomatik" if any(k["ref_kaynak"] == "otomatik" for k in kimlikler) else None,
            "AI plani yok (kod ile uretimde referans gerekmez)" if referans_gereksiz
            else (f"{len(kimlikler) - len(refsiz)}/{len(kimlikler)} kimlik kilitli" if kimlikler else "Kimlik yok"),
        ),
        _adim(
            "keyframes", "Keyframe Onerileri", 1, "storyboard",
            "tamam" if keyframes_tamam else "bekliyor",
            "otomatik" if any(s.get("keyframe_kaynak") == "otomatik" for s in ai_planlar) else None,
            (
                f"{len(ai_planlar) - len(karesiz) - len(bayat_yenilenebilir)}/{len(ai_planlar)} AI plani karesi hazir"
                + (f" ({len(bayat_planlar)} bayat)" if bayat_planlar else "")
            ) if ai_planlar else "AI plani yok",
        ),
        _adim(
            "ses_taslagi", "Ses ve Muzik Taslagi", 1, "besteci",
            "tamam" if ses_var else "bekliyor",
            None,
            f"{cue_say} cue" if ses_var else "Henuz uretilmedi",
        ),
        _adim(
            "storyboard_tahta", "Storyboard Tahtasi", 1, "storyboard",
            "tamam" if tahta_var else "bekliyor",
            _kaynak_norm((onaylar.get("onaylar") or {}).get("storyboard")) if tahta_var else None,
            "Tahta hazir" if tahta_var else "Henuz olusturulmadi",
        ),
        _adim(
            "muzik", "Muzik Adaylari", 2, "besteci",
            "tamam" if muzik_tamam else "bekliyor",
            "otomatik" if muzik_tamam and oto.get("muzik_tamam") else None,
            f"{muzik_secili}/{len(cues_d)} cue secili" if cues_d else "Cue yok",
        ),
        _adim(
            "sfx", "Ses Efekti ve Ortam", 2, "ses",
            "tamam" if sfx_tamam else "bekliyor",
            "otomatik" if sfx_items else None,
            f"{sfx_hazir}/{len(sfx_items)} efekt/ortam hazir" if sfx_items else "Henuz onerilmedi",
        ),
        _adim(
            "cekim", "Cekim (AI / Kod / Blender)", 2, "cekim",
            "tamam" if cekim_tamam else "bekliyor",
            None,
            (f"{len(blender_planlari) - len(blender_eksik)}/{len(blender_planlari)} Blender plani cekildi, {len(takes)} take"
             if blender_planlari and not cekim_tamam else f"{len(takes)} take" if cekim_tamam else "Cekim bekleniyor"),
        ),
        _adim(
            "kurgu", "Kurgu", 2, "kurgu",
            "tamam" if kurgu_tamam else "bekliyor",
            None,
            "Kaba kurgu hazir" if kurgu_tamam else "Kurgu bekleniyor",
        ),
        _adim(
            "master", "1080p / 4K Master", 3, "master",
            "tamam" if master_tamam else "bekliyor",
            None,
            "Master hazir" if master_tamam else "Master bekleniyor",
        ),
        _adim(
            "lisans", "Lisans Raporu", 3, "lisans",
            "tamam" if lisans_tamam else "bekliyor",
            None,
            "Rapor hazir" if lisans_tamam else "Rapor bekleniyor",
        ),
    ]

    son_tamam = None
    ilk_eksik = None
    for x in adimlar:
        if x["durum"] == "tamam":
            son_tamam = x
        elif ilk_eksik is None:
            ilk_eksik = x

    durak1_bitti = all(x["durum"] == "tamam" for x in adimlar if x["durak"] == 1)
    durak2_bitti = all(x["durum"] == "tamam" for x in adimlar if x["durak"] == 2)
    durak3_bitti = all(x["durum"] == "tamam" for x in adimlar if x["durak"] == 3)
    hepsi_bitti = ilk_eksik is None

    kayitli_durum = oto.get("durum") or "hazir"
    kayitli_durak = int(oto.get("aktif_durak") or 1)
    if hepsi_bitti:
        durum = "tamam"
    elif kayitli_durum in ("calisiyor", "duraklatildi", "hata"):
        durum = kayitli_durum
    elif durak3_bitti and kayitli_durak == 3:
        durum = "tamam"
    elif durak2_bitti and kayitli_durak == 2:
        durum = "tamam"
    elif durak1_bitti and kayitli_durak == 1:
        durum = "tamam"
    else:
        durum = "hazir"

    mevcut_asama = son_tamam["id"] if son_tamam else "brief"
    sonraki_adim = ilk_eksik["id"] if ilk_eksik else None
    sonraki_sekme = ilk_eksik["sekme"] if ilk_eksik else "lisans"
    aktif_durak = ilk_eksik["durak"] if ilk_eksik else 3

    if hepsi_bitti:
        ozet = "Tum asamalar tamamlandi. Film teslime hazir."
    elif durum == "duraklatildi":
        ozet = f"Pilot duraklatildi. Siradaki adim: {ilk_eksik['ad']}."
    elif durum == "hata" and oto.get("son_hata"):
        ozet = f"Pilot hata nedeniyle durdu: {oto['son_hata']}"
    elif ilk_eksik["durum"] == "hazir":
        ozet = f"Oneri hazir ({ilk_eksik['ad']}). Inceleyip onaylayabilir veya sonraki asamaya gecebilirsiniz."
    else:
        ozet = f"Siradaki adim: {ilk_eksik['ad']} (Durak {ilk_eksik['durak']})."

    oran = _aspect_coz(shotlist)
    coz = _varsayilan_cozunurluk(shotlist)
    return {
        "film": film.name,
        "aspect_ratio": oran,
        "durum": durum,
        "aktif_durak": aktif_durak,
        "mevcut_asama": mevcut_asama,
        "sonraki_adim": sonraki_adim,
        "sonraki_sekme": sonraki_sekme,
        "ozet": ozet,
        "otomatik_onay_sayisi": _otomatik_onay_sayisi(hikaye, onaylar),
        "h3_lisans_gerekli": _h3_lisans_gerekli(shotlist),
        "h3_plani_var": _h3_plani_var(shotlist),
        "durdur_istendi": bool(oto.get("durdur_istendi")),
        "gpu_tahmin_dk": 0.0,
        "katman": "taslak",
        "adim": 4,
        "boyut": f"{coz[0]}x{coz[1]}",
        "uyarilar": list(oto.get("uyarilar") or []),
        "adimlar": adimlar,
        "bayat_keyframe_planlari": bayat_planlar,
        "calistirilan": [],
        "son_hata": oto.get("son_hata"),
        "hata_ayrinti": oto.get("hata_ayrinti"),
    }


def _senaryo_son_gecis(film):
    veri = _json_oku_sessiz(Path(film) / "02_senaryo" / "senaryo.json", {}) or {}
    return int(veri.get("son_gecis") or 0) if isinstance(veri, dict) else 0


def _senaryo_ayrintili(film):
    """Her sahnenin `detay` alani yazildiysa True (hikaye.py onay kosuluyla ayni olcu)."""
    veri = _json_oku_sessiz(Path(film) / "02_senaryo" / "senaryo.json", {}) or {}
    sahneler = veri.get("sahneler") if isinstance(veri, dict) else None
    return bool(sahneler) and all(isinstance(s, dict) and s.get("detay") for s in sahneler)


# Kuralla senaryo duzeltmeleri: onaydan ONCE calisir (onayli senaryo degisirse bayatlar). Basarisizsa uyari, pilot durmaz.
UYARILI_SENARYO_KOMUTLARI = ("karakter-bagla", "sekans-oner")
# Pilot perdeyi yalniz bu kadar sahneden itibaren yazar: kisa reklamda plan kimlikleri sc01_* kalsin (perde sc0N'e girer).
# Elle `hikaye sekans-oner` ve GUI ucu bu esikten etkilenmez.
PILOT_SEKANS_MIN_SAHNE = 6


def _sahne_sayisi(film):
    veri = _json_oku_sessiz(Path(film) / "02_senaryo" / "senaryo.json", {}) or {}
    return len([s for s in (veri.get("sahneler") or []) if isinstance(s, dict)]) if isinstance(veri, dict) else 0


def _senaryo_duzeltmeleri(f):
    return [("hikaye", [alt, f, "--yaz", "--kaynak", "otomatik", "--json"]) for alt in UYARILI_SENARYO_KOMUTLARI]


def _senaryo_komutlari(film, adim_durum):
    """Senaryo hatti: gecis 1 -> oneri-terfi --yaz -> sureklilik -> gecis 2 -> karakter baglama + sekans -> onay."""
    f = str(film)
    onay = ("hikaye", ["onayla", f, "senaryo", "--not", "Otomatik pilot (Durak 1)", "--kaynak", "otomatik"])
    if _dogrudan_yol(film)[0]:
        # sahneler plan listesinden kuruldu (detayli, gecis yok): duzeltmeler ve onay kalir
        return [*_senaryo_duzeltmeleri(f), onay]
    # "hazir" yalniz sahne listesi olabilir: ayrinti yazilmadiysa gecisler calisir, yoksa onay reddedilir
    taslak_var = adim_durum == "hazir" and _senaryo_ayrintili(film)
    gecis2_gerekli = (not taslak_var) or _senaryo_son_gecis(film) == 1
    cmds = []
    if not taslak_var:
        cmds.append(("hikaye", ["senaryo", f, "--gecis", "1"]))
    if gecis2_gerekli:
        cmds.append(("hikaye", ["oneri-terfi", f, "--yaz"]))
        cmds.append(("hikaye", ["sureklilik", f, "--yaz", "--kaynak", "otomatik", "--json"]))
        cmds.append(("hikaye", ["senaryo", f, "--gecis", "2"]))
    return [*cmds, *_senaryo_duzeltmeleri(f), onay]


def _durak1_sirasi(film):
    return OMURGA_DURAK1_ADIMLAR if _adim_durumu_kipi(film) == "engelle" else DURAK1_ADIMLAR


def _look_belirli_mi(film):
    try:
        return _dogrulayici.look_belirli(film)["durum"] == "gecti"
    except (Exception, SystemExit):  # noqa: BLE001 - okunamayan DNA belirsiz sayilir, oneri bos alanlari doldurur
        return False


def _durak1_adim_nesnesi(film, adim_id):
    """Adimin guncel durumu; look durum tablosunda yok: dogrulayicidan okunur."""
    if adim_id == "look":
        return {"id": "look", "durum": "tamam" if _look_belirli_mi(film) else "bekliyor"}
    return next((x for x in durum_hesapla(film)["adimlar"] if x["id"] == adim_id), None)


def _durak1_prova_komutlari(film, adim_id, adim_durum):
    """Dry-run listesi: kaynak ve referans adimlari ozel yurutuculerle calisir; prova yine de uretecegi isi gosterir."""
    f = str(film)
    if adim_id == "kaynaklar":
        return [("gorsel", ["kaynak", f, "--nesne", nid, "--json"]) for nid in _oto_kritik.kaynak_durumu(film)[3]]
    if adim_id == "referanslar":
        return [("gorsel", [k["tur"], f, "--ad", k["id"], "--aday", "1"]) for k in _sureklilik_kimlikleri(film) if not k["ref"]]
    if adim_id in ("niyet", "keyframes"):
        ai = [s for s in (_json_oku_sessiz(Path(film) / "03_previz" / "shotlist.json", {}) or {}).get("shots") or []
              if isinstance(s, dict) and s.get("id") and not _sablon_plan(s) and str(s.get("engine") or "h3").lower() == "h3"]
        if adim_id == "niyet":
            return [("niyet", ["yaz", f, s["id"], "...", "--json"]) for s in ai
                    if not s.get("niyet") or _taslak_niyet_mi(s.get("niyet"))]
        kaynak = onizleme_kaynagi(film)
        plan = []
        for s in ai:
            if s.get("keyframe") or _diskte_keyframe(film, s):
                continue
            if kaynak in ("flux", "ikisi"):
                plan.append(("gorsel", ["kare", f, "--shot", s["id"], "--aday", "1"]))
            if kaynak in ("3b", "ikisi"):
                plan.extend(_uc_boyutlu_komutlar(film, s))
        return plan
    return _durak1_komutlari(film, adim_id, adim_durum)


def _durak1_komutlari(film, adim_id, adim_durum):
    """Bir Durak 1 adimi icin calistirilacak (komut, args, aciklama) listesini dondurur."""
    f = str(film)
    if adim_id == "look":
        return [("dna", ["oner", f, "--yaz"])]
    dogrudan = _dogrudan_yol(film)[0]
    if adim_id == "sinopsis":
        if dogrudan:
            return []       # plan listesi/tam senaryo: sikistirma yok (sinopsis yalniz istenirse turetilmis ozet)
        cmds = []
        if adim_durum != "hazir":
            cmds.append(("hikaye", ["sinopsis", f]))
        cmds.append(("hikaye", ["onayla", f, "sinopsis", "--not", "Otomatik pilot (Durak 1)", "--kaynak", "otomatik"]))
        return cmds
    if adim_id == "sahneler":
        if dogrudan:
            return [("hikaye", ["plan-ice-aktar", f, "--yaz", "--json"])]
        return [("hikaye", ["sahneler", f])]
    if adim_id == "senaryo":
        return _senaryo_komutlari(film, adim_durum)
    if adim_id == "baglanti":
        return [("hikaye", ["baglanti", f, "--json"]), ("hikaye", ["lining", f, "--yaz"])]
    if adim_id == "plan_taslagi":
        return [("hikaye", ["plan-taslagi", f, "--yaz"])]
    if adim_id == "ses_taslagi":
        return [("hikaye", ["ses-taslagi", f, "--yaz", "--cue-olarak-uygula"])]
    if adim_id == "storyboard_tahta":
        return [("storyboard", ["tahta", f])]
    return []


def _oto_bayrak(film, **bayraklar):
    oto = _oto_oku(film)
    oto.update(bayraklar)
    _oto_yaz(film, oto)


def _calistir_kaydet(runner_fn, calistirilan, adim_id, komut, args):
    rc, out, err = runner_fn(komut, args)
    calistirilan.append({"adim": adim_id, "komut": [komut, *args], "cikis": rc})
    return rc, out, err


def _satirdan_yol(out, onek):
    for satir in (out or "").splitlines():
        if satir.strip().startswith(onek):
            return satir.strip()[len(onek):].strip()
    return None


def _baglanti_uyarilari(stdout, film=None):
    """Baglanti denetiminin yalniz-uyari alanlari (olasi kopya, plan kimligi, baglanmamis karakter, sekans yok).
    Pilot bunlarla durmaz, kayitlari birlestirmez; yonetmene ne yapacagini soyler."""
    try:
        j = json.loads(stdout)
    except (TypeError, ValueError):
        return []
    if not isinstance(j, dict):
        return []
    out = []
    kopya = j.get("olasi_kopyalar") if isinstance(j.get("olasi_kopyalar"), dict) else {}
    for c in kopya.get("ciftler") or []:
        out.append(f"Olasi kopya kimlik ({c.get('grup')}): {' ~ '.join(c.get('kimlikler') or [])} ({c.get('neden')}); "
                   "ayni varliksa Sureklilik'ten birini silin ya da `hikaye kimlik-birlestir` ile bakin.")
    for p in kopya.get("plan_kimligi") or []:
        out.append(f"{p.get('kimlik')} bir plan kimligi ama {p.get('grup')} kaydi olarak duruyor; Sureklilik'ten kaldirin.")
    bagsiz = j.get("baglanmamis_karakter") if isinstance(j.get("baglanmamis_karakter"), dict) else {}
    if bagsiz:
        adlar = sorted({k for v in bagsiz.values() for k in v})
        out.append(f"{len(bagsiz)} sahnede metinde gecen kayitli karakter bagli degil ({', '.join(adlar)}); "
                   "`hikaye karakter-bagla --yaz` ile baglayip senaryoyu yeniden onaylayin.")
    # kisa filmde pilot zaten "sekans yazilmadi" uyarisi birakti (PILOT_SEKANS_MIN_SAHNE): ikinci kez yazilmaz
    if j.get("sekans_yok") and (film is None or _sahne_sayisi(film) >= PILOT_SEKANS_MIN_SAHNE):
        out.append("Senaryoda sekans (perde) yok; `hikaye sekans-oner --yaz` ile onerin ya da Hikaye > Sahneler'den perde yazin.")
    return out


def _sinopsis_atlandi_kaydet(film):
    """plan_listesi / tam_senaryo dogrudan yolunda hikaye.json['sinopsis'] icine acik atlandi kaydi yazar.
    Mevcut sinopsis.md dosyasi varsa asla ezmez."""
    dogrudan, tur = _dogrudan_yol(film)
    if not dogrudan:
        return False
    import hikaye
    hikaye._sinopsis_atlandi_yaz(film, tur, ust_ozet=hikaye.ozet(_anlatim_oku(film)))
    return True


def _baglanti_yurut(film, runner_fn, calistirilan, uyarilar):
    """Gercek denetim. Kayitsiz oge: senaryo baglamiyla sureklilik onerisi bir kez daha; yine kalirsa uyari, durmaz."""
    f = str(film)
    _plan_bagla.sahneleri_bagla(film, yaz=True, kaynak="otomatik")
    for tur in range(2):
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "baglanti", "hikaye", ["baglanti", f, "--json"])
        if rc != 0:
            return (err or out or f"baglanti cikis {rc}").strip()[-400:]
        sorun = _baglanti_sorunu_var(out)
        if sorun:
            _oto_bayrak(film, baglanti_tamam=False)
            return sorun
        if tur == 0:
            uyarilar.extend(_baglanti_uyarilari(out, film))
        yeni = _yeni_oneriler(out)
        if not yeni:
            break
        if tur == 0:
            rc, out2, err2 = _calistir_kaydet(runner_fn, calistirilan, "baglanti", "hikaye",
                                              ["sureklilik", f, "--yaz", "--kaynak", "otomatik", "--json"])
            if rc != 0:
                return (err2 or out2 or f"sureklilik cikis {rc}").strip()[-400:]
            j2 = _json_satiri(out2)
            for u in (j2.get("uyarilar") or []):
                _uyari_ekle(uyarilar, str(u))
            bos_kadro_hata = _bos_kadro_engeli(film)
            if bos_kadro_hata:
                _uyari_ekle(uyarilar, bos_kadro_hata)
                _oto_bayrak(film, sureklilik_tamam=False, baglanti_tamam=False)
                return bos_kadro_hata
            ipucu2 = (j2.get("oneri") or {}).get("plan_baglari") if isinstance(j2.get("oneri"), dict) else None
            _pilot_onerileri_terfi_ve_bagla(film, uyarilar, plan_baglari_ipucu=ipucu2)
        else:
            adlar = ", ".join(str(y.get("ad")) for y in yeni if isinstance(y, dict))
            uyarilar.append(f"Senaryoda {len(yeni)} kayitsiz oge kaldi ({adlar}); Sureklilik'ten ekleyebilirsiniz.")
            _oto_bayrak(film, baglanti_tamam=False)
            return None
    bos_kadro_hata = _bos_kadro_engeli(film)
    if bos_kadro_hata:
        _uyari_ekle(uyarilar, bos_kadro_hata)
        _oto_bayrak(film, sureklilik_tamam=False, baglanti_tamam=False)
        return bos_kadro_hata
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "baglanti", "hikaye", ["lining", f, "--yaz"])
    if rc != 0:
        return (err or out or f"lining cikis {rc}").strip()[-400:]
    _oto_bayrak(film, baglanti_tamam=True)
    return None


def _sablon_planlari_temizle(film):
    """Cekilmemis bos ornek planlari (film_baslat) senaryo planlari eklenmeden once cikarir."""
    yol = Path(film) / "03_previz" / "shotlist.json"
    sl = _json_oku_sessiz(yol, {}) or {}
    cekilen = {r.get("shot") for r in _take_log_satirlari(film)}
    shots = sl.get("shots") or []
    kalan = [x for x in shots if not (isinstance(x, dict) and _sablon_plan(x) and x.get("id") not in cekilen)]
    if len(kalan) != len(shots):
        _ortak.json_yaz(yol, {**sl, "shots": kalan})


_CUMLE = re.compile(r"(?<=[.!?])\s+")


def _cumleler(metin):
    return [c.strip() for c in _CUMLE.split(str(metin or "")) if c.strip()]


def _norm_cumle(c):
    return re.sub(r"\W+", " ", c.lower()).strip()


def ayirt_edici_soz(shot, onceki_notlar):
    """Plan icin niyet karti sozu: onceki planlarda AYNEN gecen cumleler atilir (senaryo yazari her sahneye ayni acilis cumlesini
    kopyalayabiliyor), plan basligi basa eklenir. Hicbir sey kalmazsa baslik + tam not."""
    baslik = re.sub(r"^\s*\d+\.\s*", "", str(shot.get("purpose") or "")).strip()
    notu = str(shot.get("notes_tr") or shot.get("purpose") or "").strip()
    gorulen = {_norm_cumle(c) for n in onceki_notlar for c in _cumleler(n)}
    yeni = [c for c in _cumleler(notu) if _norm_cumle(c) not in gorulen]
    govde = " ".join(yeni) if yeni else notu
    return f"{baslik}: {govde}" if baslik and baslik != govde else govde


def _ikiz_planlar(shots):
    """Ayni baslangic durumuna sahip planlar (model her plana ayni kareyi yazdiysa) gruplari."""
    gruplar = {}
    for x in shots:
        k = x.get("niyet") or {}
        anahtar = _norm_cumle(str(k.get("baslangic") or (k.get("en") or {}).get("baslangic") or (k.get("en") or {}).get("start_state") or ""))
        if anahtar:
            gruplar.setdefault(anahtar, []).append(x["id"])
    return [g for g in gruplar.values() if len(g) > 1]


PLACEHOLDER_START_STATES = frozenset({
    "",
    "establish the place and the scale",
    "establish the place and scale",
})


def _varsayilan_plan_turu(shot, soz):
    metin = f"{shot.get('move', '')} {shot.get('size', '')} {soz}".lower()
    if any(k in metin for k in ("track", "takip", "kovala", "chase", "pursuit", "kacis", "kaçış")):
        return "takip"
    if any(k in metin for k in ("wide", "genis", "geniş", "acilis", "açılış", "establish")):
        return "acilis"
    if any(k in metin for k in ("close", "yakin", "yakın", "detay", "macro")):
        return "yaklasma"
    if any(k in metin for k in ("darbe", "carpis", "çarpış", "patla", "impact", "crash")):
        return "darbe"
    return "duragan"


def _sureklilik_ozeti_en(cont, shot):
    """Continuity.json icinden yalniz bu plana bagli kisa Ingilizce mekan/nesne/karakter/saat ozeti.
    Bagsiz planda alakasiz kimlikleri sizdirmaz."""
    cont = cont or {}
    parcalar = []
    for grup, anahtar in (("characters", "characters"), ("objects", "props")):
        tablo = cont.get(grup) or {}
        for eid in list(shot.get(anahtar) or []):
            t = _ortak.sureklilik_tarifi(tablo.get(eid) or {})
            if t:
                parcalar.append(t)
    for grup, anahtar in (("locations", "location"), ("time_of_day", "time")):
        tablo = cont.get(grup) or {}
        eid = str(shot.get(anahtar) or "").strip()
        if eid and eid in tablo:
            t = _ortak.sureklilik_tarifi(tablo.get(eid) or {})
            if t:
                parcalar.append(t)
    return ", ".join(dict.fromkeys(p.strip().rstrip(".") for p in parcalar if p.strip()))


_NIYET_DENIZ_RE = re.compile(r"\b(?:open\s+sea|open\s+water|ocean|sea|waves?|acik\s+deniz|açık\s+deniz|deniz|okyanus|dalga)\w*\b", re.IGNORECASE)
_NIYET_KAPALI_RE = re.compile(
    r"\b(?:cabin|kamara|room|oda|interior|street|sokak|alley|city|cityscape|sehir|şehir|town|village|galata|tower|kule|office|ofis|kitchen|mutfak|hold|ambar|wharf|shipyard|tersane)\w*\b",
    re.IGNORECASE,
)


def _varsayilan_niyet_karti(shot, cont):
    """Dil modeli yanit vermediginde sahne notu + yalniz bu plana bagli (veya metinden deterministik eslesen)
    continuity.json kimliklerinden _niyet/_yorumcu semasiyla uyumlu taslak kart kurar."""
    cont = cont or {}
    zengin_shot = dict(shot or {})
    eslesme = _plan_bagla.plani_bagla(zengin_shot, cont)
    if eslesme.get("location") and not zengin_shot.get("location"):
        zengin_shot["location"] = eslesme["location"]
    elif not zengin_shot.get("location") and len(cont.get("locations") or {}) == 1:
        tek_loc = next(iter(cont["locations"]))
        shot_m = _plan_bagla.plan_metinleri(zengin_shot)["tam"]
        tr_m, en_m = _plan_bagla._kayit_metni(cont["locations"][tek_loc])
        loc_m = f"{tek_loc.replace('_', ' ')} {tr_m} {en_m}"
        celisiyor = (
            (_plan_bagla.acik_deniz_plani_mi(shot_m) and _plan_bagla.rihtim_veya_guverte_mekani_mi(tek_loc, cont["locations"][tek_loc]))
            or (_NIYET_DENIZ_RE.search(shot_m) and _NIYET_KAPALI_RE.search(loc_m) and not _NIYET_DENIZ_RE.search(loc_m))
            or (_NIYET_KAPALI_RE.search(shot_m) and _NIYET_DENIZ_RE.search(loc_m) and not _NIYET_KAPALI_RE.search(loc_m))
        )
        if not celisiyor:
            zengin_shot["location"] = tek_loc
    if eslesme.get("time") and not zengin_shot.get("time"):
        zengin_shot["time"] = eslesme["time"]
    if eslesme.get("props") and not zengin_shot.get("props"):
        zengin_shot["props"] = list(eslesme["props"])
    if eslesme.get("characters") and not zengin_shot.get("characters"):
        zengin_shot["characters"] = list(eslesme["characters"])
    soz = (ayirt_edici_soz(zengin_shot, []) or str(zengin_shot.get("notes_tr") or zengin_shot.get("purpose") or zengin_shot.get("id") or "Plan")).strip()
    kart = _tarif.varsayilan_niyet_karti(zengin_shot, cont=cont, soz=soz)
    kart["durum"] = "taslak"
    return kart


def _taslak_niyet_mi(kart):
    """plan_taslagi'nin yazdigi deterministik taslak kartiysa True (LLM ile gercek sahne aksiyonuna yukseltilir)."""
    if not isinstance(kart, dict):
        return False
    kaynak = kart.get("kaynak")
    if not isinstance(kaynak, dict) or not kaynak:
        return False
    if kaynak.get("plan_turu") == "taslak":
        return True
    degerler = [v for v in kaynak.values() if v]
    return bool(degerler) and all(v == "taslak" for v in degerler)


def _uyari_ekle(uyarilar, mesaj):
    """Tekrar etmeyen uyari ekler."""
    if uyarilar is not None and mesaj and mesaj not in uyarilar:
        uyarilar.append(mesaj)


def _bos_kadro_engeli(film):
    """SK-10: Anlatim/planlarda kisi geciyor, brief insani yasaklamiyor ve continuity.json['characters'] bossa
    acik Turkce durdurma mesaji dondurur; aksi halde None."""
    return _sureklilik.bos_kadro_uyarisi_film(film)


def _planlari_bagla_pilot(film, uyarilar, plan_baglari_ipucu=None, yalniz_bagsizsa=False):
    """Pilot sureklilik / referans / keyframe oncesinde shotlist planlarini continuity.json kimliklerine (4 grup) baglar.
    Eslesmeyen/bagsiz kalan planlari acik uyari olarak pilot uyarilarina yazar."""
    film = Path(film)
    sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {}) or {}
    shots = [
        s for s in (sl.get("shots") or [])
        if isinstance(s, dict) and s.get("id") and not _sureklilik_kalite.sablon_plan_mi(s)
    ]
    if not shots:
        return {"planlar": [], "guncellenen": [], "eslesmeyen": [], "bagsiz_planlar": [], "uyarilar": [], "yazildi": False}
    if yalniz_bagsizsa and not any(_plan_bagla.plan_bagsiz_mi(s) for s in shots):
        return {"planlar": [], "guncellenen": [], "eslesmeyen": [], "bagsiz_planlar": [], "uyarilar": [], "yazildi": False}
    r = _plan_bagla.planlari_bagla(film, yaz=True, plan_baglari_ipucu=plan_baglari_ipucu, kaynak="otomatik")
    _plan_bagla.sahneleri_bagla(film, yaz=True, kaynak="otomatik", plan_baglari=r["planlar"])
    for u in r.get("uyarilar") or []:
        _uyari_ekle(uyarilar, u)
    return r


def _pilot_onerileri_terfi_ve_bagla(film, uyarilar, plan_baglari_ipucu=None):
    """Pilot otomatik akisinda (Durak 1 sureklilik/baglanti/plan_taslagi sonrasi):
    eksik kimlik onerilerini kaynak='otomatik' ile continuity.json'a terfi ettirir (yonetmen kayitlarini ASLA ezmez)
    ve ardindan planlari/sahneleri yeni kimliklere baglar."""
    film = Path(film)
    r1 = _planlari_bagla_pilot(film, uyarilar, plan_baglari_ipucu=plan_baglari_ipucu)
    terfi = _sureklilik.onerileri_terfi_et(
        film,
        yaz=True,
        kaynak="otomatik",
        ek_oneriler=r1.get("yeni_oneriler") or [],
    )
    if terfi.get("eklenen"):
        _planlari_bagla_pilot(film, uyarilar)
    return terfi


def _karakter_alan_on_doldur(film, karakter_idleri=None, uyarilar=None, gonder=None):
    """Pilot sureklilik adiminda yeni eklenen karakterlere 12 gorsel alani (`alanlar`, `alanlar_tr`, `tur`, `description`)
    on-doldurur, tum dolu alanlari `onerilen_alanlar` olarak isaretler ve eylem/mekan/hava sizintisini ayiklar.
    Model/oz-denetim hatasinda karakter atlanir, pilot durmaz, neden uyarilara yazilir."""
    film = Path(film)
    _sureklilik.donem_doldur(film, yaz=True)
    yol = film / "continuity.json"
    cont = _json_oku_sessiz(yol, {}) or {}
    chars = cont.get("characters") if isinstance(cont.get("characters"), dict) else {}
    if not chars:
        return []
    hedefler = [cid for cid in (karakter_idleri if karakter_idleri is not None else list(chars)) if cid in chars]
    if not hedefler:
        return []

    doldurulan = []
    for cid in hedefler:
        cont = _json_oku_sessiz(yol, {}) or {}
        chars = dict(cont.get("characters") or {}) if isinstance(cont.get("characters"), dict) else {}
        if cid not in chars:
            continue
        ham = chars[cid]
        kayit = dict(ham) if isinstance(ham, dict) else {"description": str(ham or "")}
        mevcut_desc = _ortak.sureklilik_tarifi(kayit)
        if _sureklilik.placeholder_mi(cid, mevcut_desc):
            continue
        mevcut_alanlar = kayit.get("alanlar") if isinstance(kayit.get("alanlar"), dict) else {}
        if any(str(v or "").strip().lower() not in _kart_profil.BOS_DEGERLER for v in mevcut_alanlar.values()):
            continue

        locations = cont.get("locations") if isinstance(cont.get("locations"), dict) else {}
        temiz_desc, ayiklanan_desc = _tarif_denetim.tarif_temizle(mevcut_desc, mekan_kartlari=locations)
        if temiz_desc and temiz_desc != mevcut_desc:
            kayit["description"] = temiz_desc
            chars[cid] = kayit
            _ortak.json_yaz(yol, {**cont, "characters": chars})

        girdi_metin = str(kayit.get("tr") or "").strip() or temiz_desc or mevcut_desc or cid.replace("_", " ")
        try:
            sonuc = _karakter_yapilandir.yapilandir(girdi_metin, film_dir=film, item_id=cid, gonder=gonder)
        except _karakter_yapilandir.YapilandirmaHatasi as exc:
            _uyari_ekle(uyarilar, f"{cid}: 12 karakter alanı ön-doldurulamadı ({exc.mesaj}); mevcut tarifle devam edildi.")
            continue
        except (OSError, RuntimeError, ValueError) as exc:
            _uyari_ekle(uyarilar, f"{cid}: 12 karakter alanı ön-doldurulamadı ({exc}); mevcut tarifle devam edildi.")
            continue

        b_kar = _karakter_yapilandir.proje_baglami(film, cid)
        kaynak_koruma = " ".join(p for p in (girdi_metin, *(b_kar.get("hikaye") or [])) if p)
        temiz_alanlar, _ = _tarif_denetim.alanlari_temizle(
            sonuc.get("alanlar") or {}, mekan_kartlari=locations, kaynak_tarif=kaynak_koruma,
        )
        alanlar_tr = sonuc.get("alanlar_tr") or {}
        der_girdi = {
            "tur": sonuc.get("tur") or kayit.get("tur") or "",
            **temiz_alanlar,
            **{f"{k}_tr": v for k, v in alanlar_tr.items()},
        }
        der_temiz = _kart_profil.derle_karakter(der_girdi, baslik_gerekli=False, esnek=True) if temiz_alanlar else None
        der_en = str((der_temiz or {}).get("desc_en") or "").strip()
        ham_en = str(sonuc.get("text") or "").strip()
        temiz_en, _ = _tarif_denetim.tarif_temizle(der_en or ham_en, mekan_kartlari=locations, kaynak_tarif=kaynak_koruma)
        if not temiz_en:
            temiz_en = ham_en or temiz_desc or mevcut_desc
        dolu_alanlar = [
            a for a in _kart_profil.KARAKTER_GORSEL_ALANLARI
            if str(temiz_alanlar.get(a) or "").strip().lower() not in _kart_profil.BOS_DEGERLER
        ]
        kayit["tur"] = sonuc.get("tur") or kayit.get("tur") or _karakter.karakter_turu(temiz_en)
        kayit["alanlar"] = temiz_alanlar
        kayit["alanlar_tr"] = alanlar_tr
        kayit["description"] = temiz_en
        kayit["onerilen_alanlar"] = dolu_alanlar
        if not str(kayit.get("tr") or "").strip() and sonuc.get("desc_tr"):
            kayit["tr"] = sonuc["desc_tr"]
        cont_son = _json_oku_sessiz(yol, {}) or {}
        chars_son = dict(cont_son.get("characters") or {}) if isinstance(cont_son.get("characters"), dict) else {}
        chars_son[cid] = kayit
        _ortak.json_yaz(yol, {**cont_son, "characters": chars_son})
        doldurulan.append(cid)
    if gonder is None:
        try:
            import _yorumcu  # gec yukleme: oto.py basinda dil modeli bagimliligi yok
            _yorumcu.hikaye_bosalt()  # yerel dil modeli bellekte kalmasin (48 GB)
        except Exception as hata:  # bosaltma hatasi pilotu durdurmaz
            if uyarilar is not None:
                uyarilar.append(f"karakter alanlari: yerel model bosaltilamadi ({hata})")
    return doldurulan


def _niyet_yurut(film, runner_fn, calistirilan, uyarilar):
    """Karti olmayan ya da yalniz taslak kartli AI planlari icin senaryo notundan LLM niyet karti uretir
    (model basarisizsa deterministik taslak kart korunur/olusturulur). Ardindan Durak 1 otomatik niyet onayini kaydeder."""
    film = Path(film)
    _planlari_bagla_pilot(film, uyarilar, yalniz_bagsizsa=True)
    yol = film / "03_previz" / "shotlist.json"
    sl = _json_oku_sessiz(yol, {}) or {}
    cont = _json_oku_sessiz(film / "continuity.json", {}) or {}
    onceki = []
    ai_ids = []
    yukseltilen = set()
    for shot in sl.get("shots") or []:
        not_ = str(shot.get("notes_tr") or "")
        if _sablon_plan(shot) or str(shot.get("engine") or "h3").lower() != "h3":
            onceki.append(not_)
            continue
        ai_ids.append(shot["id"])
        mevcut_kart = shot.get("niyet")
        taslak_mi = _taslak_niyet_mi(mevcut_kart)
        if mevcut_kart and not taslak_mi:
            onceki.append(not_)
            continue
        soz = ayirt_edici_soz(shot, onceki).strip()
        onceki.append(not_)
        yazildi = False
        if soz:
            args = ["yaz", str(film), shot["id"], soz, *(["--yeniden"] if taslak_mi else []), "--json"]
            rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "niyet", "niyet", args)
            if rc == 0:
                try:
                    j = json.loads(out)
                except ValueError:
                    j = {}
                if j.get("durum") == "eksik" and j.get("soru"):
                    uyarilar.append(f"{shot['id']}: niyet karti eksik: {j['soru']}")
                guncel_sl = _json_oku_sessiz(yol, {}) or {}
                g_shot = next((x for x in guncel_sl.get("shots") or [] if x.get("id") == shot["id"]), None)
                yazildi = bool(g_shot and g_shot.get("niyet"))
                if yazildi and taslak_mi:
                    yukseltilen.add(shot["id"])
            else:
                uyarilar.append(f"{shot['id']}: niyet karti dil modeliyle yazilamadi ({(err or out or '').strip()[-120:]}); otomatik taslak kart {'korundu' if taslak_mi else 'olusturuldu'}.")
        else:
            uyarilar.append(f"{shot['id']}: niyet karti icin not yok; otomatik taslak kart {'korundu' if taslak_mi else 'olusturuldu'}.")
        if not yazildi and not taslak_mi:
            guncel_sl = _json_oku_sessiz(yol, {}) or {}
            kart = _varsayilan_niyet_karti(shot, cont)
            yeni_shots = []
            for x in guncel_sl.get("shots") or []:
                if x.get("id") == shot["id"]:
                    x = {**_tarif.plana_uygula(x, kart), "niyet": kart}
                    if str(x.get("start_state") or "").strip().lower() in PLACEHOLDER_START_STATES:
                        x["start_state"] = kart["en"]["baslangic"]
                    if not str(x.get("action") or "").strip():
                        x["action"] = kart["en"]["eylem"]
                yeni_shots.append(x)
            _ortak.json_yaz(yol, {**guncel_sl, "shots": yeni_shots})
    # Durak 1 otomatik niyet onayi: her kartli AI plani icin (yoksa ya da taslaktan yukseltildiyse guncelle)
    onaylar = (_json_oku_sessiz(film / "onaylar.json", {}) or {}).get("onaylar") or {}
    mevcut_niyet_onay = onaylar.get("niyet") if isinstance(onaylar.get("niyet"), dict) else {}
    guncel_sl = _json_oku_sessiz(yol, {}) or {}
    for x in guncel_sl.get("shots") or []:
        sid = x.get("id")
        if sid in ai_ids and x.get("niyet") and (sid not in mevcut_niyet_onay or sid in yukseltilen):
            _calistir_kaydet(runner_fn, calistirilan, "niyet", "onay",
                             ["ver", str(film), "--kapi", "niyet", "--shot", sid,
                              "--not", "Otomatik pilot (Durak 1)", "--kaynak", "otomatik"])
    for grup in _ikiz_planlar(guncel_sl.get("shots") or []):
        uyarilar.append(f"{', '.join(grup)}: ayni baslangic durumu yazilmis; Storyboard'da planlari birbirinden ayirin.")
    _oto_bayrak(film, niyet_tamam=True)
    return None


def _isik_mekani(film, saat_id):
    """Isik referansi yalniz tek-mekanli filmde o mekanin plakasindan turetilir; coklu mekanli filmde
    binalarin/sehir siluetinin baska mekanlara sizmamasi icin None doner (saf isik karti uretilir)."""
    cont = _json_oku_sessiz(Path(film) / "continuity.json", {}) or {}
    locs = cont.get("locations") if isinstance(cont.get("locations"), dict) else {}
    if len(locs) != 1:
        return None
    refli = [m for m, k in locs.items() if isinstance(k, dict) and k.get("ref")]
    return refli[0] if len(refli) == 1 else None


ZENGIN_PILOT_MIN_KELIME = 12      # bundan kisa karakter/mekan tarifi referanstan once zenginlestirilir (model rastgele uydurmasin)
TUR_KAPISI_ARTIS = 17             # referans turu tutmazsa ayni kimlik bir kez bu kadar kaydirilmis tohumla yeniden uretilir


def _zenginlestir_kimlik(film, k, uyarilar):
    """Kisa karakter/mekan tarifini yerel modelle zenginlestirir; eski tarif `tarif_onceki`de saklanir, hata durdurmaz."""
    grup = {"karakter": "characters", "mekan": "locations"}.get(k["tur"])
    if not grup:
        return
    yol = Path(film) / "continuity.json"
    cont = _json_oku_sessiz(yol, {}) or {}
    ham = (cont.get(grup) or {}).get(k["id"])
    kayit = dict(ham) if isinstance(ham, dict) else {"description": str(ham or "")}
    tarif = _ortak.sureklilik_tarifi(kayit)
    if not tarif or _sureklilik.tarif_kelime(tarif) >= ZENGIN_PILOT_MIN_KELIME:
        return
    tur = _karakter.karakter_turu(kayit) if grup == "characters" else ""
    # Once sekme profili ('AI ile Oner' ve "Brief'ten oner" ile ayni cekirdek: senaryo kaniti, alanlardan birlesen tarif);
    # gecerli tasarim cikmazsa eski genel zenginlestirme.
    tasarim = _kart_oner.tasarimlar(Path(film), cont, grup, k["id"], adet=1)
    if tasarim:
        yeni = tasarim[0]["desc_en"]
    else:
        try:
            yeni = _sureklilik.zenginlestir_genel(grup, k["id"], tarif, tur=tur)
        except _sureklilik.OneriHatasi as exc:
            uyarilar.append(f"{k['id']}: tarif zenginlestirilemedi ({exc.mesaj}); kisa tarifle devam edildi.")
            return
    kayit.update(description=yeni, tarif_onceki=tarif, tarif_kaynak="otomatik")
    _ortak.json_yaz(yol, {**cont, grup: {**cont[grup], k["id"]: kayit}})


def _tur_denetle(aday, runner_fn, calistirilan):
    """('tamam', tur, giysili_mi) | ('yapilamadi', None, False): referans karedeki ozne turu ve giysisi (goru modeli)."""
    rc, out, _ = _calistir_kaydet(runner_fn, calistirilan, "referanslar", "gorsel", ["denetle", aday, "--karakter-tur", "--json"])
    try:
        j = json.loads(out)
        return ("tamam", j["tur"], bool(j.get("giysi"))) if rc == 0 else ("yapilamadi", None, False)
    except (ValueError, KeyError, TypeError):
        return "yapilamadi", None, False


def _tur_uygun(beklenen, tur, giysili):
    """Tur tutmali; hayvan ayrica giysisiz olmali (insan govdeli, gomlekli kedi 'hayvan' diye siniflanabiliyor)."""
    return tur == beklenen and not (beklenen == "hayvan" and giysili)


def _tur_kapisi(film, k, aday, args, runner_fn, calistirilan, uyarilar, sayfa=False):
    """Karakter referansinin turu beklenenle (insan | hayvan | yaratik) ayni mi: kedi insan ya da giysili cizildiyse bir kez +17 tohumla
    yeniden dener. Goru modeli yanit vermezse ya da iki denemede de tutmazsa (aday, False) doner: otomatik kilitlenmez.
    `sayfa=True`: aday karakter sayfasidir; tur sayfanin onden panelinde denetlenir, yenileme `gorsel sayfa` ile (tohumsuz) yapilir."""
    onek = "sayfa:" if sayfa else "aday:"
    bak = (lambda y: str(_referans.tek_gorunum(y))) if sayfa else str
    beklenen = _karakter.karakter_turu(((_json_oku_sessiz(Path(film) / "continuity.json", {}) or {}).get("characters") or {}).get(k["id"]))
    durum, tur, giysi = _tur_denetle(bak(aday), runner_fn, calistirilan)
    if durum == "yapilamadi":
        uyarilar.append(f"{k['id']}: Görü modeli yanıt vermedi; manuel kontrol gerekli (referans otomatik kilitlenmedi).")
        return aday, False
    if _tur_uygun(beklenen, tur, giysi):
        return aday, True
    # sayfa: tohum verilmez, `gorsel sayfa` kullanilmamis tohumu kendisi secer (+17 tohumlu sayfa diskte olabilir)
    yeniden = list(args) if sayfa else [*args, "--seed", str(42 + TUR_KAPISI_ARTIS)]
    rc, out, _ = _calistir_kaydet(runner_fn, calistirilan, "referanslar", "gorsel", yeniden)
    aday2 = _satirdan_yol(out, onek) if rc == 0 else None
    if aday2:
        durum2, tur2, giysi2 = _tur_denetle(bak(aday2), runner_fn, calistirilan)
        if durum2 == "tamam" and _tur_uygun(beklenen, tur2, giysi2):
            return aday2, True
    uyarilar.append(f"{k['id']}: referans {beklenen} olmali ama {tur}{' (giysili)' if giysi else ''} cizilmis; iki denemede de tutmadi, "
                    "otomatik kilitlenmedi (Gorsel sureklilik > Yeni aday).")
    return aday, False


def _kontrol_gerekli_isaretle(film, grup, kid, deger=True):
    yol = Path(film) / "continuity.json"
    cont = _json_oku_sessiz(yol, {}) or {}
    g = dict(cont.get(grup) or {})
    ham = g.get(kid)
    if ham is None:
        return
    kayit = dict(ham) if isinstance(ham, dict) else {"description": str(ham)}
    if deger:
        kayit["kontrol_gerekli"] = True
    else:
        kayit.pop("kontrol_gerekli", None)
    _ortak.json_yaz(yol, {**cont, grup: {**g, kid: kayit}})


def _mlx_dil_modellerini_bosalt(bekle_sn=1.5):
    """FLUX gorsel uretimi oncesi MLX-Serve'de yuklu dil modellerini bosaltir (48 GB Unified Memory guvenligi).
    Gorsel (flux/image) modellerine dokunmaz; ag/sunucu hatasinda sessizce devam eder."""
    return _mlx_istemci.baska_modelleri_bosalt(
        haric_iceren=("flux", "mflux", "z-image", "sdxl", "imagen"),
        bekle_sn=bekle_sn,
        urlopen_fn=urllib.request.urlopen,
    )


ONIZLEME_KAYNAKLARI = ("flux", "3b", "ikisi")


def onizleme_kaynagi(film):
    """Keyframe onizlemesinin kaynagi: onaylar.json `onizleme` (yonetmenin secimi), yoksa config `onizleme_kaynagi`, yoksa flux.
    flux: FLUX karesi (bugunku hat). 3b: Blender blockout + FLUX boyama (`blender kareler`). ikisi: FLUX adayi diskte kalir, 3B secilir."""
    secim = (_json_oku_sessiz(Path(film) / "onaylar.json", {}) or {}).get("onizleme")
    if secim in ONIZLEME_KAYNAKLARI:
        return secim
    ayar = _ortak.ayarlar().get("onizleme_kaynagi")
    return ayar if ayar in ONIZLEME_KAYNAKLARI else "flux"


def cekim_guvenli_mod(film):
    """H3 cekiminde guvenli mod (`--guvenli-mod`): onaylar.json `guvenli_mod` (yonetmenin film ayari), yoksa False."""
    secim = (_json_oku_sessiz(Path(film) / "onaylar.json", {}) or {}).get("guvenli_mod")
    return secim is True


def _etkin_guvenli_mod(film, guvenli_mod=False):
    import _h3_tahmin

    return _h3_tahmin.etkin_guvenli_mod(film, guvenli_mod)


def _h3_cekim_args(film, katman, adim_val, yeniden_dene, guvenli_mod=False, sadece=None):
    args = [str(film), "--katman", katman, "--adim", str(adim_val), "--yeniden-dene", str(yeniden_dene)]
    if _etkin_guvenli_mod(film, guvenli_mod):
        args.append("--guvenli-mod")
    secilen = [str(sid).strip() for sid in (sadece or []) if str(sid).strip()]
    if secilen:
        args.extend(["--sadece", ",".join(secilen)])
    return args


def _glb_otomatik_mi():
    """Hunyuan3D ile nesne GLB'si pilotta yalniz config `glb_otomatik: true` ise uretilir (varsayilan kapali:
    sonuc zayif; 3B icin Blender/PolyHaven ya da elle "3B model dene")."""
    return _ortak.ayarlar().get("glb_otomatik") is True


def _karakter_sayfasi_uret(film, k, runner_fn, calistirilan, uyarilar):
    """Karakter kimligi icin 10 panelli sayfa uretir (`gorsel sayfa`); tur kapisi onden panelde calisir.
    (sayfa png | None, gecti): None = sayfa uretilemedi, cagiran tek goruntulu yola duser."""
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "referanslar", "gorsel", ["sayfa", str(film), "--ad", k["id"]])
    sayfa = _satirdan_yol(out, "sayfa:") if rc == 0 else None
    if not sayfa:
        neden = (err or out or f"rc={rc}").strip()[-120:]
        uyarilar.append(f"{k['id']}: karakter sayfası üretilemedi, tek görüntülü referansla devam edildi ({neden})")
        return None, False
    return _tur_kapisi(film, k, sayfa, ["sayfa", str(film), "--ad", k["id"]], runner_fn, calistirilan, uyarilar, sayfa=True)


def _referanslar_yurut(film, runner_fn, calistirilan, uyarilar):
    """Referansi olmayan her kimlik icin 1 onizleme adayi + otomatik on-kilit (yonetmen degistirebilir).
    Kisa karakter/mekan tarifi once zenginlestirilir; ardindan FLUX oncesi MLX-Serve dil modeli bosaltilir."""
    f = str(film)
    _planlari_bagla_pilot(film, uyarilar, yalniz_bagsizsa=True)
    eksikler = [k for k in _sureklilik_kimlikleri(film) if not k["ref"]]
    for k in eksikler:
        _zenginlestir_kimlik(film, k, uyarilar)
    if eksikler and (runner_fn is None or runner_fn is _sinema_calistir):
        _mlx_dil_modellerini_bosalt()
    denenen = 0
    uretilen = 0
    for k in eksikler:
        denenen += 1
        args = [k["tur"], f, "--ad", k["id"], "--aday", "1"]
        mekan = _isik_mekani(film, k["id"]) if k["tur"] == "isik" else None
        if mekan:
            args += ["--mekan", mekan]   # ayni mekan yeniden isiklandirilir (deniz kiyisi terasi icat edilmez)
        aday = None
        if k["tur"] == "karakter" and _ortak.ayarlar().get("karakter_sayfasi_pilot", True):
            aday, gecti = _karakter_sayfasi_uret(film, k, runner_fn, calistirilan, uyarilar)
            if aday and not gecti:
                uretilen += 1
                _kontrol_gerekli_isaretle(film, k["grup"], k["id"], True)
                continue
        if aday:
            uretilen += 1   # sayfa uretildi ve tur kapisindan gecti
        else:   # sayfa kapali ya da uretilemedi: bugunku tek goruntulu yol
            kaynakli = _oto_kritik.referans_argv(film, k["id"]) if k["tur"] == "nesne" else None
            rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "referanslar", "gorsel", kaynakli or args)   # kritik: kaynaktan turet
            aday = _satirdan_yol(out, "aday:") if rc == 0 else None
            if not aday:
                uyarilar.append(f"{k['id']}: onizleme uretilemedi ({(err or out or '').strip()[-120:]})")
                continue
            uretilen += 1
            if k["tur"] == "karakter":
                aday, gecti = _tur_kapisi(film, k, aday, args, runner_fn, calistirilan, uyarilar)
                if not gecti:
                    _kontrol_gerekli_isaretle(film, k["grup"], k["id"], True)
                    continue
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "referanslar", "gorsel",
                                        ["onayla", f, k["bayrak"], k["id"], "--dosya", aday, "--kaynak", "otomatik"])
        if rc != 0:
            uyarilar.append(f"{k['id']}: on-kilit yazilamadi ({(err or out or '').strip()[-120:]})")
        else:
            _kontrol_gerekli_isaretle(film, k["grup"], k["id"], False)
            if k["tur"] == "nesne":
                cont_guncel = _json_oku_sessiz(Path(film) / "continuity.json", {}) or {}
                obj_kayit = (cont_guncel.get("objects") or {}).get(k["id"])
                ref_rel = obj_kayit.get("ref") if isinstance(obj_kayit, dict) else None
                ref_dosya = (Path(film) / ref_rel) if ref_rel else None
                if (ref_dosya is not None and ref_dosya.is_file() and ref_dosya.stat().st_size > 100
                        and not (isinstance(obj_kayit, dict) and obj_kayit.get("glb"))):
                    import _glb_kamera
                    if _glb_otomatik_mi() and _glb_kamera.hy3d_hazir()[0]:
                        rc_g, out_g, err_g = _calistir_kaydet(
                            runner_fn, calistirilan, "referanslar", "gorsel",
                            ["glb", f, "--nesne", k["id"]],
                        )
                        if rc_g != 0:
                            uyarilar.append(f"{k['id']}: 3D GLB uretilemedi ({(err_g or out_g or '').strip()[-120:]}); 2D referansla devam edildi.")
    if denenen > 0 and uretilen == 0:
        return f"0/{denenen} referans onizlemesi uretilemedi; gorsel model / MLX-Serve durumunu kontrol edin."
    _oto_bayrak(film, referanslar_tamam=True)
    return None


KAPI_SEEDLERI = ("42", "43")   # geriye donuk sabit (yeni akis plan bazli deterministik tohum kullanir)


def _plan_seedleri(film, shot_id):
    """Film + plan kimliginden deterministik 2 tohum (ardisik planlar ayni seed 42 karesini tekrarlamasin)."""
    import hashlib
    ham = hashlib.sha256(f"{Path(film).name}:{shot_id}:42".encode("utf-8")).digest()
    taban = 100 + (int.from_bytes(ham[:4], "big") % 900000)
    return (str(taban), str(taban + 1))


def _kare_uret_kaydet(film, shot_id, seed, runner_fn, calistirilan):
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "keyframes", "gorsel",
                                    ["kare", str(film), "--shot", shot_id, "--aday", "1", "--hangi", "baslangic", "--seed", seed])
    return (_satirdan_yol(out, "keyframe adayi:") if rc == 0 else None), (err or out or "")


def beklenen_insan(cont, shot):
    """Planda gorunmesi beklenen INSAN sayisi (kisi kapisi yalniz insani sayar; hayvan ve yaratik sayilmaz)."""
    karakterler = (cont or {}).get("characters") or {}
    return sum(1 for c in shot.get("characters") or [] if _karakter.karakter_turu(karakterler.get(c)) == "insan")


def kisi_durumu(kesin, belirsiz, beklenen, kesik=False):
    """'gecti' | 'belirsiz' | 'uyusmuyor'. Belirsiz: beklenen sayi kesin ile kesin+belirsiz arasinda (emin olunmayan
    figurler farki kapatabilir); kapi yine kontrol gerekli der, yalniz ek seed denenmez. Kesik yanitta (kalabalik kare,
    sayim yarim) kesin sayi alt sinirdir: beklenenden fazlaysa uyusmazlik kesin, degilse belirsiz."""
    if kesik:
        return "uyusmuyor" if kesin > beklenen else "belirsiz"
    if kesin == beklenen and belirsiz == 0:
        return "gecti"
    if kesin <= beklenen <= kesin + belirsiz:
        return "belirsiz"
    return "uyusmuyor"


def _kisi_denetle(kare, beklenen, runner_fn, calistirilan):
    """(kesin, belirsiz, kesik); sayilamazsa None (model kapali vb.). Eski cikti (belirsiz alani yok) belirsiz=0 sayilir."""
    rc, out, _ = _calistir_kaydet(runner_fn, calistirilan, "keyframes", "gorsel",
                                  ["denetle", kare, "--kisi", str(beklenen), "--json"])
    try:
        veri = json.loads(out) if rc == 0 else None
        if veri is None:
            return None
        return int(veri["kisi"]), int(veri.get("belirsiz") or 0), bool(veri.get("kesik"))
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _kisi_kapisi(shot_id, sayim, beklenen):
    """Tek karenin kisi sonucu: (agirlik, mesaj | None, kisi_izi, seed_kes)."""
    if sayim is None:
        iz = {"durum": "vlm_yok", "bulunan": None, "belirsiz": None, "beklenen": beklenen}
        return 1, f"{shot_id}: Görü modeli yanıt vermedi; manuel kontrol gerekli.", iz, True
    kesin, belirsiz, kesik = (*sayim, False)[:3]
    durum = kisi_durumu(kesin, belirsiz, beklenen, kesik)
    if durum == "gecti":
        return 0, None, {}, False
    iz = {"durum": durum, "bulunan": kesin, "belirsiz": belirsiz, "beklenen": beklenen, **({"kesik": True} if kesik else {})}
    if durum == "belirsiz" and kesik:
        return 1, (f"{shot_id}: kişi sayımı belirsiz (kare kalabalık, sayım tamamlanamadı; en az {kesin} net kişi, "
                   f"beklenen {beklenen}); kontrol gerekli."), iz, True
    if durum == "belirsiz":
        return 1, (f"{shot_id}: kişi sayımı belirsiz ({belirsiz} net olmayan figür, beklenen {beklenen}); "
                   "kontrol gerekli."), iz, True
    return abs(kesin - beklenen), (f"{shot_id}: keyframe'de {'en az ' if kesik else ''}{kesin} kisi var, beklenen "
                                   f"{beklenen}; kontrol gerekli (Storyboard'da yeniden uretin ya da bolgesel duzeltin)."), iz, False


def _kimlik_eksik_kisi_denetimi_mi(film, shot, cont):
    """characters=[] olan bagsiz (veya metninde kayitsiz insan/figur gecen) planda sahte 0-kisi alarmi onlemi."""
    if not isinstance(shot, dict):
        return False
    if shot.get("start_characters") or shot.get("characters"):
        return False
    brief_p = Path(film) / "00_brief" / "brief.md"
    brief_m = brief_p.read_text(encoding="utf-8") if brief_p.is_file() else ""
    anlatim_p = Path(film) / "00_brief" / "anlatim.md"
    anlatim_m = anlatim_p.read_text(encoding="utf-8") if anlatim_p.is_file() else ""
    plan_insansiz = (
        bool(shot.get("insan_yok"))
        or "no people" in str(shot.get("kacinilacaklar_en") or "").lower()
        or bool(_sureklilik_kalite._INSAN_YOK_RE.search(_plan_bagla.plan_metinleri(shot)["tam"]))
    )
    if (
        plan_insansiz
        or _sureklilik_kalite.film_insansiz_mi(brief_md=brief_m, anlatim=anlatim_m, shots=[shot])
        or "no people" in str((cont or {}).get("kacinilacaklar_en") or "").lower()
    ):
        return False
    return _plan_bagla.plan_bagsiz_mi(shot) or _plan_bagla.planda_kayitsiz_insan_var_mi(shot, cont)


def _kapili_kare(film, shot, runner_fn, calistirilan, uyarilar):
    """(kare, kontrol_gerekli, nesne_denetimi, kisi_izi). Kapilar: plandaki karakter sayisi (kisi) ve gerceklik kritik
    nesnenin yapi karti. Tutmazsa en fazla iki seed denenir (kisi sayimi belirsizse ya da model yanitsizsa denenmez);
    yine tutmazsa en az sorunlu kare secilir ve kontrol gerekli isaretlenir."""
    def calis(adim, komut, args):
        return _calistir_kaydet(runner_fn, calistirilan, adim, komut, args)

    cont = _json_oku_sessiz(Path(film) / "continuity.json", {}) or {}
    beklenen = beklenen_insan(cont, shot)
    kimlik_eksik = _kimlik_eksik_kisi_denetimi_mi(film, shot, cont)
    nesneler = _oto_kritik.denetlenecek_nesneler(film, shot)
    adaylar = []   # (agirlik, mesajlar, kare, denetim, kisi_izi)
    for seed in _plan_seedleri(film, shot["id"]):
        kare, cikti = _kare_uret_kaydet(film, shot["id"], seed, runner_fn, calistirilan)
        if not kare:
            if not adaylar:
                uyarilar.append(f"{shot['id']}: keyframe uretilemedi ({cikti.strip()[-120:]})")
            break
        sayim = _kisi_denetle(kare, beklenen, runner_fn, calistirilan)
        if kimlik_eksik and sayim is not None and (sayim[0] > 0 or sayim[1] > 0):
            _uyari_ekle(
                uyarilar,
                f"{shot['id']}: kimlik eksik (characters=[] bagsiz planda {sayim[0]} kisi goruldu; "
                "sahte kisi-sayisi hatasi verilmedi, once kimlik baglayin).",
            )
            agirlik, mesaj, kisi_izi, seed_kes = 0, None, {}, True
        else:
            agirlik, mesaj, kisi_izi, seed_kes = _kisi_kapisi(shot["id"], sayim, beklenen)
        mesajlar, denetim = ([mesaj] if mesaj else []), {}
        for nid in nesneler:
            gecti, sonuc = _oto_kritik.nesne_denetle(film, kare, nid, calis)
            if gecti is None:
                seed_kes = True
                agirlik += 1
                mesajlar.append(f"{shot['id']}: {nid} için görü modeli yanıt vermedi; manuel kontrol gerekli.")
                continue
            denetim[nid] = sonuc
            if not gecti:
                kotu = [m["ad"] for m in sonuc.get("maddeler") or [] if not m.get("uygun")]
                agirlik += max(1, len(kotu))
                mesajlar.append(f"{shot['id']}: {nid} yapi kartina uymuyor ({', '.join(kotu) or 'uyum dusuk'}); kontrol gerekli "
                                "(Storyboard'da yeniden uretin, referansi ya da yapi kartini gozden gecirin).")
        if not mesajlar:
            return kare, False, denetim, {}
        adaylar.append((agirlik, mesajlar, kare, denetim, kisi_izi))
        if seed_kes:
            break
    if not adaylar:
        return None, False, {}, {}
    _, mesajlar, kare, denetim, kisi_izi = min(adaylar, key=lambda x: x[0])
    uyarilar.extend(mesajlar)
    return kare, True, denetim, kisi_izi


def _bitis_karesi_gerekli(film, shot):
    """Iki kareli (FLF2V) planda end_keyframe dosyasi eksikse True."""
    kart = shot.get("niyet")
    if not isinstance(kart, dict):
        return False
    tur = kart.get("plan_turu")
    if not _tarif.tur_var_mi(tur) or not _tarif.tarif(tur).get("iki_kare"):
        return False
    bitis = str(shot.get("end_keyframe") or "").strip()
    return not (bitis and (Path(film) / bitis).is_file())


def _bitis_karesi_uret(film, shot, runner_fn, calistirilan, uyarilar, adim_id="keyframes"):
    """Eksik FLF2V bitis karesini uretir ve shotlist.json `end_keyframe` alanina yazar."""
    film = Path(film)
    yol = film / "03_previz" / "shotlist.json"
    rc, out, err = _calistir_kaydet(
        runner_fn, calistirilan, adim_id, "gorsel",
        ["kare", str(film), "--shot", shot["id"], "--aday", "1", "--hangi", "bitis", "--seed", _plan_seedleri(film, shot["id"])[0]],
    )
    kare = _satirdan_yol(out, "keyframe adayi:") if rc == 0 else None
    if not kare:
        if uyarilar is not None:
            uyarilar.append(f"{shot['id']}: bitis karesi uretilemedi ({(err or out or '').strip()[-120:]})")
        return None
    kp = Path(kare)
    rel = kp.resolve().relative_to(film.resolve()).as_posix() if kp.is_absolute() else kp.as_posix()
    guncel = _json_oku_sessiz(yol, {}) or {}
    guncel["shots"] = [
        {**x, "end_keyframe": rel} if x.get("id") == shot["id"] else x
        for x in guncel.get("shots") or []
    ]
    _ortak.json_yaz(yol, guncel)
    return rel


def _kare_bagla(film, shot_id, ek):
    """Plana keyframe alanlarini yazar; onceki karenin denetim izleri (_kapi.KARE_DENETIM_IZLERI) ve bayat izleri
    yeni kareye tasinmaz. Guncel keyframe_girdi_imzasi kaydedilir."""
    film = Path(film)
    yol = film / "03_previz" / "shotlist.json"
    cont = _json_oku_sessiz(film / "continuity.json", {}) or {}
    guncel = _json_oku_sessiz(yol, {}) or {}
    temizlenecek = set(_kapi.KARE_DENETIM_IZLERI) | set(_KEYFRAME_BAYAT_IZLERI)
    yeni_shots = []
    for x in guncel.get("shots") or []:
        if isinstance(x, dict) and x.get("id") == shot_id:
            temiz = {k: v for k, v in x.items() if k not in temizlenecek}
            birlesik = {**temiz, **ek}
            birlesik["keyframe_girdi_imzasi"] = _plan_bagla.keyframe_girdi_imzasi(birlesik, cont)
            birlesik["keyframe_durum"] = "taze"
            yeni_shots.append(birlesik)
        else:
            yeni_shots.append(x)
    guncel["shots"] = yeni_shots
    _ortak.json_yaz(yol, guncel)


def _flux_kare(film, shot, runner_fn, calistirilan, uyarilar):
    """Kapili FLUX karesi (bakis/anatomi/kisi denetimli). Donus: kare uretildi mi."""
    kare, kontrol, denetim, kisi_izi = _kapili_kare(film, shot, runner_fn, calistirilan, uyarilar)
    if not kare:
        return False
    kp = Path(kare)
    rel = kp.resolve().relative_to(Path(film).resolve()).as_posix() if kp.is_absolute() else kp.as_posix()
    _kare_bagla(film, shot["id"], {"keyframe": rel, "keyframe_kaynak": "otomatik",
                                   **({"keyframe_kontrol": "gerekli"} if kontrol else {}),
                                   **({"keyframe_denetim": denetim} if denetim else {}),
                                   **({"keyframe_kisi": kisi_izi} if kontrol and kisi_izi else {})})
    return True


def _uc_boyutlu_komutlar(film, shot):
    """3B onizleme: plan .blend'i (set-kur/sahne-kur) ve ilk+son karenin Blender blockout + FLUX boyamasi."""
    seed = _plan_seedleri(film, shot["id"])[0]
    return [*_blender_hazirlik_komutlari(film, shot),
            ("blender", ["kareler", str(film), "--shot", shot["id"], "--seed", seed, "--json"])]


def _json_satiri(out):
    for satir in reversed((out or "").strip().splitlines()):
        try:
            veri = json.loads(satir)
        except ValueError:
            continue
        if isinstance(veri, dict):
            return veri
    return {}


def _uc_boyutlu_kare(film, shot, runner_fn, calistirilan, uyarilar, yedek):
    """3B onizleme karesini uretip plana baglar. Basarisizlikta uyari yazar, pilotu durdurmaz. Donus: kare baglandi mi."""
    for komut, args in _uc_boyutlu_komutlar(film, shot):
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "keyframes", komut, args)
        if rc != 0:
            neden = (err or out or f"cikis {rc}").strip()[-200:]
            uyarilar.append(f"[3b] {shot['id']}: {args[0]} basarisiz ({neden}); {yedek}")
            return False
    sonuc = _json_satiri(out)
    kare = str(sonuc.get("keyframe") or "").strip()
    if not kare:
        uyarilar.append(f"[3b] {shot['id']}: Blender kare yolu donmedi; {yedek}")
        return False
    _kare_bagla(film, shot["id"], {"keyframe": kare, "keyframe_kaynak": "otomatik",
                                   **({"end_keyframe": sonuc["end_keyframe"]} if sonuc.get("end_keyframe") else {})})
    return True


def _onizleme_uret(film, shot, kaynak, runner_fn, calistirilan, uyarilar):
    """Secilen kaynaga gore keyframe onizlemesi. 3b basarisizsa FLUX'a duser; ikisi'nde FLUX adayi diskte kalir, 3B secilir."""
    if kaynak == "ikisi":
        _flux_kare(film, shot, runner_fn, calistirilan, uyarilar)
        _uc_boyutlu_kare(film, shot, runner_fn, calistirilan, uyarilar, "FLUX karesi kaldi.")
        return
    if kaynak == "3b" and _uc_boyutlu_kare(film, shot, runner_fn, calistirilan, uyarilar, "FLUX karesine dusuldu."):
        return
    _flux_kare(film, shot, runner_fn, calistirilan, uyarilar)


def _prompt_zengin_yurut(film, runner_fn, calistirilan, uyarilar, adim_id="keyframes"):
    """Taze zengin promptu olmayan H3 planlari icin `sinema.py prompt zenginlestir --hepsi --bayat --yaz --yeniden`.

    Onay degildir, onay dosyalarina yazmaz. Elle duzenlenmis kayit ezilmez (uyari). Hata pilotu durdurmaz: cekime
    eski kurucu prompt gider. Gunluk oto.json `prompt_zengin` alanina, komut calistirilan listesine (adim
    `prompt_zengin`), mesajlar `[prompt]` onekiyle uyarilara yazilir. LLM isi: MLX bellek kurali cagiranindir
    (keyframe ve H3 oncesi bosaltma bu adimdan SONRA kosar)."""
    film = Path(film)
    hedef, atlanan = _prompt_zengin.hedefler(film, hepsi=True, bayat=True)
    uyarilar.extend(f"[prompt] {u}" for u in atlanan)
    if not hedef:
        return None
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "prompt_zengin", "prompt",
                                    ["zenginlestir", str(film), "--hepsi", "--bayat", "--yaz", "--yeniden", "--json"])
    try:
        veri = json.loads(out or "{}")
    except ValueError:
        veri = {}
    planlar = veri.get("planlar") if isinstance(veri, dict) else None
    uretilen = [p["plan"] for p in planlar or [] if p.get("yazildi")]
    hata = None if rc == 0 else (err or out or f"cikis {rc}").strip()[-200:]
    for p in planlar or []:
        uyarilar.extend(f"[prompt] {p['plan']}: {u}" for u in p.get("uyarilar") or [])
        son = p.get("son_deneme") or {}
        if son:   # oz-denetim dususu: modelin son ciktisi kisaltilmis olarak gunluge (plan kaydina degil)
            ozet = "; ".join(f"{k}: {_prompt_zengin.kisalt(son[k], 140)}"
                             for k in ("subject_action", "camera_motion", "end_state") if son.get(k))
            uyarilar.append(f"[prompt] {p['plan']}: son deneme ({p.get('hata') or 'öz-denetim düştü'}): {ozet}")
    if hata:
        uyarilar.append(f"[prompt] Zengin prompt yazilamadi ({hata}); bu planlarda cekime eski kurucu prompt gider.")
    _oto_bayrak(film, prompt_zengin={"tarih": datetime.datetime.now().isoformat(timespec="seconds"), "adim": adim_id,
                                     "hedef": [s["id"] for s in hedef], "uretilen": uretilen, "hata": hata})
    return None


def _keyframes_yurut(film, runner_fn, calistirilan, uyarilar):
    """Karesi olmayan veya bayat olan her AI plani icin keyframe (ve iki_kare planlarda bitis karesi);
    kaynak=otomatik yazilir. Yonetmen korumali (kaynak=yonetmen, kilitli veya yonetmen onayli) kareler ASLA ezilmez."""
    film = Path(film)
    _planlari_bagla_pilot(film, uyarilar)
    _prompt_zengin_yurut(film, runner_fn, calistirilan, uyarilar)
    yol = film / "03_previz" / "shotlist.json"
    sl = _json_oku_sessiz(yol, {}) or {}
    cont = _json_oku_sessiz(film / "continuity.json", {}) or {}
    onaylar = _json_oku_sessiz(film / "onaylar.json", {}) or {}
    kimlik_var = any(isinstance(cont.get(g), dict) and bool(cont.get(g)) for g in _sureklilik.GRUPLAR)
    bosaltildi = False
    for shot in sl.get("shots") or []:
        if _sablon_plan(shot) or str(shot.get("engine") or "h3").lower() != "h3":
            continue
        if kimlik_var and _plan_bagla.plan_bagsiz_mi(shot):
            _uyari_ekle(uyarilar, f"{shot['id']}: plan kimliklere bagli degil")
        if not shot.get("keyframe"):
            mevcut = _diskte_keyframe(film, shot)
            if mevcut:
                guncel = _json_oku_sessiz(yol, {}) or {}
                guncel["shots"] = [
                    {**x, "keyframe": mevcut, "keyframe_kaynak": x.get("keyframe_kaynak") or "yonetmen"}
                    if x.get("id") == shot["id"] else x
                    for x in guncel.get("shots") or []
                ]
                _ortak.json_yaz(yol, guncel)
            else:
                if not bosaltildi and (runner_fn is None or runner_fn is _sinema_calistir):
                    _mlx_dil_modellerini_bosalt()
                    bosaltildi = True
                _onizleme_uret(film, shot, onizleme_kaynagi(film), runner_fn, calistirilan, uyarilar)
        else:
            bayat_neden = _keyframe_bayat_nedeni(film, shot, cont)
            if bayat_neden:
                korumali, koruma_neden = _keyframe_yonetmen_korumali(film, shot, onaylar=onaylar)
                if korumali:
                    _keyframe_bayat_isaretle(film, shot["id"], bayat_neden)
                    _uyari_ekle(
                        uyarilar,
                        f"{shot['id']}: keyframe bayat ({bayat_neden}), ancak yonetmen korumali ({koruma_neden}) "
                        "oldugu icin ezilmedi; Storyboard'da kendiniz yenileyebilirsiniz.",
                    )
                else:
                    if not bosaltildi and (runner_fn is None or runner_fn is _sinema_calistir):
                        _mlx_dil_modellerini_bosalt()
                        bosaltildi = True
                    _onizleme_uret(film, shot, onizleme_kaynagi(film), runner_fn, calistirilan, uyarilar)
        if _bitis_karesi_gerekli(film, shot):
            if not bosaltildi and (runner_fn is None or runner_fn is _sinema_calistir):
                _mlx_dil_modellerini_bosalt()
                bosaltildi = True
            _bitis_karesi_uret(film, shot, runner_fn, calistirilan, uyarilar, adim_id="keyframes")
    _oto_bayrak(film, keyframes_tamam=True)
    return None


def _durak1_adim_yurut(film, adim_id, adim_durum, runner_fn, calistirilan, uyarilar, otomatik_onay=True):
    """Bir Durak 1 adimini yurutur; hata varsa mesaj, yoksa None doner."""
    f = str(film)
    if adim_id == "look":
        if _look_belirli_mi(film):
            return None
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "look", "dna", ["oner", f, "--yaz"])
        return None if rc == 0 else (err or out or f"dna oner cikis {rc}").strip()[-400:]
    if adim_id == "sinopsis" and _dogrudan_yol(film)[0]:
        _sinopsis_atlandi_kaydet(film)
        return None
    if adim_id == "brief":
        if _ortak.brief_dolu_satir(Path(film) / "00_brief" / "brief.md") < _ortak.BRIEF_MIN_ALAN:
            return "brief zorunlu alanlari eksik (amac, sure, platform, bolge, GPU butcesi); once Brief'i doldurun."
        if not _anlatim_turet(film):
            return "anlatim yok ve brief'ten turetilemedi; Brief sekmesinde filmi bir iki cumleyle anlatin."
        uyarilar.append("Anlatim brief alanlarindan turetildi (00_brief/anlatim.md); dilediginizde kendi sozlerinizle degistirin.")
        return None
    if adim_id == "sureklilik":
        onceki_kar = set(((_json_oku_sessiz(Path(film) / "continuity.json", {}) or {}).get("characters") or {}).keys())
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, adim_id, "hikaye",
                                        ["sureklilik", f, "--yaz", "--kaynak", "otomatik", "--json"])
        if rc != 0:
            return (err or out or f"sureklilik cikis {rc}").strip()[-400:]
        j = _json_satiri(out)
        for u in (j.get("uyarilar") or []):
            _uyari_ekle(uyarilar, str(u))
        sonraki_kar = set(((_json_oku_sessiz(Path(film) / "continuity.json", {}) or {}).get("characters") or {}).keys())
        _sureklilik.donem_doldur(film, yaz=True)
        bos_kadro_hata = _bos_kadro_engeli(film)
        if bos_kadro_hata:
            _uyari_ekle(uyarilar, bos_kadro_hata)
            _oto_bayrak(film, sureklilik_tamam=False)
            return bos_kadro_hata
        yeni_kar = sorted(sonraki_kar - onceki_kar)
        if yeni_kar:
            _karakter_alan_on_doldur(film, yeni_kar, uyarilar)
        ipucu = (j.get("oneri") or {}).get("plan_baglari") if isinstance(j.get("oneri"), dict) else None
        _pilot_onerileri_terfi_ve_bagla(film, uyarilar, plan_baglari_ipucu=ipucu)
        _oto_bayrak(film, sureklilik_tamam=True)
        return None
    if adim_id == "baglanti":
        return _baglanti_yurut(film, runner_fn, calistirilan, uyarilar)
    if adim_id == "niyet":
        return _niyet_yurut(film, runner_fn, calistirilan, uyarilar)
    if adim_id == "kaynaklar":
        return _oto_kritik.kaynaklar_yurut(
            film, lambda aid, komut, args: _calistir_kaydet(runner_fn, calistirilan, aid, komut, args), uyarilar)
    if adim_id == "referanslar":
        return _referanslar_yurut(film, runner_fn, calistirilan, uyarilar)
    if adim_id == "keyframes":
        return _keyframes_yurut(film, runner_fn, calistirilan, uyarilar)
    if adim_id == "plan_taslagi":
        _sablon_planlari_temizle(film)
    for komut, args in _durak1_komutlari(film, adim_id, adim_durum):
        if komut == "hikaye" and args[0] == "sekans-oner" and _sahne_sayisi(film) < PILOT_SEKANS_MIN_SAHNE:
            uyarilar.append(f"Sekans yazilmadi: {_sahne_sayisi(film)} sahne (pilot {PILOT_SEKANS_MIN_SAHNE}+ sahnede perde yazar); "
                            "gerekirse Hikaye > Sekanslar'dan onerin.")
            continue
        if komut == "hikaye" and args and args[0] == "senaryo":
            gecis1_mi = False
            if "--gecis" in args:
                idx_g = args.index("--gecis")
                gecis1_mi = idx_g + 1 < len(args) and str(args[idx_g + 1]) == "1"
            if not gecis1_mi:
                bos_kadro_hata = _bos_kadro_engeli(film)
                if bos_kadro_hata:
                    _uyari_ekle(uyarilar, bos_kadro_hata)
                    _oto_bayrak(film, sureklilik_tamam=False)
                    return bos_kadro_hata
        onceki_kar_cmd = (
            set(((_json_oku_sessiz(Path(film) / "continuity.json", {}) or {}).get("characters") or {}).keys())
            if (komut == "hikaye" and args and args[0] == "sureklilik")
            else None
        )
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, adim_id, komut, args)
        if rc != 0 and komut == "hikaye" and args[0] in UYARILI_SENARYO_KOMUTLARI:
            uyarilar.append(f"{args[0]} calismadi, pilot devam ediyor: {(err or out or f'cikis {rc}').strip()[-300:]}")
            continue
        if rc != 0:
            return (err or out or f"{komut} cikis {rc}").strip()[-400:]
        if onceki_kar_cmd is not None:
            j = _json_satiri(out)
            for u in (j.get("uyarilar") or []):
                _uyari_ekle(uyarilar, str(u))
            sonraki_kar_cmd = set(((_json_oku_sessiz(Path(film) / "continuity.json", {}) or {}).get("characters") or {}).keys())
            _sureklilik.donem_doldur(film, yaz=True)
            bos_kadro_hata = _bos_kadro_engeli(film)
            if bos_kadro_hata:
                _uyari_ekle(uyarilar, bos_kadro_hata)
                _oto_bayrak(film, sureklilik_tamam=False)
                return bos_kadro_hata
            yeni_kar_cmd = sorted(sonraki_kar_cmd - onceki_kar_cmd)
            if yeni_kar_cmd:
                _karakter_alan_on_doldur(film, yeni_kar_cmd, uyarilar)
            ipucu = (j.get("oneri") or {}).get("plan_baglari") if isinstance(j.get("oneri"), dict) else None
            _pilot_onerileri_terfi_ve_bagla(film, uyarilar, plan_baglari_ipucu=ipucu)
    if adim_id == "plan_taslagi":
        _pilot_onerileri_terfi_ve_bagla(film, uyarilar)
    if adim_id == "storyboard_tahta":
        onaylar = (_json_oku_sessiz(Path(film) / "onaylar.json", {}) or {}).get("onaylar") or {}
        if not isinstance(onaylar.get("storyboard"), dict) and not otomatik_onay:
            uyarilar.append("Storyboard onayi yonetmene kalir: tahtayi inceleyip kendi sozunuzle onaylayin (pilot onay vermez).")
        elif not isinstance(onaylar.get("storyboard"), dict) and _kilit1_kaldirildi(film):
            uyarilar.append(_kilit1_uyarisi(film))      # yonetmen KILIT 1'i kaldirdi: pilot onayi geri yazmaz (baslat burada durur)
        elif not isinstance(onaylar.get("storyboard"), dict):
            rc, out, err = _calistir_kaydet(runner_fn, calistirilan, adim_id, "onay",
                                            ["ver", f, "--kapi", "storyboard", "--not", "Otomatik pilot (Durak 1)", "--kaynak", "otomatik"])
            if rc != 0:
                return (err or out or f"onay storyboard cikis {rc}").strip()[-400:]
    return None


def _baglanti_sorunu_var(stdout):
    try:
        j = json.loads(stdout)
    except Exception:  # noqa: BLE001
        return None
    if not isinstance(j, dict):
        return None
    parcalar = []
    detaysiz = j.get("detaysiz") or []
    if detaysiz:
        parcalar.append(f"detaysiz sahne ({', '.join(str(x) for x in detaysiz)})")
    sahnesiz = j.get("planlar_sahnesiz") or []
    if sahnesiz:
        parcalar.append(f"sahnesiz plan ({', '.join(str(x) for x in sahnesiz)})")
    planisiz = j.get("sahne_planisiz") or []
    sayilar = j.get("sayilar") if isinstance(j.get("sayilar"), dict) else None
    plan_sayisi = j["gercek_plan"] if isinstance(j.get("gercek_plan"), int) else (sayilar.get("plan") if (sayilar and "plan" in sayilar) else None)
    if planisiz and (plan_sayisi is None or plan_sayisi > 0):
        parcalar.append(f"plansiz sahne ({', '.join(str(x) for x in planisiz)})")
    if parcalar:
        return "baglanti denetiminde sorun bulundu: " + "; ".join(parcalar)
    sorunlar = j.get("sorunlar") or j.get("hatalar") or []
    if sorunlar:
        return f"baglanti denetiminde {len(sorunlar)} sorun bulundu; once continuity.json'u duzeltin."
    if j.get("temiz") is False and not _yeni_oneriler(stdout):
        return "baglanti denetimi temiz degil; continuity.json baglantilarini kontrol edin."
    return None


def _yeni_oneriler(stdout):
    try:
        j = json.loads(stdout)
    except Exception:  # noqa: BLE001
        return []
    if not isinstance(j, dict):
        return []
    yeni = j.get("eksik_kayit")
    if not isinstance(yeni, list):
        yeni = j.get("yeni_oneriler") or []
    return yeni if isinstance(yeni, list) else []


def _mlx_bosalt(bekle_en_fazla=8.0):
    """MLX-Serve'de yuklu modelleri H3 oncesi bellekten bosaltir ve RSS'in dusmesini bekler."""
    import _kapi

    bosaltilan = _mlx_istemci.baska_modelleri_bosalt(urlopen_fn=urllib.request.urlopen)
    if bosaltilan and bekle_en_fazla > 0:
        son = time.monotonic() + bekle_en_fazla
        while time.monotonic() < son:
            if _kapi.mlx_rss_gb() <= _kapi.MLX_RSS_GB_MAX:
                break
            time.sleep(0.3)
    return bosaltilan


def _cue_sheet_oku(film):
    for rel in ("06_ses/cue_sheet.json", "06_ses/muzik/cue_sheet.json"):
        p = Path(film) / rel
        if p.exists():
            return p, _json_oku_sessiz(p, {})
    return None, {}


def _en_iyi_muzik_adayi(film, cid, cue):
    cdir = Path(film) / "06_ses" / "muzik" / "cues" / cid
    qc = _json_oku_sessiz(cdir / "qc.json", [])
    if isinstance(qc, list) and qc:
        sirali = sorted(
            [x for x in qc if isinstance(x, dict) and x.get("dosya")],
            key=lambda x: float(x.get("puan") or 0),
            reverse=True,
        )
        if sirali:
            return sirali[0]["dosya"]
    if cue.get("adaylar"):
        return cue["adaylar"][-1]
    if cdir.is_dir():
        wavs = sorted(p for p in cdir.glob("aday*.wav") if p.is_file())
        if wavs:
            return str(wavs[-1].relative_to(film))
    return None


def _take_puanla(satir, stil=None):
    katman = str(satir.get("katman") or "taslak").strip().lower()
    puan = KATMAN_PUAN.get(katman, 10.0)
    kapi = str(satir.get("kapi") or "").strip().upper()
    if kapi == "GECTI":
        puan += 20.0
    elif kapi == "RED":
        puan -= 15.0
    try:
        gur = float(satir.get("gurultu") or 0)
        puan -= min(10.0, max(0.0, gur) * 2.0)
    except ValueError:
        pass
    yon = _stil.hareket_yonu(stil)
    if yon:
        try:
            akis = float(satir.get("orta_akis") or 0)
        except ValueError:
            akis = 0.0
        puan += yon * min(max(akis, 0.0) / STIL_AKIS_TAVAN, 1.0) * STIL_HAREKET_PUANI
    return puan


DAILIES_DISI_KAPILAR = frozenset({"RED", "HATA", "ONIZLEME"})
DAILIES_DISI_KARARLAR = frozenset({"RED", "YEDEK"})


def _yedek_uyarilari(film):
    """Secilmemis, yalniz YEDEK take'i olan planlar icin uyari (Faz 1.3: gurultu RED'i hata degil)."""
    gruplar = {}
    for r in _take_log_satirlari(film):
        gruplar.setdefault(r.get("shot") or "", []).append(str(r.get("karar") or "").strip().upper())
    yedekli = [sid for sid, kararlar in gruplar.items()
               if sid and "YEDEK" in kararlar and "SECILDI" not in kararlar]
    if not yedekli:
        return []
    return [f"{', '.join(yedekli)}: yalnız gürültüden RED aldı, en düşük gürültülü take YEDEK; yönetmen dailies'te "
            "seçsin (seçilmezse kurguda plan boş kalır)."]


def _dailies_adayi_mi(satir):
    """RED, HATA, ONIZLEME, durdurulmus (yarim) ve yonetmen RED/YEDEK take'leri oto-secime aday degildir."""
    kapi = str(satir.get("kapi") or "").strip().upper()
    karar = str(satir.get("karar") or "").strip().upper()
    return (
        kapi not in DAILIES_DISI_KAPILAR
        and karar not in DAILIES_DISI_KARARLAR
        and str(satir.get("hata_sinifi") or "").strip().lower() != "durduruldu"
    )


def _dailies_oto_sec(film, *, dosya_dogrula=False):
    """take-log.csv'de SECILDI olmayan her plan icin en yuksek puanli take'i SECILDI isaretler."""
    p = Path(film) / "04_cekim" / "take-log.csv"
    if not p.exists():
        return 0
    with p.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        sutunlar = list(reader.fieldnames or [])
        satirlar = list(reader)
    if not satirlar or not sutunlar:
        return 0

    gruplar = {}
    for idx, r in enumerate(satirlar):
        sid = r.get("shot") or ""
        if sid:
            gruplar.setdefault(sid, []).append(idx)

    stil = _stil.brief_stil(film)
    degisti = 0
    for _, indeksler in gruplar.items():
        if dosya_dogrula:
            zaten_secili = any(_secili_take_kullanilabilir(film, satirlar[i]) for i in indeksler)
        else:
            zaten_secili = any(
                str(satirlar[i].get("karar") or "").strip().upper() == "SECILDI"
                and str(satirlar[i].get("kapi") or "").strip().upper() not in ("HATA", "ONIZLEME")
                and str(satirlar[i].get("hata_sinifi") or "").strip().lower() != "durduruldu"
                for i in indeksler
            )
        if zaten_secili:
            continue
        adaylar = [
            i for i in indeksler
            if _dailies_adayi_mi(satirlar[i])
            and (not dosya_dogrula or _take_dosya_gecerli(film, satirlar[i].get("take")))
        ]
        if not adaylar:
            continue
        en_iyi = max(adaylar, key=lambda i: (_take_puanla(satirlar[i], stil), i))
        satirlar[en_iyi]["karar"] = "SECILDI"
        degisti += 1

    if degisti:
        with p.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=sutunlar)
            w.writeheader()
            for r in satirlar:
                w.writerow({k: r.get(k, "") for k in sutunlar})
    return degisti


def _en_yeni_ses_dosyasi(film):
    film = Path(film)
    adaylar = [
        film / "06_ses" / "mix" / "mix_youtube_14lufs.wav",
        film / "06_ses" / "muzik" / "MX_tam.wav",
    ]
    mix_dir = film / "06_ses" / "mix"
    if mix_dir.is_dir():
        adaylar = [adaylar[0], *sorted(mix_dir.glob("mix-v*.wav"), reverse=True), adaylar[1]]
    for p in adaylar:
        if p.is_file():
            return p.relative_to(film).as_posix()
    _, cs = _cue_sheet_oku(film)
    for c in cs.get("cues") or []:
        sec = c.get("secili")
        if sec and (film / sec).is_file():
            return str(sec)
    return None


EFEKT_KAZANC_ARTIS_DB = 3.0      # olculdu (v11): efektler muzigin ~12 dB altinda, kurguda duyulmuyordu; ses plani -6 dB'yi -3 dB yapar


def _efekt_kazanci(rol, gain_db):
    """Otomatik yerlesen efektin kurgu kazanci: efektler kisik kalmasin diye +EFEKT_KAZANC_ARTIS_DB (en cok 0 dB)."""
    g = float(gain_db)
    return round(min(0.0, g + EFEKT_KAZANC_ARTIS_DB), 2) if rol == "effects" else g


def _muzik_bas_sessizligi(yol):
    """Muzik dosyasinin basindaki sessizligin bitisi (sn) ya da None (ffmpeg silencedetect)."""
    try:
        r = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-t", "4", "-i", str(yol), "-af",
                            f"silencedetect=noise={_ses_gecis.SESSIZLIK_ESIK_DB}dB:d=0.05", "-f", "null", "-"],
                           capture_output=True, text=True, check=False, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return _ses_gecis.sessizlik_bitisi(r.stderr)


def _klip_sureleri(film, ed):
    """Kurgudaki her klibin tutulan suresi (sn); okunamayan klip varsa bos liste (yerlesim aynen kalir)."""
    fps = int(ed.get("fps") or 24)
    sureler = []
    for k in ed.get("klipler") or []:
        if not k.get("take"):
            return []
        g = int(k.get("giris", 0)) / fps
        c = int(k["cikis"]) / fps if "cikis" in k else _ortak.ffprobe_sure(Path(film) / k["take"])
        if not c or c - g <= 0:
            return []
        sureler.append(round(c - g, 6))
    return sureler


def _edit_json_hazirla(film):
    """SECILDI take'lerden ve secili muzikten 05_kurgu/edit.json'i otomatik doldurur."""
    film = Path(film)
    sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {"shots": []})
    log = _take_log_satirlari(film)
    ed_yol = film / "05_kurgu" / "edit.json"
    ed = _json_oku_sessiz(
        ed_yol,
        {"fps": int(sl.get("fps") or 24), "baslik": sl.get("film") or film.name, "cozunurluk": _varsayilan_cozunurluk(sl), "klipler": [], "ses": []},
    )
    secili_by_shot = {}
    for r in log:
        if str(r.get("karar") or "").upper() == "SECILDI" and r.get("shot") and r.get("take"):
            secili_by_shot[r["shot"]] = r["take"]

    klipler = []
    sirali_idler = [s["id"] for s in sl.get("shots") or [] if s.get("id")]
    for sid in sirali_idler + [k for k in secili_by_shot if k not in sirali_idler]:
        t = secili_by_shot.get(sid)
        if t:
            klipler.append({"shot": sid, "take": f"04_cekim/takes/{t}.mp4"})
    if klipler:
        ed["klipler"] = _gecisleri_esle(film, klipler, int(ed.get("fps") or 24))

    if not any(x.get("rol") == "music" for x in ed.get("ses") or []):
        ses_rel = _en_yeni_ses_dosyasi(film)
        if ses_rel:
            muzik = {"dosya": ses_rel, "at": 0.0, "rol": "music", "gain_db": 0}
            kirp = _ses_gecis.bas_kirpma_sn(_muzik_bas_sessizligi(film / ses_rel))
            if kirp:                                # film sessiz acilmasin: muzigin basindaki bosluk kirpilir
                muzik.update({"trim": kirp, "fade_in": 0.05})
            ed["ses"] = [muzik, *(ed.get("ses") or [])]
    # otomatik efekt/ortam yerlesimi: eskiler cikar, uretilmis olanlar yerlesir (elle eklenen ses korunur)
    sfx = [{"dosya": it["out"], "at": y["at"], "sure": y["sure"], "rol": it["rol"],
            "gain_db": _efekt_kazanci(it["rol"], it.get("gain_db", -12)),
            "ad": it["id"], "kaynak": "otomatik",
            **({"fade_in": 0.5, "fade_out": 0.5} if it["rol"] == "ambience" else {"fade_in": 0.25, "fade_out": 0.25})}
           for it in _sfx_ogeleri(film) if (film / it["out"]).is_file() for y in it.get("yerlesim") or []]
    sfx = _sfx_gercek_sureye_esle(film, ed, sfx) + _olay_sfx_yerlestir(film, ed)
    ed["ses"] = [x for x in ed.get("ses") or [] if x.get("kaynak") != "otomatik"] + sfx
    # dissolve ortusmesine gore efekt zamani + kesmeye ses koprusu (otomatik efektler; muzik/ortam/elle ses aynen)
    sureler = _klip_sureleri(film, ed)
    if len(sureler) >= 2:
        ed["ses"] = _ses_gecis.hizala(ed["ses"], ed.get("klipler") or [], sureler, int(ed.get("fps") or 24))
    if ed.get("ses"):
        ed["klip_sesi_db"] = None

    ed_yol.parent.mkdir(parents=True, exist_ok=True)
    _ortak.json_yaz(ed_yol, ed)
    return ed


def _olay_sfx_yerlestir(film, ed):
    """Goruntu olaylarindan uretilen efektleri (kaynak='olay') kurgudaki klibin TUTULAN araligina yerlestirir:
    olay baslangici klip icindeki gercek anindan baslar; klip kesildiyse olay kirpilir (baslangic kesildiyse trim)."""
    film = Path(film)
    plan = _json_oku_sessiz(film / "06_ses" / "sound.json", {}) or {}
    items = [i for i in plan.get("items") or [] if i.get("kaynak") == "olay" and i.get("olay") and (film / i["out"]).is_file()]
    if not items:
        return []
    fps = int(ed.get("fps") or 24)
    araliklar, t = {}, 0.0
    for k in ed.get("klipler") or []:
        if not k.get("take"):
            continue
        g = int(k.get("giris", 0)) / fps
        c = int(k["cikis"]) / fps if "cikis" in k else _ortak.ffprobe_sure(film / k["take"])   # cikis yoksa takenin sonu
        araliklar.setdefault(k["take"], (t, g, c))
        t += max(0.0, c - g)
    sonuc = []
    for it in items:
        o = it["olay"]
        if o["take"] not in araliklar:
            continue
        t0, g, c = araliklar[o["take"]]
        bas, bit = max(o["bas"], g), min(o["bit"], c)
        if bit - bas < 0.3:
            continue
        kayit = {"dosya": it["out"], "at": round(t0 + (bas - g), 3), "sure": round(bit - bas, 3), "rol": "effects",
                 "gain_db": it.get("gain_db", -6.0), "ad": it["id"], "kaynak": "otomatik", "not": it.get("not_tr") or "",
                 "olay": {"take": o["take"], "bas": o["bas"], "bit": o["bit"]}}
        if bas > o["bas"]:
            kayit["trim"] = round(bas - o["bas"], 3)
        sonuc.append(kayit)
    return sonuc


def _olay_sfx_yurut(film, runner_fn, calistirilan, uyarilar):
    """Secili take'lerin goruntusunden olay tabanli efekt uretir. Goru modeli yoksa senaryo notlu efektler kalir (uyari)."""
    f = str(film)
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "sfx", "hikaye", ["olay-sfx", f, "--yaz", "--json"])
    if rc != 0:
        uyarilar.append("Goruntuden olay cikarilamadi, senaryo notlu efektler kullanildi: " + (err or out or f"cikis {rc}").strip()[-160:])
        return
    plan = Path(film) / "06_ses" / "sound.json"
    if not plan.is_file():
        return
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "sfx", "medya", ["toplu", str(plan)])
    if rc != 0:
        uyarilar.append("Olay efektleri uretilemedi: " + (err or out or f"cikis {rc}").strip()[-160:])


def _gecis_tercihleri(film):
    """shotlist `gecis` alani -> {plan_id: "kesme"|"dissolve"}; bos/"otomatik" = otomatik (eslestirme + gerekirse yumusak gecis)."""
    ad = {"kesme": "kesme", "cut": "kesme", "hard-cut": "kesme", "dissolve": "dissolve"}
    sl = _json_oku_sessiz(Path(film) / "03_previz" / "shotlist.json", {}) or {}
    return {x["id"]: ad[str(x.get("gecis") or "").strip().lower()] for x in sl.get("shots") or []
            if isinstance(x, dict) and x.get("id") and str(x.get("gecis") or "").strip().lower() in ad}


def _gecisleri_esle(film, klipler, fps):
    """Ardisik planlar arasinda kare benzerligiyle eslesen kesme/giris uygular; raporu 05_kurgu/gecis.json'a yazar.
    Sert gorunum atlamasi (fark >= 0.008) kalan kesmelere yumusak sinematik dissolve (0.25 sn) ekler.
    Planin `gecis` alani "kesme"/"dissolve" ise o cift icin otomatik eslestirme/kirpma YAPILMAZ (sure korunur);
    "dissolve" acikca 0.25 sn yumusak gecis ekler, "kesme" hicbir sey eklemez.
    Okunamayan videolarda klipler aynen kalir (hata rapora yazilir, pilot durmaz)."""
    film = Path(film)
    elle = _gecis_tercihleri(film)
    try:
        yeni, rapor = _gecis.planla_ve_uygula(film, klipler, fps, elle=elle)
        sert_hedefler = set()
        for g in rapor or []:
            if g.get("elle"):
                continue
            skor = float((g.get("skor") if g.get("uygulandi") else g.get("onceki_skor")) or 0.0)
            if (g.get("sert") or skor >= 0.008) and g.get("kime"):
                sert_hedefler.add(g["kime"])
        yeni = [dict(k) for k in yeni]
        for idx in range(1, len(yeni)):
            hedef = yeni[idx].get("shot")
            if yeni[idx].get("gecis"):
                continue
            if elle.get(hedef) == "dissolve" or hedef in sert_hedefler:
                yeni[idx]["gecis"] = "dissolve"
                yeni[idx]["gecis_sn"] = 0.25
        veri = {"gecisler": rapor}
    except Exception as e:  # cv2 yok / video okunamadi: kurgu yine de kurulur
        yeni, veri = klipler, {"gecisler": [], "hata": str(e)[:200]}
    (film / "05_kurgu").mkdir(parents=True, exist_ok=True)
    _ortak.json_yaz(film / "05_kurgu" / "gecis.json", veri)
    return yeni


def _gecis_uyarilari(film, uyarilar):
    veri = _json_oku_sessiz(Path(film) / "05_kurgu" / "gecis.json", {}) or {}
    for g in veri.get("gecisler") or []:
        if g.get("sert"):
            uyarilar.append(f"{g['kimden']} -> {g['kime']}: kamera/gorunum atliyor (fark {g['skor'] if g['uygulandi'] else g['onceki_skor']}); "
                            f"{'eslesen kesme uygulandi ama ' if g['uygulandi'] else ''}gecis hala gorunur. Bu plan icin zincir (onceki karenin devami) onerilir.")
    if veri.get("hata"):
        uyarilar.append("Gecis eslestirme yapilamadi: " + veri["hata"])


def _klip_sure_ve_tepe(film, klip, hareket, fps):
    """Kurgudaki klibin tutulan suresi (sn) ve hareket tepe ani (klip basina goreli sn | None)."""
    film = Path(film)
    if "cikis" in klip:
        giris, cikis = int(klip.get("giris", 0)), int(klip["cikis"])
        sure = (cikis - giris) / fps
    else:
        giris = int(klip.get("giris", 0))
        sure = max(0.0, _ortak.ffprobe_sure(film / klip["take"]) - giris / fps)   # cikis yoksa takenin sonuna kadar
    kayit = hareket.get(klip.get("take") or "") or {}
    tepe = belirgin_tepe(kayit.get("egri") or [], kayit.get("analiz_fps") or 12, giris / fps, giris / fps + sure) if sure else None
    return sure, tepe


def _sfx_gercek_sureye_esle(film, ed, sfx):
    """Efekt/ortam yerlesimleri ses taslagindaki PLAN surelerine gore hesaplanir; gercek take'ler genelde daha kisadir.
    Plan sahne sureleri ile kurgudaki gercek (kesilmis) klip sureleri esit sayidaysa yerlesimler klip icindeki oransal
    konumla tasinir; klipte tek efekt varsa hareket tepe animina oturur. Sureler okunamazsa ya da sayilar uyusmuyorsa
    yerlesim aynen kalir."""
    taslak = _json_oku_sessiz(Path(film) / "06_ses" / "ses_taslagi.json", {}) or {}
    planli = [round(float(s["cikis"]) - float(s["giris"]), 3) for s in taslak.get("sahneler") or []
              if s.get("giris") is not None and s.get("cikis") is not None]
    klipler = [k for k in ed.get("klipler") or [] if k.get("take")]
    if not sfx or not planli or len(planli) != len(ed.get("klipler") or []) or len(klipler) != len(planli):
        return sfx
    fps = int(ed.get("fps") or 24)
    hareket = _json_oku_sessiz(Path(film) / "05_kurgu" / "hareket.json", {}) or {}
    olcum = [_klip_sure_ve_tepe(film, k, hareket, fps) for k in klipler]
    gercek = [o[0] for o in olcum]
    if any(g <= 0 for g in gercek):
        return sfx
    return ses_yeniden_yerlestir(sfx, planli, gercek, tepeler=[o[1] for o in olcum])


def _yazili_kod_plani_var(shots):
    """Kod ile uretilen planlardan en az birinde yazi bindirmesi (`yazi.baslik`) var mi."""
    return any(
        str(s.get("engine") or "").lower() == "kod"
        and isinstance(s.get("yazi"), dict) and str(s["yazi"].get("baslik") or "").strip()
        for s in shots
    )


def _overlay_var(film):
    d = Path(film) / "03_previz" / "kod" / "overlays"
    if not d.is_dir():
        return False
    return any(d.iterdir())


def _en_yeni_rough_mp4(film):
    film = Path(film)
    for klasor in (film / "05_kurgu" / "rough", film / "05_kurgu"):
        if klasor.is_dir():
            mp4ler = sorted(
                (p for p in klasor.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_UZANTI),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if mp4ler:
                return mp4ler[0]
    return None


def _adim_varsayilan(katman, adim_val):
    if adim_val is None:
        if katman == "taslak":
            return 4
        if katman == "kilit":
            return 8
        return 6
    return int(adim_val)


MUZIK_ADAY = 2


def _muzik_komutlari(film):
    """(tema onayi gerekiyor mu, secilmemis cue id'leri). Yonetmenin sectigi cue'ya dokunulmaz."""
    _, cs = _cue_sheet_oku(film)
    cues = cs.get("cues") or []
    bos = [c for c in cues if c.get("id") and not c.get("secili")]
    tema = (bos[0].get("tema") or "A") if bos else None
    return tema, [c["id"] for c in bos]


def _mlx_erisilemiyor_mu(mesaj):
    """Hata metni MLX-Serve'in kapali/ulasilamaz oldugunu gosteriyorsa True."""
    kat = str(mesaj or "").translate(str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")).lower()
    return any(isaret in kat for isaret in _MLX_ERISIM_ISARETLERI)


def _muzik_yurut(film, runner_fn, calistirilan):
    """Her secilmemis cue: MUZIK_ADAY aday -> QC -> en yuksek puanli aday secilir; sonda tek birlestirme."""
    f = str(film)
    tema, cue_idleri = _muzik_komutlari(film)
    if not cue_idleri:
        _oto_bayrak(film, muzik_tamam=True, muzik_bekleme_nedeni=None)
        return None
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "muzik", "onay",
                                    ["ver", f, "--kapi", "tema", "--tema", tema, "--kaynak", "otomatik", "--not", "Otomatik pilot (Durak 2)"])
    if rc != 0:
        return (err or out or f"onay cikis {rc}").strip()[-400:]
    secilen = 0
    for cid in cue_idleri:
        for komut, args in (("besteci", ["uret", f, "--cue", cid, "--mod", "metin", "--aday", str(MUZIK_ADAY)]),
                            ("besteci", ["qc", f, "--cue", cid])):
            rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "muzik", komut, args)
            if rc != 0:
                return f"{cid}: " + (err or out or f"{komut} cikis {rc}").strip()[-400:]
        _, cs = _cue_sheet_oku(film)
        cue = next((c for c in cs.get("cues") or [] if c.get("id") == cid), {})
        en_iyi = _en_iyi_muzik_adayi(film, cid, cue)
        if not en_iyi:
            continue
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "muzik", "besteci", ["sec", f, "--cue", cid, "--dosya", en_iyi])
        if rc != 0:
            return f"{cid}: " + (err or out or f"sec cikis {rc}").strip()[-400:]
        secilen += 1
    if secilen:
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "muzik", "besteci", ["birlestir", f])
        if rc != 0:
            return (err or out or f"birlestir cikis {rc}").strip()[-400:]
    oto = _oto_oku(film)
    oto["muzik_tamam"] = True
    oto.pop("muzik_bekleme_nedeni", None)
    _oto_yaz(film, oto)
    return None


def _sfx_yurut(film, runner_fn, calistirilan, uyarilar):
    """Senaryo ses notlarindan efekt/ortam onerisi ve uretimi. Basarisizlik pilotu durdurmaz (uyari)."""
    f = str(film)
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "sfx", "hikaye", ["sfx-oner", f, "--yaz", "--json"])
    if rc != 0:
        uyarilar.append("Ses efekti onerisi hazirlanamadi: " + (err or out or f"cikis {rc}").strip()[-160:])
    else:
        plan = str(Path(film) / "06_ses" / "sound.json")
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "sfx", "medya", ["toplu", plan])
        if rc != 0:
            uyarilar.append("Ses efektleri uretilemedi: " + (err or out or f"cikis {rc}").strip()[-160:])
    _oto_bayrak(film, sfx_tamam=True)


def _miks_yurut(film, runner_fn, calistirilan, uyarilar):
    """Kurgudan sonra en yeni kaba kurgunun SESINI -14 LUFS (youtube profili) olcer ve normalize eder: `<ad>_14LUFS.mp4`.
    Video akisi kopyalanir (AI upscale/4K yok). Donus: None (basarili ya da yapilacak is yok) ya da HATA metni:
    -14 LUFS cikti uretilemediyse cagiran pilotu `hata` durumuna getirir (sahte "tamam" yok)."""
    rough = _en_yeni_rough_mp4(film)
    if not rough or Path(rough).stem.endswith("_14LUFS"):
        return None
    durum_k, neden = _miks_kaynak.denetle(film, rough)
    if durum_k != "tamam":                      # eski/imzasiz kaba kurgu miksleyip "tamam" demek yok
        return f"-14 LUFS miks yapilmadi: en yeni kaba kurgu ({Path(rough).name}) mevcut kurguya ait degil ({neden})."
    cikti = Path(rough).with_name(f"{Path(rough).stem}_14LUFS.mp4")
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "miks", "miks",
                                    ["master", str(rough), "-o", str(cikti), "--target", "youtube"])
    if rc != 0:
        return "-14 LUFS miks cikti uretilemedi: " + (err or out or f"miks cikis {rc}").strip()[-300:]
    if Path(cikti).is_file():
        _miks_kaynak.yaz_miks(cikti, rough)
    return None


def _stil_kurgu_yurut(film, runner_fn, calistirilan, uyarilar):
    """Brief'te kurgu stili varsa: secili muzigin vuruslarina oturan stil kurgusu (ayri 'ritim' etiketli cikti).
    Duz kaba kurgu korunur; basarisizlik pilotu durdurmaz (uyari)."""
    stil = _stil.brief_stil(film)
    if not stil:
        return
    ed = _json_oku_sessiz(Path(film) / "05_kurgu" / "edit.json", {}) or {}
    muzik = next((x.get("dosya") for x in ed.get("ses") or [] if x.get("rol") == "music" and x.get("dosya")), None)
    if not muzik:
        uyarilar.append(f"Kurgu stili ({stil}) uygulanamadi: kurguda muzik yok, vurus haritasi cikarilamaz.")
        return
    f = str(film)
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "kurgu", "dinamik", ["ritim", f, "--muzik", muzik, "--stil", stil])
    if rc != 0:
        uyarilar.append(f"Ritim kurgusu ({stil}) hazirlanamadi: " + (err or out or f"cikis {rc}").strip()[-160:])
        return
    rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "kurgu", "kurgu",
                                    [f, "--edit", "05_kurgu/edit_ritim.json", "--etiket", "ritim"])
    if rc != 0:
        uyarilar.append(f"Ritim kurgusu ({stil}) render edilemedi: " + (err or out or f"cikis {rc}").strip()[-160:])


def _sfx_ogeleri(film):
    plan = _json_oku_sessiz(Path(film) / "06_ses" / "sound.json", {}) or {}
    return [i for i in plan.get("items") or [] if i.get("kaynak") == "otomatik" and i.get("rol") in ("effects", "ambience")]


def _blender_planlari(shots):
    return [s for s in shots if isinstance(s, dict) and s.get("id") and str(s.get("engine") or "").lower() == "blender"]


def _blender_take_gecerli(film, satir):
    """Gercek, kullanilabilir Blender take'i: `blender` katmani, RED/hata_sinifi yok, take dosyasi diskte ve bos degil."""
    if str(satir.get("katman") or "").lower() != "blender":
        return False
    if str(satir.get("kapi") or "").strip().upper() == "RED" or str(satir.get("hata_sinifi") or "").strip():
        return False
    take = str(satir.get("take") or "").strip()
    if not take:
        return False
    yol = Path(film) / "04_cekim" / "takes" / f"{take}.mp4"
    return yol.is_file() and yol.stat().st_size > 0


def _blender_eksik(film, shots, log):
    """engine=blender olup gecerli (dosyasi var, RED/hatali olmayan) Blender take'i olmayan planlar (kimlik listesi, sirali)."""
    cekilen = {r.get("shot") for r in log if _blender_take_gecerli(film, r)}
    return [s["id"] for s in _blender_planlari(shots) if s["id"] not in cekilen]


def _blender_onay_ozeti(shots, fps):
    """Onayin bagli oldugu plan/ayar ozeti: tum Blender planlari (kimlik, sure, hareket, kadraj, baglar) + fps + boyut + motor.
    Plan eklenir/degisirse ozet degisir ve eski onay gecmez; yalniz tek bir take'in tamamlanmasi ozeti degistirmez."""
    alanlar = ("id", "duration_s", "move", "size", "angle", "location", "characters", "props", "engine")
    veri = {"fps": fps, "boyut": [BLENDER_GENISLIK, BLENDER_YUKSEKLIK], "motor": "eevee",
            "planlar": [{k: sh.get(k) for k in alanlar} for sh in _blender_planlari(shots)]}
    return hashlib.sha256(json.dumps(veri, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:16]


def _blender_onay_kaydet(film):
    """Acik `blender_onay` parametresi: onay, o anki plan/ayar ozetine baglanarak yazilir (kalici degil, ozet degisince gecersiz)."""
    sl = _json_oku_sessiz(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
    oto = _oto_oku(film)
    oto.pop("blender_cekim_bekliyor", None)
    oto["blender_cekim_onay"] = {"kaynak": "yonetmen", "zaman": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                 "ozet": _blender_onay_ozeti(sl.get("shots") or [], int(sl.get("fps") or 24))}
    _oto_yaz(film, oto)


def _blender_dk(shot, fps=24):
    """Plan basina kaba sure (dk): EEVEE kare suresi * kare sayisi + ~0.5 dk Blender acilisi/sahne kurulumu."""
    kare = max(1, round(float(shot.get("duration_s") or 5) * fps))
    sn_kare = BLENDER_EEVEE_SN_KARE * BLENDER_GENISLIK * BLENDER_YUKSEKLIK / (1920 * 1080)
    return round(kare * sn_kare / 60 + 0.5, 1)


def _blender_hazirlik_komutlari(film, shot):
    """Plan .blend'i icin gereken kurulum: (gerekirse) mekan set-kur, (gerekirse) plan sahne-kur. (komut, args) listesi."""
    film = Path(film)
    sid = shot["id"]
    komutlar = []
    mekan = str(shot.get("location") or "").strip()
    if mekan and not (film / "01_bible" / "referans" / "mekan" / f"{mekan}.blend").exists():
        komutlar.append(("blender", ["set-kur", str(film), "--mekan", mekan, "--json"]))
    if not (film / "03_previz" / "blender" / f"{sid}.blend").exists():
        komutlar.append(("blender", ["sahne-kur", str(film), "--plan", sid, "--json"]))
    return komutlar


def _blender_cekim_komutlari(film, shot, fps=24):
    """Bir Blender plani icin: (gerekirse mekan set-kur), sahne-kur, cekim. `--onay` yalniz onay kapisindan sonra buraya gelinir."""
    film = Path(film)
    sid = shot["id"]
    komutlar = [("blender_sahne", komut, args) for komut, args in _blender_hazirlik_komutlari(film, shot)]
    komutlar.append(("blender_cekim", "blender", ["cekim", str(film), "--shot", sid, "--motor", "eevee",
                                                  "--genislik", str(BLENDER_GENISLIK), "--yukseklik", str(BLENDER_YUKSEKLIK),
                                                  "--fps", str(fps), "--onay", "--json"]))
    return komutlar


def _durak2_plan(film, katman, adim_val, blender_sahne=False, yeniden_dene=_kurtarma.MAX_DENEME, guvenli_mod=False):
    """Durak 2 icin planlanan komut listesi ve GPU dakika tahminini uretir."""
    film = Path(film)
    etkin_guvenli = _etkin_guvenli_mod(film, guvenli_mod)
    sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {"shots": []})
    shots = sl.get("shots") or []
    log = _take_log_satirlari(film)
    plan = []

    kod_var_shots = [s["id"] for s in shots if str(s.get("engine") or "").lower() == "kod"]
    kod_cekilen = {r.get("shot") for r in log if str(r.get("katman") or "").lower() == "kod"}
    if any(sid not in kod_cekilen for sid in kod_var_shots):
        plan.append(("kod_cekim", "kod", [str(film), "--json"]))
    if _yazili_kod_plani_var(shots):
        plan.append(("kod_yazi", "kod", [str(film), "--yazi", "--json"]))

    if blender_sahne:
        for komut, args in _blender_komutlari(film):
            plan.append(("blender_sahne", komut, args))

    _sl_bl = _json_oku_sessiz(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
    _shots_bl = _sl_bl.get("shots") or []
    _fps_bl = int(_sl_bl.get("fps") or 24)
    _bl_ids = set(_blender_eksik(film, _shots_bl, log))
    for sh in _blender_planlari(_shots_bl):
        if sh["id"] in _bl_ids:
            plan.extend(_blender_cekim_komutlari(film, sh, _fps_bl))

    h3_durum = _h3_siniflandir_veriden(shots, log, katman, film=film)
    eksik_h3 = h3_durum["eksik"]
    if eksik_h3:
        plan.append((
            "h3_cekim",
            "cekim",
            _h3_cekim_args(film, katman, adim_val, yeniden_dene, guvenli_mod=etkin_guvenli, sadece=eksik_h3),
        ))

    tema, cue_idleri = _muzik_komutlari(film)
    if cue_idleri:
        plan.append(("muzik", "onay", ["ver", str(film), "--kapi", "tema", "--tema", tema, "--kaynak", "otomatik", "--not", "Otomatik pilot (Durak 2)"]))
        for cid in cue_idleri:
            plan.append(("muzik", "besteci", ["uret", str(film), "--cue", cid, "--mod", "metin", "--aday", str(MUZIK_ADAY)]))
            plan.append(("muzik", "besteci", ["qc", str(film), "--cue", cid]))
        plan.append(("muzik", "besteci", ["birlestir", str(film)]))
    plan.append(("sfx", "hikaye", ["sfx-oner", str(film), "--yaz", "--json"]))
    plan.append(("sfx", "medya", ["toplu", str(film / "06_ses" / "sound.json")]))

    kurgu_args = [str(film)]
    if _overlay_var(film):
        kurgu_args.append("--katman-bindir")
    plan.append(("kurgu", "kurgu", kurgu_args))
    stil = _stil.brief_stil(film)
    if stil:
        plan.append(("ritim", "dinamik", ["ritim", str(film), "--stil", stil, "--muzik", "<secili muzik>"]))
        plan.append(("ritim_kurgu", "kurgu", [str(film), "--edit", "05_kurgu/edit_ritim.json", "--etiket", "ritim"]))

    gpu_dk = round(sum(dk for _, dk in _gpu_kalemleri(film, plan, eksik_h3, katman, guvenli_mod=etkin_guvenli)), 1)
    return plan, gpu_dk


def _take_dosya_gecerli(film, take):
    """Take .mp4 dosyasini tek kaynak cekim_kuyrugu._take_mp4_gecerli (onbellekli medya dogrulama) ile denetler."""
    take_ad = str(take or "").strip()
    if not take_ad or "/" in take_ad or "\\" in take_ad or ".." in take_ad:
        return False
    import cekim_kuyrugu as _ck

    yol = Path(film) / "04_cekim" / "takes" / f"{take_ad}.mp4"
    return _ck._take_mp4_gecerli(yol)


def _secili_take_kullanilabilir(film, satir):
    """SECILDI kaydinin yarim/hatali/onizleme olmadigini ve gercek video dosyasinin gecerli oldugunu dogrular."""
    if not isinstance(satir, dict):
        return False
    if str(satir.get("karar") or "").strip().upper() != "SECILDI":
        return False
    kapi = str(satir.get("kapi") or "").strip().upper()
    if kapi in ("HATA", "ONIZLEME"):
        return False
    if str(satir.get("hata_sinifi") or "").strip().lower() == "durduruldu":
        return False
    return _take_dosya_gecerli(film, satir.get("take"))


def _h3_satir_meta_durumu(satir, katman):
    """Take-log satirinin dosya okumadan yalniz metadata sinifi: 'hazir' | 'bekleyen_yedek' | None."""
    if not isinstance(satir, dict):
        return None
    katman_norm = str(katman or "").strip().lower()
    if str(satir.get("katman") or "").strip().lower() != katman_norm:
        return None
    kapi = str(satir.get("kapi") or "").strip().upper()
    karar = str(satir.get("karar") or "").strip().upper()
    hata_sinifi = str(satir.get("hata_sinifi") or "").strip().lower()
    if kapi in ("HATA", "ONIZLEME") or hata_sinifi == "durduruldu":
        return None
    if karar == "RED":
        return None
    if karar == "SECILDI":
        return "hazir"
    if karar == "YEDEK":
        return "bekleyen_yedek" if hata_sinifi in ("", "gurultu") else None
    if kapi == "GECTI":
        return "hazir"
    return None


def _h3_satir_durumu(satir, katman, film=None):
    """Tek bir take-log satirinin hedef katmandaki H3 sinifi: 'hazir' | 'bekleyen_yedek' | None (eksik)."""
    aday = _h3_satir_meta_durumu(satir, katman)
    if aday is None:
        return None
    if film is not None and not _take_dosya_gecerli(film, satir.get("take")):
        return None
    return aday


def _h3_zincir_sirala(h3_planlar, secili_idler):
    """Eksik H3 planlarinda shotlist sirasini korurken chain_from kaynagini bagli plandan onceye alir."""
    hedef_kume = set(secili_idler)
    by_id = {s["id"]: s for s in h3_planlar if s.get("id") in hedef_kume}
    sirali = []
    goruldu = set()
    aktif = set()

    def _ekle(sid):
        if sid in goruldu or sid not in by_id:
            return
        if sid in aktif:
            return
        aktif.add(sid)
        kaynak = str(by_id[sid].get("chain_from") or "").strip()
        if kaynak and kaynak in by_id and kaynak not in goruldu:
            _ekle(kaynak)
        aktif.discard(sid)
        if sid not in goruldu:
            goruldu.add(sid)
            sirali.append(sid)

    for sid in secili_idler:
        _ekle(sid)
    return sirali


def _h3_planlar_pickup_dahil(shots, film=None):
    """Shotlist H3 planlari ile (film verilmisse) acik/planlandi H3 pickup planlarini tek listede birlestirir."""
    ham = [s for s in (shots or []) if isinstance(s, dict) and s.get("id")]
    if film is not None:
        import cekim_kuyrugu as _ck

        try:
            pickups = _ck.pickup_planlari(Path(film), ham)
        except (OSError, ValueError, KeyError, TypeError):
            pickups = []
        if pickups:
            ham = [*ham, *pickups]
    return [s for s in ham if isinstance(s, dict) and s.get("id") and str(s.get("engine") or "h3").lower() == "h3"]


def _h3_siniflandir_veriden(shots, log, katman, film=None, *, pickup_dahil=True):
    """H3 planlarini (acik/planlandi pickuplar dahil) hedef katmandaki gercek take durumuna gore siniflandirir.
    Medya dogrulamasi yalniz ilgili hedef H3 planlarinin aday satirlarinda (kisa devre ile) calisir."""
    h3_planlar = _h3_planlar_pickup_dahil(shots, film=(film if pickup_dahil else None))
    hedef_idler = {s["id"] for s in h3_planlar}
    hazir_kume = set()
    yedek_kume = set()
    for r in log or []:
        if not isinstance(r, dict):
            continue
        sid = r.get("shot")
        if not sid or sid not in hedef_idler or sid in hazir_kume:
            continue
        aday = _h3_satir_meta_durumu(r, katman)
        if aday is None:
            continue
        if aday == "bekleyen_yedek" and sid in yedek_kume:
            continue
        if film is not None and not _take_dosya_gecerli(film, r.get("take")):
            continue
        if aday == "hazir":
            hazir_kume.add(sid)
        elif aday == "bekleyen_yedek":
            yedek_kume.add(sid)
    hazir = [s["id"] for s in h3_planlar if s["id"] in hazir_kume]
    bekleyen_yedek = [s["id"] for s in h3_planlar if s["id"] not in hazir_kume and s["id"] in yedek_kume]
    eksik_ham = [s["id"] for s in h3_planlar if s["id"] not in hazir_kume and s["id"] not in yedek_kume]
    eksik = _h3_zincir_sirala(h3_planlar, eksik_ham)
    return {"eksik": eksik, "bekleyen_yedek": bekleyen_yedek, "hazir": hazir}


def h3_siniflandir(film, katman):
    """Filmdeki H3 planlarini hedef katmanda eksik / bekleyen_yedek / hazir olarak siniflandirir."""
    sl = _json_oku_sessiz(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
    shots = sl.get("shots") if isinstance(sl, dict) else None
    return _h3_siniflandir_veriden(shots if isinstance(shots, list) else [], _take_log_satirlari(film), katman, film=film)


def _eksik_h3(shots, log, katman, film=None):
    """Ortak kural: hedef katmanda kullanilabilir take'i ve bekleyen yedegi olmayan H3 planlari."""
    return _h3_siniflandir_veriden(shots, log, katman, film=film)["eksik"]


def cekilecek_h3(film, katman):
    """Durak 2'nin H3 cekimine girip girmeyecegini belirleyen liste (oto ve pilot ayni kurali kullanir)."""
    return h3_siniflandir(film, katman)["eksik"]


def _sfx_bekleyen(film):
    """sound.json'daki henuz uretilmemis (cikti dosyasi yok) efekt/muzik ve konusma ogeleri: (efekt_muzik, konusma)."""
    veri = _json_oku_sessiz(Path(film) / "06_ses" / "sound.json", {}) or {}
    efekt = konusma = 0
    for it in (veri.get("items") or []) if isinstance(veri, dict) else []:
        if not isinstance(it, dict) or not it.get("out"):
            continue
        out = Path(it["out"]) if os.path.isabs(str(it["out"])) else Path(film) / str(it["out"])
        if out.exists():
            continue
        if it.get("tur") == "ses":
            konusma += 1
        elif it.get("tur") in ("efekt", "muzik"):
            efekt += 1
    return efekt, konusma


def _gpu_kalemleri(film, plan, eksik_h3, katman, guvenli_mod=False):
    """Durak 2 planindaki GPU (MLX) adimlari: [(aciklama, dakika)]. Bos liste = GPU gerektiren adim yok.
    Muzik: planda `besteci uret` basina MUZIK_ADAY aday; sfx/konusma: mevcut sound.json'daki uretilmemis ogeler
    (`sfx-oner` plan icinde yeni oge ekleyebilir, o yuzden alt sinirdir)."""
    kalemler = []
    if eksik_h3:
        import _h3_tahmin

        h3_args = next((a for ad, k, a in (plan or ()) if ad == "h3_cekim" and k == "cekim"), None)
        args_guvenli = bool(h3_args and "--guvenli-mod" in h3_args)
        etkin_guvenli = _etkin_guvenli_mod(film, bool(guvenli_mod) or args_guvenli)
        sadece_ids = list(eksik_h3)
        seed_arg = None
        oncelik_arg = None
        zorla_arg = False
        secilenler_arg = False
        if h3_args:
            if "--sadece" in h3_args and h3_args.index("--sadece") + 1 < len(h3_args):
                sadece_ids = [x.strip() for x in str(h3_args[h3_args.index("--sadece") + 1]).split(",") if x.strip()]
            if "--seed" in h3_args and h3_args.index("--seed") + 1 < len(h3_args):
                seed_arg = str(h3_args[h3_args.index("--seed") + 1])
            if "--oncelik" in h3_args and h3_args.index("--oncelik") + 1 < len(h3_args):
                oncelik_arg = str(h3_args[h3_args.index("--oncelik") + 1])
            zorla_arg = "--zorla" in h3_args
            secilenler_arg = "--secilenler" in h3_args
        tahmin = _h3_tahmin.h3_plani_tahmin(
            film,
            katman,
            guvenli_mod=etkin_guvenli,
            sadece=sadece_ids,
            oncelik=oncelik_arg,
            seed=seed_arg,
            secilenler=secilenler_arg,
            zorla=zorla_arg,
            pickup_dahil=True,
            hata_firlat=True,
        )
        etiket = f"{katman}, güvenli mod" if etkin_guvenli else katman
        plan_n = tahmin["plan_sayisi"]
        parca_n = tahmin["toplam_parca_sayisi"]
        min_dk = tahmin["toplam_dk"]
        ust_dk = tahmin["ust_dk"]
        parca_ek = f", {parca_n} parça" if parca_n else ""
        pay_ek = f", yeniden deneme payıyla ~{min_dk:g}-{ust_dk:g} dk" if ust_dk > min_dk else ""
        kalemler.append((f"MiniMax H3 cekim: {plan_n} plan{parca_ek} ({etiket}{pay_ek})", min_dk))
    bl_ids = [a[a.index("--shot") + 1] for ad, k, a in plan if ad == "blender_cekim" and "--shot" in a]
    if bl_ids:
        sl = _json_oku_sessiz(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
        by_id = {x.get("id"): x for x in sl.get("shots") or [] if isinstance(x, dict)}
        toplam = sum(_blender_dk(by_id.get(i) or {}, int(sl.get("fps") or 24)) for i in bl_ids)
        kalemler.append((f"Blender EEVEE cekim: {len(bl_ids)} plan ({BLENDER_GENISLIK}x{BLENDER_YUKSEKLIK})", toplam))
    cue_n = sum(1 for _, k, args in plan if k == "besteci" and args and args[0] == "uret")
    if cue_n:
        kalemler.append((f"ACE-Step muzik: {cue_n} cue x {MUZIK_ADAY} aday", cue_n * MUZIK_ADAY * MUZIK_ADAY_DK))
    efekt, konusma = _sfx_bekleyen(film)
    if efekt:
        kalemler.append((f"ses efekti/muzik (sound.json): {efekt} oge", efekt * SFX_EFEKT_DK))
    if konusma:
        kalemler.append((f"konusma (Kokoro): {konusma} oge", konusma * SES_KONUSMA_DK))
    return kalemler


def _gpu_ozet_metni(film, plan, katman, guvenli_mod=False):
    """Dry-run ozeti icin GPU kalemleri (metin listesi)."""
    eksik = cekilecek_h3(film, katman)
    return [f"{ad} ~{round(dk, 1)} dk" for ad, dk in _gpu_kalemleri(film, plan, eksik, katman, guvenli_mod=guvenli_mod)]


def _realesrgan_hazir():
    import shutil as _shutil
    ad = _ortak.ayarlar().get("realesrgan") or "realesrgan-ncnn-vulkan"
    repo_kok = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    adaylar = [
        os.path.expanduser(ad) if os.path.sep in ad else None,
        _shutil.which(ad),
        os.path.join(repo_kok, "vendor", "videoturko", "upscaler", "realesrgan-ncnn-vulkan"),
        os.path.join(repo_kok, "vendor", "videoturko", "tools", "realesrgan", "realesrgan-ncnn-vulkan"),
    ]
    return any(bool(y and os.path.isfile(y) and os.access(y, os.X_OK)) for y in adaylar)


def _durak3_plan(film, boyut, codec="hevc10"):
    """codec: teslim codec'i (hevc10 varsayilan | prores -> .mov | h264); hevc10 disinda dosya adina codec eklenir."""
    film = Path(film)
    sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {})
    oran = _aspect_coz(sl)
    hedef_boyut = DIKEY_ESLEME.get(boyut, boyut) if oran == "9:16" else boyut
    # kaba kurgu veya edit.json on kosul: AI ham take'lere uygulanir, master kurgu final cozunurlukte yeniden kurulur
    # (ogrenilenler.md 19: 1080'e Lanczos ile buyutulmus kurguya AI uygulamak detay kazandirmaz)
    edit_yol = film / "05_kurgu" / "edit.json"
    src = _en_yeni_rough_mp4(film) or (edit_yol if edit_yol.is_file() else None)
    tag = BOYUT_ETIKET.get(hedef_boyut, "4k")
    motor = "realesrgan" if _realesrgan_hazir() else "optical"
    codec_ek = "" if codec == "hevc10" else f"_{codec}"
    uzanti = ".mov" if codec == "prores" else ".mp4"
    hedef = film / "08_teslim" / "masters" / f"{film.name}_{tag}_{'ai' if motor == 'realesrgan' else motor}{codec_ek}_LOOK0{uzanti}"
    kurgu_args = [str(film), "--surum", "master", "--master-boyut", hedef_boyut, "--motor", motor,
                  "--upscale-eksik", "--loudnorm", "--codec", codec, "--cikti", str(hedef)]
    if _overlay_var(film):
        kurgu_args.append("--katman-bindir")
    renk_on, renk_son, teslim_dosyasi = _durak3_renk_adimlari(film, kurgu_args, hedef)
    return [
        *renk_on,
        ("master", "kurgu", kurgu_args),
        *renk_son,
        ("qc", "bitir", ["qc", str(teslim_dosyasi), "--target-lufs", "-14"]),
        ("lisans", "lisans", [str(film)]),
    ], src, hedef


def _durak3_renk_onkontrol(film):
    """Master (GPU) baslamadan once renk katmani teslime uygun mu? Sorun varsa Turkce mesaj, yoksa None.
    Yonetmen teslimi acikca secmisse (ic ya da davinci) LUT sarttir; bozuk grade.json her zaman durdurur."""
    try:
        grade, _ = _renk.oku(Path(film))
    except _renk.RenkHatasi as e:
        return (f"07_renk/grade.json okunamadı: {e}. Renk ekranından düzeltin ya da grade.json.bak dosyasını geri "
                "yükleyin; temiz master başlatılmadı.")
    teslim = (grade or {}).get("teslim")
    if teslim and not _renk.lut_var(grade):
        ad = "İç renkli master" if teslim == "ic" else "DaVinci paketi"
        return (f"{ad} için LUT gerekli: renk katmanında hiç LUT yok. Renk ekranında LUT seçin ya da "
                "'Look DNA'dan başlat' kullanın; temiz master başlatılmadı.")
    return None


def _durak3_renk_adimlari(film, kurgu_args, hedef):
    """Renk katmani (AGENTS.md 3): temiz master her zaman uretilir. grade.json yoksa Look DNA'dan baslangic yazilir;
    teslim 'ic' ise temiz master'dan sonra ic renkli master (_RENK), 'davinci' ise LUT paketi. QC teslim dosyasinda."""
    yol = film / _renk.GRADE_REL
    try:
        grade, _ = _renk.oku(film)
    except _renk.RenkHatasi:
        grade = {"teslim": "ic"}       # bozuk dosya: kurgu --renk acik hatayla bildirir, sessiz temiz teslim yok
    renk_on = [] if yol.is_file() else [("renk_baslangic", "renk", ["baslangic", str(film), "--yaz"])]
    teslim = _renk.teslim_coz(grade)
    if teslim == "davinci":
        return renk_on, [("davinci_paket", "renk", ["davinci-paket", str(film)])], hedef
    if grade is None or _renk.lut_var(grade) or (grade or {}).get("teslim") == "ic":
        renkli = hedef.with_name(hedef.name.replace("_LOOK0", "_RENK"))
        args = list(kurgu_args)
        args[args.index("--cikti") + 1] = str(renkli)
        return renk_on, [("renk_master", "kurgu", [*args, "--renk"])], renkli
    return renk_on, [], hedef


def _referans_kapisi(film, calistirilan, aktif=None):
    """Referans onizlemeleri bitince, keyframe uretimine (GPU) gecmeden once yonetmenin gozden gecirmesini bekler.
    Ilk baslatma durur ve `referans_bekliyor` yazar; ikinci baslatma yonetmenin 'devam' demesidir ve `referans_onay` kaydeder.
    Neden: yanlis referanslarla uretilen tum keyframe'ler cope gider (amat-v2, 29.11.2026)."""
    if aktif is None:
        aktif = bool(_ortak.ayarlar().get("referans_duraklat", True))
    oto = _oto_oku(film)
    if not aktif or oto.get("referans_onay"):
        return None
    if oto.get("referans_bekliyor"):
        oto.pop("referans_bekliyor", None)
        oto["referans_onay"] = {"kaynak": "yonetmen", "zaman": time.strftime("%Y-%m-%dT%H:%M:%S")}
        _oto_yaz(film, oto)
        return None
    mesaj = ("Referanslar hazir. Karakter, mekan ve nesne onizlemelerini inceleyin (gerekirse duzeltip yeniden uretin); "
             "uygunsa pilotu tekrar baslatin, keyframe uretimine ancak o zaman gecilir.")
    oto["referans_bekliyor"] = True
    oto["durum"] = "duraklatildi"
    oto["uyarilar"] = [*(u for u in (oto.get("uyarilar") or []) if u != mesaj), mesaj]
    _oto_yaz(film, oto)
    son = durum_hesapla(film)
    son["calistirilan"] = calistirilan
    return son


# Asamaya gore HENUZ var olmasi beklenmeyen kapi maddeleri: "engel" diye raporlanmaz (nedeni gercek eksik degil, sira henuz gelmedi).
CEKIM_ONCESI_HENUZ_OLMAYAN = ("take_secimi", "edit_json", "teslim_master")
KURGU_SONRASI_HENUZ_OLMAYAN = ("teslim_master",)


def _kapi_uyarilari(film, uyarilar, rapor_alani, asama, haric=()):
    """Dalga B13: 4 uretim kapisini (yalniz okuma) degerlendirir; uyari/blok maddelerini `uyarilar`a ekler.
    ENGELLEMEZ: gercek zorlama `cekim` icindeki `_kapi` denetimlerinde kalir. h3_lisans_kabul ve --kapi-atla'ya dokunmaz."""
    try:
        r = _uretim_kapilari.dort_kapi_raporu(film)
    except Exception as e:  # noqa: BLE001 - kapi raporu pilotu asla dusurmemeli
        uyarilar.append(f"[kapilar:{asama}] rapor uretilemedi: {e}")
        return None
    for ad in ("script_gate", "look_gate", "production_gate", "editorial_gate"):
        for m in (r.get(ad) or {}).get("maddeler", []):
            if m.get("id") in haric:
                continue
            if m.get("durum") in ("uyari", "blok"):
                u = f"[kapilar:{asama}] {ad}/{m.get('id')} ({m['durum']}): {m.get('detay')}"
                if u not in uyarilar:
                    uyarilar.append(u)
    rapor_alani.append({"asama": asama, "durum": r.get("durum"), "hazir": r.get("hazir"),
                        "kapilar": {ad: (r.get(ad) or {}).get("durum") for ad in
                                    ("script_gate", "look_gate", "production_gate", "editorial_gate")}})
    return r


def _bekleyen_pickuplar(film, uyarilar):
    """Cekim sonrasi bekleyen (acik/planlandi) pickup kayitlarini raporlar; otomatik cekim BASLATMAZ."""
    try:
        bek = [k for k in _pickup.pickup_listele(film) if k.get("durum") in ("acik", "planlandi")]
    except Exception as e:  # noqa: BLE001
        uyarilar.append(f"[pickup] kuyruk okunamadi: {e}")
        return []
    if bek:
        ids = ", ".join(str(k.get("pickup_id")) for k in bek)
        uyarilar.append(f"[pickup] {len(bek)} bekleyen pickup var ({ids}); sonraki `cekim` kosusunda otomatik eklenir, "
                        "pilot GPU isini kendiliginden baslatmaz.")
    return [{"pickup_id": k.get("pickup_id"), "kaynak_shot": k.get("kaynak_shot"), "durum": k.get("durum")} for k in bek]


def _blender_komutlari(film):
    """Opsiyonel Blender sahne kurulumu: her mekan icin set-kur, sonra tum planlar icin sahne-kur."""
    cont = _json_oku_sessiz(Path(film) / "continuity.json", {}) or {}
    mekanlar = [m for m in (cont.get("locations") or {}) if isinstance(m, str)]
    return [("blender", ["set-kur", str(film), "--mekan", m, "--json"]) for m in mekanlar] + \
           [("blender", ["sahne-kur", str(film), "--tumu", "--json"])]


def _blender_sahne_yurut(film, runner_fn, calistirilan, uyarilar):
    """Acik bayrakla bile ONAYSIZ calismaz: ilk baslatma durur (`blender_sahne_bekliyor`), ikinci baslatma onaydir.
    Tek seferliktir (`blender_sahne_yapildi`). Basarisizlik uyaridir, pilotu durdurmaz. Donus: duraklatma raporu ya da None."""
    oto = _oto_oku(film)
    if oto.get("blender_sahne_yapildi"):
        return None
    if not oto.get("blender_sahne_bekliyor"):
        mesaj = ("Blender 3B sahne kurulumu (set-kur/sahne-kur) agir GPU/CPU isidir ve onay bekliyor; "
                 "uygunsa pilotu --blender-sahne ile tekrar baslatin, ancak o zaman calisir.")
        oto["blender_sahne_bekliyor"] = True
        oto["durum"] = "duraklatildi"
        oto["uyarilar"] = [*(u for u in (oto.get("uyarilar") or []) if u != mesaj), mesaj]
        _oto_yaz(film, oto)
        son = durum_hesapla(film)
        son["calistirilan"] = calistirilan
        return son
    oto.pop("blender_sahne_bekliyor", None)
    oto["blender_sahne_yapildi"] = {"kaynak": "yonetmen", "zaman": time.strftime("%Y-%m-%dT%H:%M:%S")}
    _oto_yaz(film, oto)
    for komut, args in _blender_komutlari(film):
        rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "blender_sahne", komut, args)
        if rc != 0:
            uyarilar.append(f"[blender] {args[0]} basarisiz (cikis {rc}): {(err or out or '').strip()[-200:]}")
    return None


def _blender_eskimis_uyari(film, shots, uyarilar):
    """Kurulu Blender sahnesi (plan .blend) Look DNA'dan ESKI ise uyarir: Look DNA degisikligi mevcut .blend'e kendiliginden
    yansimaz. Dosya EZILMEZ (elle duzenlenmis olabilir); yeniden kurmak kullanicinin karari (sahne-kur --uzerine-yaz)."""
    dna = Path(film) / "01_bible" / "look_dna.json"
    if not dna.is_file():
        return
    eskiler = []
    for sh in _blender_planlari(shots):
        blend = Path(film) / "03_previz" / "blender" / f"{sh['id']}.blend"
        if blend.is_file() and blend.stat().st_mtime < dna.stat().st_mtime:
            eskiler.append(sh["id"])
    if eskiler:
        uyarilar.append(f"Look DNA kurulu Blender sahnelerinden yeni ({', '.join(eskiler)}): secim bu sahnelere yansimadi; "
                        "yeniden kurmak icin sahne-kur --uzerine-yaz (eski .blend once yedeklenir/arsivlenir).")


def _blender_devam_uyarilari(film, shots, uyarilar):
    """`chain_from` ("Onceki planin devami") olan Blender planlari icin: zincir uygulanamadiysa (farkli mekan, gecersiz kaynak)
    ya da kurulu sahne zincirden ONCE kurulmussa (kamera hala eski, sicrama surer) uyarir. Dosya EZILMEZ."""
    for sh in _blender_planlari(shots):
        kaynak = str(sh.get("chain_from") or "").strip()
        if not kaynak:
            continue
        kayit = _json_oku_sessiz(Path(film) / "03_previz" / "blender" / f"{sh['id']}__scene_job.json", {})
        if not kayit:
            continue                                   # sahne henuz kurulmadi: kurulurken zincir uygulanir
        cam = kayit.get("camera") or {}
        if cam.get("devam_uyari"):
            uyarilar.append(f"{sh['id']}: {cam['devam_uyari']}")
        elif cam.get("devam_kaynak") != kaynak:
            uyarilar.append(f"{sh['id']}: kurulu sahne '{kaynak}' devamindan once kurulmus, kamera hala eski pozdan basliyor; "
                            "yeniden kurmak icin sahne-kur --uzerine-yaz (eski .blend once arsivlenir).")


def _blender_cekim_yurut(film, runner_fn, calistirilan, uyarilar, bosalt_fn):
    """engine=blender planlari: ilk baslatma agir is onayi icin DURUR (`blender_cekim_bekliyor`, sure tahminiyle),
    ikinci baslatma onaydir (`blender_cekim_onay`, kalici). Sonra her plan icin sahne-kur + cekim. Hata: pilot `hata` durumuna gecer.
    Donus: None (devam) ya da (cikis_kodu, rapor)."""
    sl = _json_oku_sessiz(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
    shots = sl.get("shots") or []
    fps = int(sl.get("fps") or 24)
    eksik = set(_blender_eksik(film, shots, _take_log_satirlari(film)))
    hedefler = [s for s in _blender_planlari(shots) if s["id"] in eksik]
    if not hedefler:
        _bayat_blender_bayragini_temizle(film, shots=shots)
        uyarilar[:] = [u for u in uyarilar if not str(u).startswith("Blender cekimi onay bekliyor")]
        return None
    _blender_eskimis_uyari(film, shots, uyarilar)
    _blender_devam_uyarilari(film, shots, uyarilar)
    oto = _oto_oku(film)
    onay = oto.get("blender_cekim_onay")
    if not (isinstance(onay, dict) and onay.get("ozet") == _blender_onay_ozeti(shots, fps)):
        # Onay yok ya da plan/ayar degisti (bayat): sure tahminiyle durur. Ikinci duz baslatma onay SAYILMAZ; yalniz acik `blender_onay`.
        dk = round(sum(_blender_dk(s, fps) for s in hedefler), 1)
        mesaj = (f"Blender cekimi onay bekliyor: {len(hedefler)} plan, tahmini ~{dk} dk (EEVEE, {BLENDER_GENISLIK}x{BLENDER_YUKSEKLIK}). "
                 "Agir is oldugu icin onay gerekir: Durak 2 penceresinden onaylayin ya da --blender-onay ile baslatin.")
        oto.pop("blender_cekim_onay", None)
        oto["blender_cekim_bekliyor"] = True
        oto["durum"] = "duraklatildi"
        oto["uyarilar"] = [*(u for u in (oto.get("uyarilar") or []) if not str(u).startswith("Blender cekimi onay bekliyor")), mesaj]
        _oto_yaz(film, oto)
        son = durum_hesapla(film)
        son["calistirilan"] = calistirilan
        son["uyarilar"] = list(oto["uyarilar"])
        return 0, son
    bosalt_fn()
    for sh in hedefler:
        for adim_id, komut, args in _blender_cekim_komutlari(film, sh, fps):
            durdu = _durdur_kontrol(film, calistirilan)
            if durdu is not None:
                return 0, durdu
            rc, out, err = runner_fn(komut, args)
            calistirilan.append({"adim": adim_id, "komut": [komut, *args], "cikis": rc})
            if rc != 0:
                mesaj = (err or out or f"blender cikis {rc}").strip()[-400:]
                return 1, _hata_kaydet(film, adim_id, f"{sh['id']}: {mesaj}", calistirilan, uyarilar)
    oto = _oto_oku(film)           # basariyla bitti: onay tuketilir, sonraki yeni/degisen plan yeni onay ister
    oto.pop("blender_cekim_onay", None)
    oto.pop("blender_cekim_bekliyor", None)
    _oto_yaz(film, oto)
    return None


def _durdur_kontrol(film, calistirilan):
    oto = _oto_oku(film)
    if oto.get("durdur_istendi"):
        oto["durum"] = "duraklatildi"
        _oto_yaz(film, oto)
        son = durum_hesapla(film)
        son["calistirilan"] = calistirilan
        return son
    return None


def _kesilemez_anlari_isaretle(film, runner_fn, calistirilan):
    """Kurgu oncesi `kesilemez` planlarin eksik asil anini `hareket.json` tepe karesinden otomatik isaretler."""
    film = Path(film)
    sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {}) or {}
    edit = _json_oku_sessiz(film / "05_kurgu" / "edit.json", {}) or {}
    hareket = _json_oku_sessiz(film / "05_kurgu" / "hareket.json", {}) or {}
    fps = float(edit.get("fps") or 24)
    klip_harita = {}
    for cl in edit.get("klipler") or []:
        if isinstance(cl, dict) and cl.get("shot") and cl.get("take"):
            klip_harita.setdefault(cl["shot"], str(cl["take"]))
    for s in sl.get("shots") or []:
        sid = s.get("id")
        kart = s.get("niyet")
        if not sid or not isinstance(kart, dict):
            continue
        tur = kart.get("plan_turu")
        kesilemez = bool(kart.get("kesilemez")) or (
            _tarif.tur_var_mi(tur) and bool(_tarif.tarif(tur).get("kesilemez"))
        )
        if not kesilemez:
            continue
        mevcut_an = kart.get("an") or {}
        if isinstance(mevcut_an.get("sn"), (int, float)) and not isinstance(mevcut_an.get("sn"), bool):
            continue
        klip_rel = klip_harita.get(sid)
        if not klip_rel:
            for k_yol, veri in hareket.items():
                if isinstance(veri, dict) and veri.get("shot") == sid:
                    klip_rel = k_yol
                    break
        if not klip_rel:
            continue
        take_ad = Path(klip_rel).stem
        h_veri = hareket.get(klip_rel) if isinstance(hareket.get(klip_rel), dict) else {}
        tepe_sn = float(h_veri.get("tepe_sn") or 1.0)
        kare = max(1, int(round(tepe_sn * fps)))
        _calistir_kaydet(
            runner_fn, calistirilan, "kurgu", "niyet",
            ["an", str(film), sid, "--take", take_ad, "--kare", str(kare)],
        )


KILIT1_UYARI = ("[kilit] Yönetmen ön prodüksiyon onayını kaldırdı; otomatik onay yazılmadı. "
                "Storyboard'u yeniden onaylayın.")


KILIT1_BOZUK_UYARI = ("[kilit] Kilit geçmişi (00_brief/kilit_gecmisi.json) okunamadı; otomatik onay yazılmadı. "
                      "Storyboard'u yönetmen olarak onaylayın.")


def _kilit1_durumu(film):
    """KILIT 1 kaldirma kaydi: None (kaldirilmadi) | 'kaldirildi' | 'okunamadi'. Kayit: 00_brief/kilit_gecmisi.json
    (yazan: Studio DELETE ucu; yeniden onay anahtari siler). DOSYA YOK = kaldirilmadi (eski filmler). Dosya var ama
    okunamiyor ya da bicimi bozuk = guvenli taraf: kaldirilmis sayilir (pilot otomatik onay yazmaz)."""
    return _uretim_durum.kilit_gecmisi_durumu(film, "kilit_1")[0]


def _kilit1_kaldirildi(film):
    return _kilit1_durumu(film) is not None


def _kilit1_uyarisi(film):
    return KILIT1_BOZUK_UYARI if _kilit1_durumu(film) == "okunamadi" else KILIT1_UYARI


def _kilit1_bekliyor(film):
    """KILIT 1 kaldirilmis ve yonetmen henuz yeniden onaylamamis: pilot bu durakta durur."""
    veri = _json_oku_sessiz(Path(film) / "onaylar.json", {})
    onaylar = veri.get("onaylar") if isinstance(veri, dict) else None
    sb = onaylar.get("storyboard") if isinstance(onaylar, dict) else None
    return not isinstance(sb, dict) and _kilit1_kaldirildi(film)


def _kilit1_duraklat(film, calistirilan, uyarilar):
    """Referans kapisiyla ayni duraklatma bicimi: durum 'duraklatildi' + uyari. Ikinci baslatma onay SAYILMAZ;
    yalniz yonetmenin storyboard onayi (kilit gecmisini temizler) pilotu yeniden yurutur."""
    uyarilar[:] = [*(u for u in uyarilar if u not in (KILIT1_UYARI, KILIT1_BOZUK_UYARI)), _kilit1_uyarisi(film)]
    oto = _oto_oku(film)
    oto["durum"] = "duraklatildi"
    oto["uyarilar"] = list(uyarilar)
    _oto_yaz(film, oto)
    son = durum_hesapla(film)
    son["calistirilan"] = calistirilan
    son["uyarilar"] = list(uyarilar)
    return son


def _h3_bekle(film, calistirilan, uyarilar, neden):
    """H3 cekimi veya kullanilabilir take olmadan kurgu/miks'e gecilmez: acik bekleme kapisinda durur."""
    mesaj = str(neden) if str(neden).startswith("H3 çekimi bekliyor:") else f"H3 çekimi bekliyor: {neden}"
    uyarilar[:] = [*(u for u in uyarilar if u != mesaj), mesaj]
    kayit = _oto_oku(film)
    kayit["durum"] = "duraklatildi"
    kayit["h3_bekleme_nedeni"] = mesaj
    kayit["uyarilar"] = list(uyarilar)
    _oto_yaz(film, kayit)
    son = durum_hesapla(film)
    son["durum"] = "duraklatildi"
    son["calistirilan"] = calistirilan
    son["uyarilar"] = list(uyarilar)
    son["bekleme_nedeni"] = mesaj
    son["ozet"] = mesaj
    return son


def _lisans_bekle(film, calistirilan, uyarilar):
    """H3 cekiminin onunde lisans beklenir: oto kaydi duraklatildi, rapor durumu `lisans_bekliyor` (hata degil)."""
    uyarilar[:] = [*(u for u in uyarilar if u != LISANS_BEKLIYOR_UYARI), LISANS_BEKLIYOR_UYARI]
    kayit = _oto_oku(film)
    kayit["durum"] = "duraklatildi"
    kayit["h3_bekleme_nedeni"] = LISANS_BEKLIYOR_UYARI
    kayit["uyarilar"] = list(uyarilar)
    _oto_yaz(film, kayit)
    son = durum_hesapla(film)
    son["durum"] = LISANS_BEKLIYOR
    son["calistirilan"] = calistirilan
    son["uyarilar"] = list(uyarilar)
    son["bekleme_nedeni"] = LISANS_BEKLIYOR_UYARI
    return son


def _muzik_bekle(film, calistirilan, uyarilar, neden=""):
    """MLX-Serve kapali/ulasilamazken muzik adimi sert dusmez: acik kapida `muzik_bekliyor` ile durur."""
    detay = str(neden or "").strip()
    if detay.startswith(MUZIK_BEKLIYOR_ONEK):
        mesaj = detay
    else:
        mesaj = (
            f"{MUZIK_BEKLIYOR_ONEK} MLX-Serve erişilemiyor. "
            "MLX-Serve'i açın veya müziği hazırlayıp devam edin"
            + (f" ({detay[:160]})." if detay else ".")
        )
    uyarilar[:] = [*(u for u in uyarilar if u != mesaj), mesaj]
    kayit = _oto_oku(film)
    kayit["durum"] = "duraklatildi"
    kayit["son_hata"] = None
    kayit["hata_ayrinti"] = None
    kayit["muzik_bekleme_nedeni"] = mesaj
    kayit["uyarilar"] = list(uyarilar)
    _oto_yaz(film, kayit)
    son = durum_hesapla(film)
    son["durum"] = MUZIK_BEKLIYOR
    son["son_hata"] = None
    son["calistirilan"] = calistirilan
    son["uyarilar"] = list(uyarilar)
    son["bekleme_nedeni"] = mesaj
    son["ozet"] = mesaj
    return son


def muzik_adimi_yurut(film, calistir=None):
    """Muzik adimini H3 cekiminden bagimsiz yurutur. MLX-Serve kapaliysa sert hata yerine `muzik_bekliyor` doner."""
    film = Path(film).resolve()
    runner_fn = calistir or _sinema_calistir
    calistirilan, uyarilar = [], []
    oto = _oto_oku(film)
    oto["son_hata"] = None
    oto["hata_ayrinti"] = None
    oto.pop("muzik_bekleme_nedeni", None)
    _oto_yaz(film, oto)
    hata_msg = _muzik_yurut(film, runner_fn, calistirilan)
    if hata_msg:
        if _mlx_erisilemiyor_mu(hata_msg):
            return 0, _muzik_bekle(film, calistirilan, uyarilar, hata_msg)
        return 1, _hata_kaydet(film, "muzik", hata_msg, calistirilan, uyarilar)
    son = durum_hesapla(film)
    son["calistirilan"] = calistirilan
    son["uyarilar"] = list(uyarilar)
    return 0, son


def _durak2_onaylari_hazirla(film, runner_fn, calistirilan, uyarilar=None):
    """Yonetmen Durak 2'yi acikca baslattiginda, eksik FLF2V bitis karelerini uretir ve mevcut storyboard
    paftasinin eksik onayini `--kaynak otomatik` ile tamamlar. Keyframe 3-eksen goz denetimi (bakis/anatomi/fizik)
    denetlenmeden asla otomatik 'ok' damgalanmaz."""
    film = Path(film)
    sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {}) or {}
    bosaltildi = False
    for s in sl.get("shots") or []:
        sid = s.get("id")
        if not sid or _sablon_plan(s) or str(s.get("engine") or "h3").lower() != "h3":
            continue
        if _bitis_karesi_gerekli(film, s):
            if not bosaltildi and (runner_fn is None or runner_fn is _sinema_calistir):
                _mlx_dil_modellerini_bosalt()
                bosaltildi = True
            _bitis_karesi_uret(film, s, runner_fn, calistirilan, uyarilar, adim_id="h3_cekim")
    onaylar = (_json_oku_sessiz(film / "onaylar.json", {}) or {}).get("onaylar") or {}
    if "storyboard" not in onaylar and _kilit1_kaldirildi(film):
        return None                        # yonetmen KILIT 1'i kaldirdi: onay geri yazilmaz, baslat cekimden once durur
    if "storyboard" not in onaylar and list((film / "03_previz").glob("storyboard_p*.png")):
        rc, out, err = _calistir_kaydet(
            runner_fn, calistirilan, "h3_cekim", "onay",
            ["ver", str(film), "--kapi", "storyboard",
             "--not", "Otomatik pilot (Durak 2)", "--kaynak", "otomatik"],
        )
        if rc != 0:
            return (err or out or f"onay storyboard cikis {rc}").strip()[-400:]
    return None


def _hata_kaydet(film, adim_id, mesaj, calistirilan, uyarilar=None, stderr=""):
    oto = _oto_oku(film)
    oto["durum"] = "hata"
    oto["son_hata"] = _gizli_maskele(f"{adim_id}: {mesaj}")
    oto["hata_ayrinti"] = stderr_ozetle(stderr or mesaj) or None
    if uyarilar is not None:
        oto["uyarilar"] = list(uyarilar)
    _oto_yaz(film, oto)
    son = durum_hesapla(film)
    son["calistirilan"] = calistirilan
    return son


def omurga_ekle(film, rapor):
    """Durum raporuna omurga ozetini ekler; omurga bitmemisken 'tamam'/'teslime hazir' denmez (A3, K44)."""
    return _omurga_kapi.ozet_ekle(film, rapor)


def _karar_a_kapisi(film, calistirilan, uyarilar):
    """Plan taslagindan once (A4): yeni filmde Karar A yoksa pilot durur (rc 0, karar bekleniyor); eski filmde uyari.
    Pilot Karar A'yi asla yazmaz."""
    try:
        sorun = _omurga_kapi.karar_a_sorunu(film)
    except (Exception, SystemExit) as e:  # noqa: BLE001 - karar okunamazsa pilot dusmez
        uyarilar.append(f"[omurga:karar_a] Karar A okunamadi: {e}")
        return None
    if sorun is None:
        oto_uyari = _omurga_kapi.karar_a_otomatik_uyarisi(film)
        if oto_uyari and oto_uyari not in uyarilar:
            uyarilar.append(oto_uyari)
        return None
    if _adim_durumu_kipi(film) == "engelle":
        return _omurga_duraklat(film, sorun, calistirilan, uyarilar, rc=0)
    uyarilar.extend(u for u in _omurga_kapi.uyari_metinleri(sorun) if u not in uyarilar)
    return None


def _karar_a_bekletir(film):
    """Dry-run icin: gercek kosu plan taslagindan once Karar A'da durur mu (yeni filmde ve karar eksik/bayatsa)?"""
    try:
        return _adim_durumu_kipi(film) == "engelle" and _omurga_kapi.karar_a_sorunu(film) is not None
    except (Exception, SystemExit):  # noqa: BLE001 - dry-run omurga okunamazsa eski plani gosterir
        return False


def _omurga_duraklat(film, sorun, calistirilan, uyarilar, rc=2):
    """Omurga kapisi: oto.json 'duraklatildi', ozet nedeni ve donulecek adimi soyler; cikis kodu 2 (karar beklemede 0)."""
    oto = _oto_oku(film)
    oto["durum"] = "duraklatildi"
    oto["aktif_durak"] = sorun["durak"]
    oto["son_hata"] = None
    oto["uyarilar"] = list(uyarilar)
    _oto_yaz(film, oto)
    rapor = durum_hesapla(film)
    rapor["durum"] = "duraklatildi"
    rapor["ozet"] = _omurga_kapi.ozet_metni(sorun)
    rapor["omurga_durak"] = sorun
    rapor["uyarilar"] = list(uyarilar)
    rapor["calistirilan"] = list(calistirilan)
    return rc, rapor


def _omurga_kapisi(film, durak, yer, calistirilan, uyarilar):
    """Yeni filmde sorun varsa (rc, rapor) doner; eski filmde uyarilari ekleyip None doner.
    Omurga hesabi cokerse pilot dusmez, uyari yazilir."""
    try:
        sorun = (_omurga_kapi.giris if yer == "giris" else _omurga_kapi.cikis)(film, durak)
    except (Exception, SystemExit) as e:  # noqa: BLE001 - omurga hesabi pilotu dusurmemeli
        uyarilar.append(f"[omurga:durak{durak}_{yer}] omurga hesaplanamadi: {e}")
        return None
    if sorun is None:
        if yer == "giris":
            uyarilar.extend(u for u in _omurga_kapi.otomatik_uyarilari(film, durak) if u not in uyarilar)
        return None
    if _adim_durumu_kipi(film) == "engelle":
        return _omurga_duraklat(film, sorun, calistirilan, uyarilar)
    uyarilar.extend(u for u in _omurga_kapi.uyari_metinleri(sorun) if u not in uyarilar)
    return None


def _adim_durumu_kipi(film):
    return _omurga_kapi._adim_durumu.kapi_kipi(film)


def _varsayilan_katman():
    """Durak 2 cekimi icin makine netlik politikasi: config.json `varsayilan_katman`, yoksa 'kilit'."""
    k = str(_ortak.ayarlar().get("varsayilan_katman") or "").strip().lower()
    return k if k in ("taslak", "orta", "kilit") else "kilit"


def baslat(film, durak=1, dry_run=False, calistir=None, katman=None, adim=None, boyut="1920x1080", mlx_bosalt_fn=None,
           referans_duraklat=None, blender_sahne=False, yeniden_dene=_kurtarma.MAX_DENEME, blender_onay=False,
           yalniz_h3_disi=False, guvenli_mod=False):
    """Secilen durak (1, 2 veya 3) adimlarini sirayla yurutur. `referans_duraklat` bos ise config `referans_duraklat` (varsayilan True).
    `blender_sahne` (varsayilan KAPALI) opsiyonel Blender sahne-kur adimini acar; yine de ayri bir onay baslatmasi ister.
    `yeniden_dene` cekim'e `--yeniden-dene N` olarak gecer (kurtarma, 0-3).
    `blender_onay`: engine=blender planlarinin agir cekimi icin ACIK onay (GUI'de sure tahminli onay penceresi, CLI --blender-onay); o anki plan/ayar ozetine baglanir, basariyla bitince ya da plan degisince gecersiz olur. Verilmezse pilot sure tahminiyle durur.
    `yalniz_h3_disi` (pilot): H3 lisansi yoksa Durak 2 reddedilmez; H3 disi kalemler (muzik, efekt, kod, Blender) kosar,
    H3 cekiminin hemen onunde durum `lisans_bekliyor` ile durur. Lisans otomatik gecmez."""
    film = Path(film).resolve()
    runner_fn = calistir or _sinema_calistir
    katman = katman or _varsayilan_katman()
    adim_val = _adim_varsayilan(katman, adim)
    if adim_val == 4 and katman != "taslak":
        rapor = durum_hesapla(film)
        rapor["durum"] = "hata"
        rapor["son_hata"] = "--adim 4 yalniz taslak katmanda kullanilir."
        rapor["ozet"] = rapor["son_hata"]
        return 2, rapor

    if durak == 1 and not dry_run:
        _girdi_turu.taze_zincirde_kaydet(film)    # F6 oncesi anlatim: sinopsis adimindan once turu kaydet (sikistirma yoluna dusme)
        _sinopsis_atlandi_kaydet(film)
    rapor = durum_hesapla(film)
    rapor["katman"] = katman
    rapor["adim"] = adim_val
    rapor["boyut"] = boyut

    calistirilan = []
    uyarilar = []
    if not dry_run:
        # Omurga once: Karar A / K1 / K2 eksikken yonetmenden H3 lisansi gibi sonraki seyler istenmez.
        giris_durak = _omurga_kapisi(film, durak, "giris", calistirilan, uyarilar)
        if giris_durak is not None:
            return giris_durak

    if durak == 2 and rapor["h3_lisans_gerekli"] and not (yalniz_h3_disi and not dry_run):
        mesaj = (
            "MiniMax H3 lisansi (h3_lisans_kabul) yonetmen tarafindan onaylanmadan "
            "Durak 2 baslatilamaz. Brief sekmesinden H3 lisans onayini verin."
        )
        plan, gpu_dk = _durak2_plan(film, katman, adim_val, blender_sahne, yeniden_dene, guvenli_mod=guvenli_mod)
        rapor["gpu_tahmin_dk"] = gpu_dk
        rapor["calistirilan"] = [{"adim": a_id, "komut": [k, *args], "durum": "planlandi"} for a_id, k, args in plan]
        rapor["durum"] = "hazir" if dry_run else "hata"
        rapor["son_hata"] = mesaj
        rapor["ozet"] = mesaj
        return (0 if dry_run else 2), rapor

    if dry_run:
        if durak == 1:
            plan = []
            karar_notu = ""
            durumlar = {x["id"]: x["durum"] for x in rapor["adimlar"] if x["durak"] == 1}
            durumlar["look"] = "tamam" if _look_belirli_mi(film) else "bekliyor"
            for adim_id in _durak1_sirasi(film):
                durum = durumlar.get(adim_id)
                if durum is None or durum == "tamam":
                    continue
                if adim_id in KARAR_A_SONRASI and _karar_a_bekletir(film):
                    karar_notu = " Pilot Karar A icin durur; sonraki adimlar karardan sonra."
                    break
                for k, args in _durak1_prova_komutlari(film, adim_id, durum):
                    plan.append({"adim": adim_id, "komut": [k, *args], "durum": "planlandi"})
            rapor["calistirilan"] = plan
            rapor["ozet"] = f"Durak 1 dry-run: {len(plan)} komut planlandi (H3 GPU yok).{karar_notu}"
            return 0, rapor
        if durak == 2:
            plan, gpu_dk = _durak2_plan(film, katman, adim_val, blender_sahne, yeniden_dene, guvenli_mod=guvenli_mod)
            rapor["gpu_tahmin_dk"] = gpu_dk
            rapor["calistirilan"] = [{"adim": a_id, "komut": [k, *args], "durum": "planlandi"} for a_id, k, args in plan]
            kalemler = _gpu_ozet_metni(film, [(a, k, args) for a, k, args in plan], katman, guvenli_mod=guvenli_mod)
            rapor["gpu_kalemleri"] = kalemler
            gpu_metni = (f"tahmini GPU ~{gpu_dk} dk ({'; '.join(kalemler)})" if kalemler
                         else "GPU gerektiren adim yok")
            rapor["ozet"] = f"Durak 2 dry-run ({katman}, {adim_val} adim): {len(plan)} komut, {gpu_metni}."
            return 0, rapor
        plan, _, _ = _durak3_plan(film, boyut)
        rapor["calistirilan"] = [{"adim": a_id, "komut": [k, *args], "durum": "planlandi"} for a_id, k, args in plan]
        rapor["ozet"] = f"Durak 3 dry-run ({boyut}, -14 LUFS): {len(plan)} komut planlandi."
        renk_sorunu = _durak3_renk_onkontrol(film)
        if renk_sorunu:
            rapor["ozet"] += f" Durur: {renk_sorunu}"
        return 0, rapor

    oto = _oto_oku(film)
    if blender_onay and durak == 2:
        _blender_onay_kaydet(film)
        oto = _oto_oku(film)
    oto["durum"] = "calisiyor"
    oto["aktif_durak"] = durak
    oto["durdur_istendi"] = False
    oto["son_hata"] = None
    oto["hata_ayrinti"] = None
    oto.pop("h3_bekleme_nedeni", None)
    oto.pop("muzik_bekleme_nedeni", None)
    _oto_yaz(film, oto)

    kapi_kayitlari = []
    bekleyen_pickup = []

    if durak == 1:
        omurga_kapili = _adim_durumu_kipi(film) == "engelle"
        for adim_id in _durak1_sirasi(film):
            durdu = _durdur_kontrol(film, calistirilan)
            if durdu is not None:
                return 0, durdu
            adim_obj = _durak1_adim_nesnesi(film, adim_id)
            if not adim_obj or adim_obj["durum"] == "tamam":
                continue
            if adim_id in KARAR_A_SONRASI:
                bekle = _karar_a_kapisi(film, calistirilan, uyarilar)
                if bekle is not None:
                    return bekle
            if adim_id == "keyframes" and not omurga_kapili:   # yeni filmde referanslari Karar A onaylar
                bekle = _referans_kapisi(film, calistirilan, referans_duraklat)
                if bekle is not None:
                    return 0, bekle
            hata_msg = _durak1_adim_yurut(film, adim_id, adim_obj["durum"], runner_fn, calistirilan, uyarilar)
            if hata_msg:
                return 1, _hata_kaydet(film, adim_id, hata_msg, calistirilan, uyarilar)
            if adim_id == "storyboard_tahta" and _kilit1_bekliyor(film):
                return 0, _kilit1_duraklat(film, calistirilan, uyarilar)
        _kapi_uyarilari(film, uyarilar, kapi_kayitlari, "durak1")

    elif durak == 2:
        # 2.1 Kod cekimi (muzik cekimden sonra calisir: H3 bellegiyle catismaz, MLX kapaliyken cekimi dusurmez)
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        # KILIT 1 kaldirildiysa (ya da kilit gecmisi okunamiyorsa) hicbir cekim yolu (kod, Blender, bitis karesi, H3) kosmaz:
        # yalniz `cekim`/`motor` storyboard kapisina bakar, digerleri bakmaz.
        if _kilit1_bekliyor(film) and list((film / "03_previz").glob("storyboard_p*.png")):
            return 0, _kilit1_duraklat(film, calistirilan, uyarilar)
        sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {"shots": []})
        shots = sl.get("shots") or []
        log = _take_log_satirlari(film)
        kod_shots = [s["id"] for s in shots if str(s.get("engine") or "").lower() == "kod"]
        kod_done = {r.get("shot") for r in log if str(r.get("katman") or "").lower() == "kod"}
        if any(sid not in kod_done for sid in kod_shots):
            rc, out, err = runner_fn("kod", [str(film), "--json"])
            calistirilan.append({"adim": "kod_cekim", "komut": ["kod", str(film), "--json"], "cikis": rc})
            if rc != 0:
                return 1, _hata_kaydet(film, "kod_cekim", (err or out or f"kod cikis {rc}").strip()[-400:], calistirilan, uyarilar)
        # Yazi bindirmesi (kinetik tipografi): kurgu bu kareleri planin videosuna bindirir
        if _yazili_kod_plani_var(shots):
            rc, out, err = runner_fn("kod", [str(film), "--yazi", "--json"])
            calistirilan.append({"adim": "kod_yazi", "komut": ["kod", str(film), "--yazi", "--json"], "cikis": rc})
            if rc != 0:
                return 1, _hata_kaydet(film, "kod_yazi", (err or out or f"kod cikis {rc}").strip()[-400:], calistirilan, uyarilar)

        # 2.1b Opsiyonel Blender sahne kurulumu (varsayilan KAPALI; acik olsa da ayri onay baslatmasi ister)
        if blender_sahne:
            bekle = _blender_sahne_yurut(film, runner_fn, calistirilan, uyarilar)
            if bekle is not None:
                return 0, bekle

        # 2.1c Blender plani cekimi (engine=blender): onay kapisi, sahne-kur, cekim
        bl_sonuc = _blender_cekim_yurut(film, runner_fn, calistirilan, uyarilar, mlx_bosalt_fn or _mlx_bosalt)
        if bl_sonuc is not None:
            return bl_sonuc

        # 2.2 H3 cekimi
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        _kapi_uyarilari(film, uyarilar, kapi_kayitlari, "durak2_cekim_oncesi", haric=CEKIM_ONCESI_HENUZ_OLMAYAN)
        log = _take_log_satirlari(film)
        h3_durum = _h3_siniflandir_veriden(shots, log, katman, film=film)
        eksik_h3 = h3_durum["eksik"]
        if eksik_h3:
            if durum_hesapla(film).get("h3_lisans_gerekli"):
                return 0, _lisans_bekle(film, calistirilan, uyarilar)
            bolge_engel = _h3_bolge_sorunu(sl)
            if bolge_engel:
                return 0, _h3_bekle(film, calistirilan, uyarilar, bolge_engel)
            ram_engel = _h3_ram_sorunu()
            if ram_engel:
                return 0, _h3_bekle(film, calistirilan, uyarilar, ram_engel)
            hata_msg = _durak2_onaylari_hazirla(film, runner_fn, calistirilan, uyarilar)
            if hata_msg:
                return 1, _hata_kaydet(film, "h3_cekim", hata_msg, calistirilan, uyarilar)
            # ikinci denetim: kod/Blender surerken KILIT 1 kaldirildiysa H3'e gecilmez (kilit duruyorsa sira degismez)
            if _kilit1_bekliyor(film) and list((film / "03_previz").glob("storyboard_p*.png")):
                return 0, _kilit1_duraklat(film, calistirilan, uyarilar)
            _prompt_zengin_yurut(film, runner_fn, calistirilan, uyarilar, adim_id="h3_cekim")
            (mlx_bosalt_fn or _mlx_bosalt)()
            args = _h3_cekim_args(film, katman, adim_val, yeniden_dene, guvenli_mod=guvenli_mod, sadece=eksik_h3)
            rc, out, err = runner_fn("cekim", args)
            calistirilan.append({"adim": "h3_cekim", "komut": ["cekim", *args], "cikis": rc})
            if rc != 0:
                return 1, _hata_kaydet(film, "h3_cekim", (err or out or f"cekim cikis {rc}").strip()[-400:], calistirilan, uyarilar)
            uyarilar.extend(u for u in _yedek_uyarilari(film) if u not in uyarilar)
        elif h3_durum["bekleyen_yedek"]:
            uyarilar.extend(u for u in _yedek_uyarilari(film) if u not in uyarilar)

        bekleyen_pickup = _bekleyen_pickuplar(film, uyarilar)

        # 2.3 Dailies oto-secim
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        secilen = _dailies_oto_sec(film, dosya_dogrula=True)
        calistirilan.append({"adim": "dailies", "komut": ["dailies_oto_sec", str(secilen)], "cikis": 0})

        # Take dogrulama kapisi: kullanilabilir SECILDI take olmadan (ozellikle H3 planlari cekilmeden)
        # muzik/kurgu/miks adimina ASLA gecilmez. Yalniz hedef plan satirlarinda dogrulama calisir.
        planlar_d2 = [s for s in shots if isinstance(s, dict) and s.get("id")]
        hedef_plan_idleri = {s["id"] for s in planlar_d2}
        log_son = _take_log_satirlari(film)
        secili_shotlar = set()
        for r in log_son:
            sid = r.get("shot")
            if not sid or sid not in hedef_plan_idleri or sid in secili_shotlar:
                continue
            if _secili_take_kullanilabilir(film, r):
                secili_shotlar.add(sid)
        h3_plan_idleri = [s["id"] for s in planlar_d2 if str(s.get("engine") or "h3").lower() == "h3"]
        takesiz_h3 = [sid for sid in h3_plan_idleri if sid not in secili_shotlar]
        if planlar_d2 and not secili_shotlar:
            return 0, _h3_bekle(film, calistirilan, uyarilar, "take yok")
        if takesiz_h3:
            return 0, _h3_bekle(film, calistirilan, uyarilar, f"take yok ({', '.join(takesiz_h3)})")

        # 2.4 Muzik (her secilmemis cue icin aday + QC + en iyisi; MLX kapaliysa acik kapida bekler) ve 2.4b SFX
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        hata_msg = _muzik_yurut(film, runner_fn, calistirilan)
        if hata_msg:
            if _mlx_erisilemiyor_mu(hata_msg):
                return 0, _muzik_bekle(film, calistirilan, uyarilar, hata_msg)
            return 1, _hata_kaydet(film, "muzik", hata_msg, calistirilan, uyarilar)
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        _sfx_yurut(film, runner_fn, calistirilan, uyarilar)

        # 2.5 Kurgu
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        _calistir_kaydet(runner_fn, calistirilan, "kurgu", "dinamik", ["hareket", str(film)])  # efekt tepe ani icin; hata onemsiz
        _edit_json_hazirla(film)
        _gecis_uyarilari(film, uyarilar)
        _olay_sfx_yurut(film, runner_fn, calistirilan, uyarilar)
        _edit_json_hazirla(film)   # olay efektleri tutulan klip araligina yerlesir
        _kesilemez_anlari_isaretle(film, runner_fn, calistirilan)
        k_args = [str(film)]
        if _overlay_var(film):
            k_args.append("--katman-bindir")
        rc, out, err = runner_fn("kurgu", k_args)
        calistirilan.append({"adim": "kurgu", "komut": ["kurgu", *k_args], "cikis": rc})
        if rc != 0:
            return 1, _hata_kaydet(film, "kurgu", (err or out or f"kurgu cikis {rc}").strip()[-400:], calistirilan, uyarilar)
        _stil_kurgu_yurut(film, runner_fn, calistirilan, uyarilar)
        miks_hata = _miks_yurut(film, runner_fn, calistirilan, uyarilar)
        if miks_hata:
            return 1, _hata_kaydet(film, "miks", miks_hata, calistirilan, uyarilar)
        _kapi_uyarilari(film, uyarilar, kapi_kayitlari, "durak2_kurgu_sonrasi", haric=KURGU_SONRASI_HENUZ_OLMAYAN)

    elif durak == 3:
        plan3, src, hedef = _durak3_plan(film, boyut)
        if not src:
            return 1, _hata_kaydet(film, "master", "05_kurgu/edit.json veya rough/*.mp4 bulunamadi; once Durak 2 (Kurgu) tamamlanmali.", calistirilan, uyarilar)
        renk_sorunu = _durak3_renk_onkontrol(film)
        if renk_sorunu:
            return 1, _hata_kaydet(film, "renk", renk_sorunu, calistirilan, uyarilar)
        hedef.parent.mkdir(parents=True, exist_ok=True)
        for adim_id, komut, args in plan3:
            durdu = _durdur_kontrol(film, calistirilan)
            if durdu is not None:
                return 0, durdu
            rc, out, err = runner_fn(komut, args)
            calistirilan.append({"adim": adim_id, "komut": [komut, *args], "cikis": rc})
            if adim_id == "lisans" and rc == 2:
                mesaj = (err or out or "Lisans raporunda kritik uyarilar var (08_teslim/LICENSE_REPORT.md).").strip()[-400:]
                uyarilar.append("Lisans raporunda kritik uyarilar var (08_teslim/LICENSE_REPORT.md).")
                return 2, _hata_kaydet(film, adim_id, mesaj, calistirilan, uyarilar)
            if rc != 0:
                return 1, _hata_kaydet(film, adim_id, (err or out or f"{komut} cikis {rc}").strip()[-400:], calistirilan, uyarilar)

    if durak == 3:
        _kapi_uyarilari(film, uyarilar, kapi_kayitlari, "durak3")
    cikis_durak = _omurga_kapisi(film, durak, "cikis", calistirilan, uyarilar)
    if cikis_durak is not None:
        return cikis_durak
    oto = _oto_oku(film)
    oto["durum"] = "tamam"
    oto["aktif_durak"] = durak
    oto["son_hata"] = None
    oto["hata_ayrinti"] = None
    oto["uyarilar"] = list(uyarilar)
    _oto_yaz(film, oto)
    son = durum_hesapla(film)
    son["katman"] = katman
    son["adim"] = adim_val
    son["boyut"] = boyut
    son["uyarilar"] = list(uyarilar)
    son["calistirilan"] = calistirilan
    son["kapilar"] = kapi_kayitlari
    son["bekleyen_pickuplar"] = bekleyen_pickup
    return 0, son


def adim(film, onayla=False, not_="", dry_run=False, calistir=None, otomatik_onay=False):
    """Mevcut asamayi (istenirse) onaylar ve yalnizca tek bir sonraki adimi hazirlar.
    Sinopsis/senaryo icin yalniz taslak uretilir (onay yonetmenin dugmesiyle); diger Durak 1 adimlari tam yurutulur.
    KORUMA: sinopsis/senaryo onayi yalniz yonetmen sozuyle (`not_`) ya da ACIK `otomatik_onay=True` ile kaydedilir;
    yalniz `onayla=True` (GUI "Otomatik ilerle" gibi) hikaye halkasini ONAYLAMAZ, taslak uretir ve yonetmene birakir."""
    film = Path(film).resolve()
    runner_fn = calistir or _sinema_calistir
    if not dry_run:
        _girdi_turu.taze_zincirde_kaydet(film)
        _sinopsis_atlandi_kaydet(film)
    rapor = durum_hesapla(film)
    hedef = next((x for x in rapor["adimlar"] if x["durum"] != "tamam"), None)
    if not hedef:
        return 0, rapor

    hikaye_halkasi = ("sinopsis", "senaryo")
    adim_durak23 = ("muzik", "sfx", "kurgu", "lisans")
    plan = []   # (adim_id, kip): onay | ilk | tam | durak23
    yonetmen_sozu = bool((not_ or "").strip())
    onayla_etkin = bool(onayla and (yonetmen_sozu or otomatik_onay))
    bekle_uyari = None
    if onayla and not onayla_etkin and hedef["id"] in hikaye_halkasi:
        bekle_uyari = (f"{hedef['ad']} onayi yonetmene kalir: otomatik ilerleme onay vermez. "
                       "Taslagi okuyup Hikaye sekmesinden onaylayin.")
    onayla = onayla_etkin
    if bekle_uyari and hedef["id"] in hikaye_halkasi and hedef["durum"] == "hazir":
        pass    # taslak hazir ve onay yonetmende: yapilacak is yok
    elif onayla and hedef["id"] in hikaye_halkasi and hedef["durum"] == "hazir":
        plan.append((hedef["id"], "onay"))
        idx = rapor["adimlar"].index(hedef)
        sonrakiler = rapor["adimlar"][idx + 1:]
        # senaryo hatti sureklilik adimini zaten icinde yurutur: tamam olan sureklilik atlanir
        sonrakiler = [x for x in sonrakiler if not (x["id"] == "sureklilik" and x["durum"] == "tamam")]
        sonraki = sonrakiler[0] if sonrakiler else None
        if sonraki and sonraki["id"] in DURAK1_ADIMLAR and sonraki["durum"] != "tamam":
            plan.append((sonraki["id"], "ilk" if sonraki["id"] in hikaye_halkasi else "tam"))
    elif hedef["id"] in DURAK1_ADIMLAR:
        if onayla and hedef["id"] == "senaryo":
            plan.append(("senaryo", "ilk"))
            plan.append(("senaryo", "onay"))
        else:
            plan.append((hedef["id"], "ilk" if hedef["id"] in hikaye_halkasi else "tam"))
    elif hedef["id"] in adim_durak23:
        plan.append((hedef["id"], "durak23"))

    durumlar = {x["id"]: x["durum"] for x in rapor["adimlar"]}

    def onay_komutu(aid):
        kaynak = "yonetmen" if (not_ or "").strip() else "otomatik"
        not_metni = (not_ or "").strip() or "Onayla ve sonraki asamaya gec"
        return "hikaye", ["onayla", str(film), aid, "--not", not_metni, "--kaynak", kaynak]

    if dry_run:
        onizleme = []
        for aid, kip in plan:
            if kip == "onay":
                k, args = onay_komutu(aid)
                onizleme.append({"adim": aid, "komut": [k, *args], "durum": "planlandi"})
            else:
                komutlar = _durak1_komutlari(film, aid, durumlar.get(aid))
                secili = komutlar[:1] if kip == "ilk" else komutlar
                onizleme += [{"adim": aid, "komut": [k, *args], "durum": "planlandi"} for k, args in secili]
                if not secili:
                    onizleme.append({"adim": aid, "komut": ["oto", aid], "durum": "planlandi"})
        rapor["calistirilan"] = onizleme
        if bekle_uyari:
            rapor["uyarilar"] = [bekle_uyari]
        return 0, rapor

    calistirilan, uyarilar = [], []
    if bekle_uyari:
        uyarilar.append(bekle_uyari)
    hata_msg = None
    for aid, kip in plan:
        if kip == "onay":
            k, args = onay_komutu(aid)
            rc, out, err = _calistir_kaydet(runner_fn, calistirilan, aid, k, args)
            hata_msg = None if rc == 0 else (err or out or f"cikis {rc}").strip()[-300:]
        elif kip == "ilk":
            tum = _durak1_komutlari(film, aid, durumlar.get(aid))
            ilk = [c for c in tum if c[1][0] != "onayla"] if aid == "senaryo" else tum[:1]
            for k, args in ilk:
                rc, out, err = _calistir_kaydet(runner_fn, calistirilan, aid, k, args)
                hata_msg = None if rc == 0 else (err or out or f"cikis {rc}").strip()[-300:]
        elif kip == "durak23":
            if aid == "muzik":
                hata_msg = _muzik_yurut(film, runner_fn, calistirilan)
                if hata_msg and _mlx_erisilemiyor_mu(hata_msg):
                    return 0, _muzik_bekle(film, calistirilan, uyarilar, hata_msg)
            elif aid == "sfx":
                _sfx_yurut(film, runner_fn, calistirilan, uyarilar)
                hata_msg = None
            elif aid == "kurgu":
                _dailies_oto_sec(film)
                _calistir_kaydet(runner_fn, calistirilan, "kurgu", "dinamik", ["hareket", str(film)])
                _edit_json_hazirla(film)
                _gecis_uyarilari(film, uyarilar)
                _olay_sfx_yurut(film, runner_fn, calistirilan, uyarilar)
                _edit_json_hazirla(film)
                _kesilemez_anlari_isaretle(film, runner_fn, calistirilan)
                k_args = [str(film)]
                if _overlay_var(film):
                    k_args.append("--katman-bindir")
                rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "kurgu", "kurgu", k_args)
                hata_msg = None if rc == 0 else (err or out or f"kurgu cikis {rc}").strip()[-300:]
                if not hata_msg:
                    _stil_kurgu_yurut(film, runner_fn, calistirilan, uyarilar)
                    hata_msg = _miks_yurut(film, runner_fn, calistirilan, uyarilar)
            elif aid == "lisans":
                rc, out, err = _calistir_kaydet(runner_fn, calistirilan, "lisans", "lisans", [str(film)])
                if rc == 2:
                    uyarilar.append("Lisans raporunda kritik uyarilar var (08_teslim/LICENSE_REPORT.md).")
                    hata_msg = (err or out or "Lisans raporunda kritik uyarilar var (08_teslim/LICENSE_REPORT.md).").strip()[-300:]
                    oto = _oto_oku(film)
                    oto["durum"] = "hata"
                    oto["son_hata"] = f"lisans: {hata_msg}"
                    oto["uyarilar"] = list(uyarilar)
                    _oto_yaz(film, oto)
                    son = durum_hesapla(film)
                    son["calistirilan"] = calistirilan
                    son["uyarilar"] = list(uyarilar)
                    return 2, son
                else:
                    hata_msg = None if rc == 0 else (err or out or f"lisans cikis {rc}").strip()[-300:]
        else:
            hata_msg = _durak1_adim_yurut(film, aid, durumlar.get(aid), runner_fn, calistirilan, uyarilar, otomatik_onay=otomatik_onay)
        if hata_msg:
            oto = _oto_oku(film)
            oto["durum"] = "hata"
            oto["son_hata"] = f"{aid}: {hata_msg}"
            oto["uyarilar"] = list(uyarilar)
            _oto_yaz(film, oto)
            son = durum_hesapla(film)
            son["calistirilan"] = calistirilan
            son["uyarilar"] = list(uyarilar)
            return 1, son

    oto = _oto_oku(film)
    oto["durum"] = "hazir"
    oto["son_hata"] = None
    oto["uyarilar"] = list(uyarilar)
    _oto_yaz(film, oto)
    son = durum_hesapla(film)
    son["calistirilan"] = calistirilan
    son["uyarilar"] = list(uyarilar)
    return 0, son


def durdur(film):
    film = Path(film).resolve()
    oto = _oto_oku(film)
    oto["durdur_istendi"] = True
    oto["durum"] = "duraklatildi"
    _oto_yaz(film, oto)
    return 0, durum_hesapla(film)


def devam(film, durak=1, dry_run=False, calistir=None, katman="taslak", adim=None, boyut="1920x1080", mlx_bosalt_fn=None,
          blender_sahne=False, yeniden_dene=_kurtarma.MAX_DENEME, blender_onay=False, guvenli_mod=False):
    film = Path(film).resolve()
    if not dry_run:
        oto = _oto_oku(film)
        oto["durdur_istendi"] = False
        oto["durum"] = "hazir"
        oto["son_hata"] = None
        oto.pop("muzik_bekleme_nedeni", None)
        _oto_yaz(film, oto)
    return baslat(film, durak=durak, dry_run=dry_run, calistir=calistir, katman=katman, adim=adim, boyut=boyut, mlx_bosalt_fn=mlx_bosalt_fn,
                  blender_sahne=blender_sahne, yeniden_dene=yeniden_dene, blender_onay=blender_onay, guvenli_mod=guvenli_mod)


def _yazdir(rapor, as_json):
    if as_json:
        print(json.dumps(rapor, ensure_ascii=False, indent=2))
        return
    print(f"Film: {rapor['film']} | durum: {rapor['durum']} | durak: {rapor['aktif_durak']}")
    print(f"Ozet: {rapor['ozet']}")
    for x in rapor["adimlar"]:
        k = f" [{x['kaynak']}]" if x["kaynak"] else ""
        print(f"  - [D{x['durak']}] {x['ad']:22} {x['durum']:10}{k}  ({x['ozet']})")
    if rapor.get("son_hata"):
        print(f"HATA: {rapor['son_hata']}", file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)

    p = alt.add_parser("durum"); p.add_argument("film"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("baslat"); p.add_argument("film")
    p.add_argument("--durak", type=int, choices=[1, 2, 3], default=1)
    p.add_argument("--katman", choices=KATMAN_SECENEK, default="taslak")
    p.add_argument("--adim", type=int, choices=ADIM_SECENEK, default=None)
    p.add_argument("--boyut", choices=BOYUT_SECENEK, default="1920x1080")
    p.add_argument("--blender-sahne", action="store_true", help="opsiyonel Blender set-kur/sahne-kur (varsayilan kapali; ikinci baslatmada onaylanir)")
    p.add_argument("--blender-onay", action="store_true", help="engine=blender planlarinin agir cekimini onaylar (verilmezse ilk baslatma sure tahminiyle durur)")
    p.add_argument("--yeniden-dene", type=int, choices=range(0, _kurtarma.MAX_DENEME + 1), default=_kurtarma.MAX_DENEME, metavar="N")
    p.add_argument("--guvenli-mod", action="store_true", help="H3 cekiminde guvenli mod (--guvenli-mod)")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("adim"); p.add_argument("film")
    p.add_argument("--onayla", action="store_true"); p.add_argument("--not", dest="not_", default="")
    p.add_argument("--otomatik-onay", action="store_true", help="--not olmadan sinopsis/senaryo onayini kaynak=otomatik kaydeder (yonetmen onayi yerine GECMEZ; acik izin)")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("durdur"); p.add_argument("film"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("devam"); p.add_argument("film")
    p.add_argument("--durak", type=int, choices=[1, 2, 3], default=1)
    p.add_argument("--katman", choices=KATMAN_SECENEK, default="taslak")
    p.add_argument("--adim", type=int, choices=ADIM_SECENEK, default=None)
    p.add_argument("--boyut", choices=BOYUT_SECENEK, default="1920x1080")
    p.add_argument("--blender-sahne", action="store_true", help="opsiyonel Blender set-kur/sahne-kur (varsayilan kapali; ikinci baslatmada onaylanir)")
    p.add_argument("--blender-onay", action="store_true", help="engine=blender planlarinin agir cekimini onaylar (verilmezse ilk baslatma sure tahminiyle durur)")
    p.add_argument("--yeniden-dene", type=int, choices=range(0, _kurtarma.MAX_DENEME + 1), default=_kurtarma.MAX_DENEME, metavar="N")
    p.add_argument("--guvenli-mod", action="store_true", help="H3 cekiminde guvenli mod (--guvenli-mod)")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", dest="as_json", action="store_true")

    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    if not film.exists():
        print(f"HATA: film klasoru bulunamadi: {film}", file=sys.stderr)
        sys.exit(2)

    if a.komut == "durum":
        rc, rapor = 0, omurga_ekle(film, durum_hesapla(film))
    elif a.komut == "baslat":
        rc, rapor = baslat(film, durak=a.durak, dry_run=a.dry_run, katman=a.katman, adim=a.adim, boyut=a.boyut,
                          blender_sahne=a.blender_sahne, yeniden_dene=a.yeniden_dene, blender_onay=a.blender_onay,
                          guvenli_mod=a.guvenli_mod)
    elif a.komut == "adim":
        rc, rapor = adim(film, onayla=a.onayla, not_=a.not_, dry_run=a.dry_run, otomatik_onay=a.otomatik_onay)
    elif a.komut == "durdur":
        rc, rapor = durdur(film)
    else:
        rc, rapor = devam(film, durak=a.durak, dry_run=a.dry_run, katman=a.katman, adim=a.adim, boyut=a.boyut,
                          blender_sahne=a.blender_sahne, yeniden_dene=a.yeniden_dene, blender_onay=a.blender_onay,
                          guvenli_mod=a.guvenli_mod)

    _yazdir(rapor, a.as_json)
    sys.exit(rc)


if __name__ == "__main__":
    main()
