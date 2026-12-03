"""Diyalog ses kilidi ve zamanlama on kontrolu (P2).

Kilit: `06_ses/diyalog_kilidi.json` -> {"kilitler": {vo_id: {dosya, sha256, sure_s, konusan, plan, onay_kaynagi, tarih}}}.
Kilidi yalniz yonetmenin acik komutu yazar (`sinema.py ses kilitle ... --kaynak <kim>`); ajan kilitlemez.
Kilitli bir ses dosyasi sonradan degisirse dudak senkronu engellenir: senkron eski sese gore cizilmis olurdu.

Zamanlama (plan basina, `sound.json` ogesinin `plan` alani): planin VO toplami `duration_s` ile karsilastirilir.
  sigar      VO <= plan
  sikisik    VO <= plan * 1.10   (atempo ile hizlandirilabilir)
  sigmaz     VO >  plan * 1.10   (plani uzat ya da bol)
  h3_tavani  VO >  10 sn          (tek H3 klibinin guvenli ust siniri; uzun diyalog birden cok plana bolunur)
"""
import datetime
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

SIKISIK_ORAN = 1.10
# ogrenilenler 47: tek klip en cok 10 sn (12 sn'de OOM riski).
H3_TAVAN_S = 10.0
ARKADAN = ("seen from behind", "from behind", "back view", "arkadan")
ENGELLEYEN = ("sigmaz", "h3_tavani")


def kilit_yolu(film):
    return Path(film) / "06_ses" / "diyalog_kilidi.json"


def vo_ogeleri(film):
    plan = _ortak.json_oku(Path(film) / "06_ses" / "sound.json", {"items": []}) or {}
    return [it for it in plan.get("items") or [] if isinstance(it, dict) and it.get("tur") == "vo" and it.get("id") and it.get("out")]


def _sha256(yol):
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for parca in iter(lambda: f.read(1 << 20), b""):
            h.update(parca)
    return h.hexdigest()


def _kilitler(film):
    return (_ortak.json_oku(kilit_yolu(film), {}) or {}).get("kilitler") or {}


def kilitle(film, kaynak, ids=None, sure_fn=_ortak.ffprobe_sure):
    """Var olan VO dosyalarini kilitler; kilitlenen kimlikleri doner. `kaynak` (onaylayan) zorunlu.
    Kimlik verilmezse yalniz kilitsiz VO'lar kilitlenir; kilitten sonra degismis VO acikca adiyla yeniden kilitlenir."""
    if not str(kaynak or "").strip():
        raise ValueError("kilit icin onay kaynagi gerekir (--kaynak); ajan kendiliginden kilitlemez.")
    film = Path(film)
    secim = set(ids) if ids else {vid for vid, d in kilit_durumu(film).items() if d == "kilitsiz"}
    tarih = datetime.datetime.now().isoformat(timespec="seconds")
    yeni = {}
    for it in vo_ogeleri(film):
        yol = film / it["out"]
        if it["id"] not in secim or not yol.exists():
            continue
        yeni[it["id"]] = {"dosya": it["out"], "sha256": _sha256(yol), "sure_s": round(float(sure_fn(yol)), 3),
                          "konusan": it.get("konusan", ""), "plan": it.get("plan", ""),
                          "onay_kaynagi": str(kaynak).strip(), "tarih": tarih}
    _ortak.json_yaz(kilit_yolu(film), {"kilitler": {**_kilitler(film), **yeni}})
    return sorted(yeni)


def kilit_durumu(film):
    """{vo_id: kilitli | degisti | kilitsiz | dosya_yok}"""
    film = Path(film)
    kilitler = _kilitler(film)
    durum = {}
    for it in vo_ogeleri(film):
        yol = film / it["out"]
        kayit = kilitler.get(it["id"])
        if not yol.exists():
            durum[it["id"]] = "dosya_yok"
        elif not kayit:
            durum[it["id"]] = "kilitsiz"
        else:
            durum[it["id"]] = "kilitli" if kayit.get("sha256") == _sha256(yol) and kayit.get("dosya") == it["out"] else "degisti"
    return durum


def _shotlar(film):
    return {s["id"]: s for s in (_ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {}) or {}).get("shots") or []
            if isinstance(s, dict) and s.get("id")}


def _arkadan_mi(shot):
    metin = " ".join(str(x or "") for x in (shot.get("gaze_direction"), (shot.get("en") or {}).get("gaze_direction"),
                                             shot.get("prompt"), shot.get("aciklama"))).lower()
    return any(k in metin for k in ARKADAN)


def _sinif(vo_s, plan_s):
    if vo_s > H3_TAVAN_S:
        return "h3_tavani"
    if plan_s > 0 and vo_s <= plan_s:
        return "sigar"
    if plan_s > 0 and vo_s <= plan_s * SIKISIK_ORAN:
        return "sikisik"
    return "sigmaz"


def zamanlama(film, sure_fn=_ortak.ffprobe_sure):
    """{plan_id: {durum, vo_s, plan_s, vo, atempo?, uyarilar}} yalniz VO'su olan planlar icin."""
    film = Path(film)
    shots = _shotlar(film)
    gruplar = {}
    for it in vo_ogeleri(film):
        if it.get("plan") and (film / it["out"]).exists():
            gruplar.setdefault(it["plan"], []).append(it)
    sonuc = {}
    for pid, ogeler in gruplar.items():
        shot = shots.get(pid, {})
        vo_s = round(sum(float(sure_fn(film / it["out"])) for it in ogeler), 3)
        plan_s = float(shot.get("duration_s") or 0)
        uyarilar = [] if shot else [f"{pid} shotlist'te yok"]
        karakterler = set(shot.get("characters") or [])
        for it in ogeler:
            if it.get("konusan") and karakterler and it["konusan"] not in karakterler:
                uyarilar.append(f"{it['id']}: konusan {it['konusan']} planin karakterlerinde yok")
        if shot and _arkadan_mi(shot):
            uyarilar.append("karakter arkadan goruluyor: dudak senkronu gerekmez")
        satir = {"durum": _sinif(vo_s, plan_s), "vo_s": vo_s, "plan_s": plan_s, "vo": [it["id"] for it in ogeler],
                 "uyarilar": uyarilar}
        if satir["durum"] == "sikisik":
            satir["atempo"] = round(vo_s / plan_s, 4)
        sonuc[pid] = satir
    return sonuc


def cekim_on_kontrol_sorunu(film, secili, sure_fn=_ortak.ffprobe_sure):
    """Cekilecek planlardan diyalogu sigmayanlarin aciklamasi; sorun yoksa bos."""
    kotu = [f"{pid} ({s['durum']}: VO {s['vo_s']:g} sn / plan {s['plan_s']:g} sn)"
            for pid, s in sorted(zamanlama(film, sure_fn).items()) if pid in secili and s["durum"] in ENGELLEYEN]
    if not kotu:
        return ""
    return ("diyalog plana sigmiyor: " + ", ".join(kotu) +
            ". Plani uzat ya da bol (sinema.py ses zamanlama <film>)")


def kapi_maddesi(film):
    """Uretim kapisi maddesi; VO yoksa None. Kilitsiz/degisen ses uyaridir (sert kapi degil)."""
    durum = kilit_durumu(film)
    if not durum:
        return None
    eksik = sorted(k for k, v in durum.items() if v != "kilitli")
    ad = "Diyalog ses kilidi"
    if not eksik:
        return {"id": "diyalog_kilidi", "ad": ad, "durum": "ok", "detay": f"{len(durum)} VO kilitli."}
    return {"id": "diyalog_kilidi", "ad": ad, "durum": "uyari",
            "detay": "Kilitsiz ya da degismis VO: " + ", ".join(f"{k} ({durum[k]})" for k in eksik)}


def dudak_sorunu(film, ses):
    """Ses, kilitli bir VO ise ve dosya kilitten sonra degistiyse engel aciklamasi; degilse bos."""
    film = Path(film)
    try:
        hedef = Path(ses).resolve()
    except OSError:
        return ""
    for vid, kayit in _kilitler(film).items():
        if (film / kayit.get("dosya", "")).resolve() != hedef:
            continue
        if not hedef.exists() or _sha256(hedef) != kayit.get("sha256"):
            return (f"{vid} kilitlendikten sonra degisti; dudak senkronu eski sese gore cizilirdi. "
                    "Yonetmen sesi yeniden kilitlemeli (sinema.py ses kilitle <film> --vo " + vid + " --kaynak <kim>)")
    return ""


def atlama_kaydet(film, sorun, gerekce):
    """Yonetmenin `--diyalog-atla GEREKCE` ile gectigi on kontrolu kilit dosyasina yazar."""
    eski = _ortak.json_oku(kilit_yolu(film), {}) or {}
    satir = {"sorun": sorun, "gerekce": str(gerekce).strip(), "tarih": datetime.datetime.now().isoformat(timespec="seconds")}
    _ortak.json_yaz(kilit_yolu(film), {**eski, "atlamalar": [*(eski.get("atlamalar") or []), satir]})


def film_bul(ses):
    """`.../<film>/06_ses/...` yolundan film klasorunu bulur; bulamazsa None."""
    for ust in Path(ses).resolve().parents:
        if ust.name == "06_ses":
            return ust.parent
    return None
