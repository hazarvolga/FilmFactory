#!/usr/bin/env python3
"""sinema-studyo kapilari: SKILL.md'deki onay kapilarinin kodla uygulanan hali (2.4.0).

Her `*_sorunu` fonksiyonu sorun yoksa '' (veya bos liste), varsa Turkce gerekce doner; kendisi cikis yapmaz.
Engelleme tek yerde: `uygula`; yalniz sert kapilar (`_kapi_kademe.SERT_KAPILAR`) durdurur, digerleri uyari basar. Onay kayitlari <film>/onaylar.json dosyasinda tutulur (yazan: onay.py).

`uygula` uzerinden giden sert kapilar yalniz `hat_surumu >= 2.4` olan filmlerde engeller (istisna: cekim_kuyrugu.kilit_keyframe_kontrol dogrudan cikis 3 verir, her yasta; `--zorla` gecer, yonetmen karari) (film_baslat.py yeni filmde yazar).
Daha eski filmlerde ayni kontrol uyari basar ve devam eder: suren uretimler yarida kalmasin.
"""
import datetime
import hashlib
import re
import subprocess
import sys
from pathlib import Path

import _kapi_kademe
import _miks_kaynak
import _niyet
import _ortak
import _tarif

ZORUNLU_SURUM = (2, 4)
NIYET_SURUM = (2, 6)
ONAY_KAYNAKLARI = ("yonetmen", "otomatik")
BRIEF_ZORUNLU = {          # etiket -> brief.md alan basliginda aranan kok (kucuk harf, Turkce karaktersiz)
    "Amac": "amac", "Sure": "sure", "Platform": "platform", "Gosterim bolgesi": "bolge", "GPU butcesi": "gpu",
}
REC709_ETIKET = {"color_range": "tv", "color_space": "bt709", "color_transfer": "bt709", "color_primaries": "bt709"}
MLX_SUREC = re.compile(r"mlx[-_ ]?serve", re.I)
MLX_RSS_GB_MAX = 4.0
H3_BOS_RAM_GB_MIN = 24.0   # GUI telemetrisiyle ayni esik (gui/backend/guards.py H3_MIN_FREE_GB)


# ---------------------------------------------------------------- onay kaydi
def onay_yolu(film):
    return Path(film) / "onaylar.json"


def onay_oku(film):
    veri = _ortak.json_oku(onay_yolu(film), {})
    # Bilinmeyen anahtarlar (orn. omurga_kapi) korunur: onay yazimi onlari silmemeli.
    return {**veri, "hat_surumu": veri.get("hat_surumu"), "onaylar": veri.get("onaylar", {}),
            "atlamalar": veri.get("atlamalar", [])}


def onay_kaynagi(kayit):
    """Onay kaydinin kaynagi: 'yonetmen' | 'otomatik'. Eski kayitlarda alan yoksa 'yonetmen'."""
    if isinstance(kayit, dict) and kayit.get("kaynak") in ONAY_KAYNAKLARI:
        return kayit["kaynak"]
    return "yonetmen"


def onay_kaynaklari_ozeti(film):
    """onaylar.json icindeki mevcut kayitlarin normalize edilmis kaynak haritasi."""
    onaylar = onay_oku(film)["onaylar"]
    out = {}
    if isinstance(onaylar.get("storyboard"), dict):
        out["storyboard"] = onay_kaynagi(onaylar["storyboard"])
    for grup in ("keyframe", "niyet", "tema"):
        g = onaylar.get(grup)
        if isinstance(g, dict) and g:
            out[grup] = {k: onay_kaynagi(v) for k, v in g.items() if isinstance(v, dict)}
    return out


def zorunlu_mu(film, en_az=ZORUNLU_SURUM):
    """Film `en_az` (varsayilan 2.4) ve sonrasi bir hatla mi acildi? Degilse kapilar yalniz uyarir."""
    surum = str(onay_oku(film)["hat_surumu"] or "")
    parca = re.findall(r"\d+", surum)[:2]
    return len(parca) == 2 and tuple(int(x) for x in parca) >= en_az


def simdi():
    return datetime.datetime.now().isoformat(timespec="seconds")


def dosya_ozeti(dosyalar):
    """Dosya adlari ve iceriklerinin sha256'si; onaylanan sey degisince onay bayatlasin diye."""
    h = hashlib.sha256()
    for p in sorted(Path(x) for x in dosyalar):
        h.update(p.name.encode("utf-8"))
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def metin_ozeti(*parcalar):
    return hashlib.sha256("\x1f".join(str(p) for p in parcalar).encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- A4 keyframe goz kapisi
# Otomatik denetimin plana yazdigi izler; kare degisince (oto, pilot karari, GUI secimi) uc alan birlikte silinir.
KARE_DENETIM_IZLERI = ("keyframe_kontrol", "keyframe_denetim", "keyframe_kisi")


def keyframe_dosyalari(film, shot):
    return [Path(film) / shot[k] for k in ("keyframe", "end_keyframe") if shot.get(k)]


def keyframe_durumlari(film):
    """Keyframe'i olan her plan icin goz denetimi durumu: 'ok' | 'eksik' | 'bayat' (kare denetimden sonra degismis)."""
    sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []})
    kayit = onay_oku(film)["onaylar"].get("keyframe", {})
    durum = {}
    for s in sl.get("shots", []):
        dosyalar = [p for p in keyframe_dosyalari(film, s) if p.exists()]
        if not dosyalar:
            continue
        k = kayit.get(s["id"])
        durum[s["id"]] = "eksik" if not k else ("ok" if k.get("ozet") == dosya_ozeti(dosyalar) else "bayat")
    return durum


def keyframe_kaynaklari(film):
    """onaylar.json keyframe kayitlarinin kaynagi: {shot_id: 'yonetmen' | 'otomatik'}."""
    kayit = onay_oku(film)["onaylar"].get("keyframe", {})
    if not isinstance(kayit, dict):
        return {}
    return {sid: onay_kaynagi(k) for sid, k in kayit.items() if isinstance(k, dict)}


KEYFRAME_IPUCU = " ('onay ver --kapi keyframe --shot <id> --bakis ok --anatomi ok --fizik ok')"


def _keyframe_parcalari(film, shotlar=None):
    """(kayit_parcalari, kontrol_parcalari): goz kaydi eksik/bayat/otomatik olanlar ve otomatik denetimin 'kontrol gerekli'
    isaretledigi kareler (gercek sorun). `shotlar` verilirse yalniz o planlara bakilir."""
    sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []})
    durum = {sid: d for sid, d in keyframe_durumlari(film).items() if shotlar is None or sid in shotlar}
    kaynaklar = keyframe_kaynaklari(film)
    eksik = [sid for sid, d in durum.items() if d == "eksik"]
    bayat = [sid for sid, d in durum.items() if d == "bayat"]
    otomatik = [sid for sid, d in durum.items() if d == "ok" and kaynaklar.get(sid) == "otomatik"]
    kontrol = [s["id"] for s in sl.get("shots", []) if s.get("id") and s.get("keyframe_kontrol") == "gerekli"
               and (shotlar is None or s["id"] in shotlar)]
    kayit = []
    if eksik:
        kayit.append(f"goz denetimi kaydi yok: {', '.join(eksik)}")
    if bayat:
        kayit.append(f"kare degismis, denetim bayat: {', '.join(bayat)}")
    if otomatik:
        kayit.append(f"otomatik, yonetmen bakmadi: {', '.join(otomatik)}")
    kontrol_parca = [f"keyframe denetimi basarisiz (kontrol gerekli): {', '.join(kontrol)}"] if kontrol else []
    return kayit, kontrol_parca


KONTROL_IPUCU = (" (kareyi yeniden sec: Karar Odasi keyframe karari; ya da duzeltip sec. "
                 "'kontrol gerekli' isareti yalniz kare (yeniden) secilince kalkar; goz denetimi kaydi kaldirmaz. "
                 "Gerekirse yonetmen --kapi-atla ile gecer)")


def _metin(parca, ipucu=KEYFRAME_IPUCU):
    return "; ".join(parca) + (ipucu if parca else "")


def keyframe_sorunu(film):
    """Shotlist'teki her keyframe icin guncel 3 maddelik goz denetimi (bakis, anatomi, fizik) var mi?"""
    kayit, kontrol = _keyframe_parcalari(film)
    return _metin(kayit) + _metin(kontrol, KONTROL_IPUCU)


def otomatik_kip_mi(film):
    """onaylar.json 'kip' == 'otomatik' (Faz B). Okunamazsa yonetmen kipi sayilir."""
    return onay_oku(film).get("kip") == "otomatik"


def keyframe_sorunu_kipe_gore(film):
    """(blok, uyari). Otomatik kipte goz kaydi eksik/bayat yalniz uyaridir (yonetmen isterse sonra onaylar);
    otomatik denetimin 'kontrol gerekli' dedigi kare her kipte bloktur. Yonetmen kipinde hepsi blok."""
    kayit, kontrol = _keyframe_parcalari(film)
    if otomatik_kip_mi(film):
        return _metin(kontrol, KONTROL_IPUCU), _metin(kayit)
    return _metin(kayit) + _metin(kontrol, KONTROL_IPUCU), ""


def keyframe_sorunu_kademeli(film, shotlar=None):
    """(kontrol, kayit). `kontrol`: otomatik denetimin 'kontrol gerekli' dedigi kareler (sert kapi, her kipte);
    `kayit`: goz denetimi kaydi eksik/bayat kareler (uyari kapisi, yonetmen isterse sonra onaylar).
    `shotlar` verilirse yalniz o planlara bakilir (cekim yalniz cekecegi planlarin isaretiyle durur)."""
    kayit, kontrol = _keyframe_parcalari(film, shotlar)
    return _metin(kontrol, KONTROL_IPUCU), _metin(kayit)


# ---------------------------------------------------------------- A1 storyboard onayi
def storyboard_dosyalari(film):
    return sorted((Path(film) / "03_previz").glob("storyboard_p*.png"))


def storyboard_sorunu(film):
    tahta = storyboard_dosyalari(film)
    if not tahta:
        return "storyboard tahtasi yok ('storyboard tahta' ile uret)"
    k = onay_oku(film)["onaylar"].get("storyboard")
    if not k:
        return "storyboard tahtasi icin yonetmen onayi yok ('onay ver --kapi storyboard --not \"<yonetmenin sozu>\"')"
    if k.get("ozet") != dosya_ozeti(tahta):
        return "storyboard onayi bayat: tahta onaydan sonra degismis, yeniden onaylat"
    return ""


def storyboard_sorunu_kipe_gore(film):
    """(blok, uyari). Otomatik kipte yonetmen onayi eksik/bayat yalniz uyaridir. Tahta hic yoksa onaylanacak bir sey
    olmadigindan sorun yine doner, ama STORYBOARD kapisi uyari kademesinde oldugundan `uygula` onu uyari olarak
    gecirir (engel degil). Yonetmen kipinde sorun blok olarak doner."""
    sorun = storyboard_sorunu(film)
    if sorun and otomatik_kip_mi(film) and storyboard_dosyalari(film):
        return "", sorun
    return sorun, ""


# ---------------------------------------------------------------- KILIT 2 picture lock (danisma; hicbir kapi beklemez)
def picture_lock_durumu(film):
    """'yok' | 'ok' | 'bayat': onaylar.json picture_lock kaydinin ozeti bugunku kurgu imzasiyla ayni mi?"""
    k = onay_oku(film)["onaylar"].get("picture_lock")
    if not isinstance(k, dict):
        return "yok"
    return "ok" if k.get("ozet") == _miks_kaynak.imza(film) else "bayat"


# ---------------------------------------------------------------- A3 tema onayi
def tema_ozeti(tema):
    return metin_ozeti(tema.get("motif", ""), tema.get("akorlar", ""))


def tema_oku(film, ad):
    sp = _ortak.json_oku(Path(film) / "06_ses" / "score_plan.json", {"temalar": {}})
    return sp.get("temalar", {}).get(ad)


def tema_sorunu(film, ad):
    tema = tema_oku(film, ad)
    if not tema:
        return f"score_plan.json temalar.{ad} yok"
    k = onay_oku(film)["onaylar"].get("tema", {}).get(ad)
    if not k:
        return f"tema {ad} icin yonetmen onayi yok ('onay ver --kapi tema --tema {ad} --not \"<yonetmenin sozu>\"')"
    if k.get("ozet") != tema_ozeti(tema):
        return f"tema {ad} onayi bayat: motif veya akorlar onaydan sonra degismis"
    return ""


# ---------------------------------------------------------------- 2.6 niyet karti ve bitis karesi
def _planlar(film):
    return _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []}).get("shots", [])


def _niyet_plan_durumu(kayit, s):
    kart = s.get("niyet")
    if not kart:
        return "yok"
    if _tarif.eksik_soru(kart):
        return "eksik"
    if s["id"] not in kayit:
        return "onaysiz"
    return "ok" if kayit[s["id"]].get("ozet") == _niyet.icerik_ozeti(kart) else "bayat"


def _h3_plan_mi(s):
    return str(s.get("engine") or "h3").strip().lower() == "h3"


def niyet_durumlari(film):
    """Plan basina 'yok' | 'eksik' | 'onaysiz' | 'bayat' | 'ok'. Hat 2.6 oncesi filmde bos sozluk."""
    if not zorunlu_mu(film, en_az=NIYET_SURUM):
        return {}
    kayit = onay_oku(film)["onaylar"].get("niyet", {})
    # Kodla uretilen (h3 olmayan) planda niyet karti yapay zeka keyframe isteminin girdisidir; kart ve onay istenmez
    # (otomatik pilotun niyet adimi da yalniz h3 planlarina kart yazar, yoksa kod planli film storyboard kapisini hic gecemezdi).
    return {s["id"]: _niyet_plan_durumu(kayit, s) for s in _planlar(film) if _h3_plan_mi(s)}


def niyet_istege_bagli_durumlari(film):
    """H3 olmayan (Blender/kod) planlarda yonetmen isterse verdigi niyet onayinin durumu. Kapiyi ETKILEMEZ:
    yalniz gosterim ve kayit icindir. Karti olmayan plan icin 'yok'."""
    if not zorunlu_mu(film, en_az=NIYET_SURUM):
        return {}
    kayit = onay_oku(film)["onaylar"].get("niyet", {})
    return {s["id"]: _niyet_plan_durumu(kayit, s) for s in _planlar(film) if not _h3_plan_mi(s)}


NIYET_ACIKLAMA = (("yok", "niyet karti yok"), ("eksik", "kart eksik"),
                  ("onaysiz", "yonetmen onayi yok"), ("bayat", "kart onaydan sonra degismis"))


def niyet_sorunu(film, shotlar=None):
    """Secili planlarin hepsi 'ok' degilse durumlara gore gruplanmis tek mesaj."""
    durum = {k: v for k, v in niyet_durumlari(film).items() if shotlar is None or k in shotlar}
    parca = []
    for ad, aciklama in NIYET_ACIKLAMA:
        ids = [k for k, v in durum.items() if v == ad]
        if ids:
            parca.append(f"{aciklama}: {', '.join(ids)}")
    if not parca:
        return ""
    return ("; ".join(parca) + " ('niyet yaz' ile kart yaz, 'niyet duzelt' ile tamamla, "
            "'onay ver --kapi niyet --shot <id> --not \"<yonetmenin sozu>\"' ile onayla)")


def bitis_karesi_sorunu(film, shotlar=None):
    """Iki kareli plan turunda (tarif `iki_kare`) mevcut bir end_keyframe dosyasi sart."""
    if not zorunlu_mu(film, en_az=NIYET_SURUM):
        return ""
    eksik = []
    for s in _planlar(film):
        kart = s.get("niyet")
        if not kart or (shotlar is not None and s["id"] not in shotlar):
            continue
        if not _tarif.tur_var_mi(kart.get("plan_turu")) or not _tarif.tarif(kart["plan_turu"])["iki_kare"]:
            continue
        bitis = s.get("end_keyframe")
        if not bitis or not (Path(film) / bitis).is_file():
            eksik.append(s["id"])
    if not eksik:
        return ""
    return f"bitis karesi yok: {', '.join(eksik)} ('gorsel kare --hangi bitis' ile uret)"


# ---------------------------------------------------------------- 2.6 kesilemez an (kurgu kapisi)
def _an_penceresi(kart):
    """Isaretli anin (bas, bit) saniye penceresi; pencereyi tanimayan plan turunde veya isaretsizde None.
    Pencere genisligi 0 olan turde pencere anin kendisidir."""
    an = kart.get("an") or {}
    sn = an.get("sn")
    if not _tarif.tur_var_mi(kart.get("plan_turu")) or isinstance(sn, bool) or not isinstance(sn, (int, float)):
        return None
    return _tarif.kesilemez_penceresi(kart) or (sn, sn)


def _kesilemez_klip_sorunu(sid, kart, klipler, fps):
    """Tek kesilemez plan icin sorun metni ya da ''. Klipler yalniz o planin klipleridir."""
    pencere = _an_penceresi(kart)
    take = (kart.get("an") or {}).get("take")
    if pencere is None:
        ilk = klipler[0]["take"]
        return (f"{sid}: asil an işaretlenmemiş ('niyet an <film> {sid} --take {ilk} --kare N')")
    uygun = [k for k in klipler if k["take"] == take]
    if not uygun:
        return (f"{sid}: asil an bayat: '{take}' take'inde işaretli, kurgudaki take "
                f"{', '.join(sorted({k['take'] for k in klipler}))} (kurguda kullanılan take'te yeniden işaretle)")
    for k in uygun:
        if k["giris"] / fps <= pencere[0] and pencere[1] <= k["cikis"] / fps:
            return ""
    aralik = "; ".join(f"{k['giris'] / fps:.2f}-{k['cikis'] / fps:.2f} sn" for k in uygun)
    return f"{sid}: asil an kurgu dışında (pencere {pencere[0]:.2f}-{pencere[1]:.2f} sn, klip {aralik})"


def kesilemez_sorunu(film, klipler, fps):
    """Kesilemez kartli planlarda isaretli an, kurgudaki bir klibin icinde mi? `klipler`:
    {shot, take (stem), giris, cikis (kare, cikis dahil degil)}. Kartsiz veya kesilemez olmayan plan atlanir."""
    parca = []
    for sid in dict.fromkeys(k["shot"] for k in klipler):
        kart = _niyet.kart_oku(film, sid)
        if not kart or not kart.get("kesilemez"):
            continue
        sorun = _kesilemez_klip_sorunu(sid, kart, [k for k in klipler if k["shot"] == sid], fps)
        if sorun:
            parca.append(sorun)
    return "; ".join(parca)


# ---------------------------------------------------------------- A2 RED take secimi
def red_secim_sorunu(log, shotlar=None):
    """Kalite kapisi RED veren take, 'not' sutununda pafta gerekcesi olmadan SECILDI yapilamaz."""
    kotu = sorted({f"{r.get('shot', '?')} ({r.get('take', '?')})" for r in log
                   if r.get("karar", "").upper() == "SECILDI" and r.get("kapi", "").upper() == "RED"
                   and not (r.get("not") or "").strip() and (shotlar is None or r.get("shot") in shotlar)})
    if not kotu:
        return ""
    return (f"kalite kapisi RED olan take gerekcesiz SECILDI: {', '.join(kotu)} "
            "(paftaya bak; kabul ediyorsan take-log.csv 'not' sutununa gerekceyi yaz, etmiyorsan yeniden cek)")


# ---------------------------------------------------------------- A5 Rec.709
def video_akisi(dosya):
    """ffprobe ile ilk video akisinin renk etiketleri. Dosya okunamazsa bos sozluk."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=pix_fmt,color_range,color_space,color_transfer,color_primaries",
                        "-of", "default=noprint_wrappers=1", str(dosya)], capture_output=True, text=True)
    return dict(satir.split("=", 1) for satir in r.stdout.splitlines() if "=" in satir)


def rec709_sorunu(v, master=False):
    """Gercek Rec.709 (ogrenilenler.md 11): sinirli aralik + bt709 matris, transfer ve primaries; master 10-bit."""
    yanlis = [f"{alan}={v.get(alan) or 'yok'} (beklenen {beklenen})"
              for alan, beklenen in REC709_ETIKET.items() if v.get(alan) != beklenen]
    if master and "10" not in (v.get("pix_fmt") or ""):
        yanlis.append(f"pix_fmt={v.get('pix_fmt') or 'yok'} (master 10-bit olmali)")
    return "; ".join(yanlis)


# ---------------------------------------------------------------- A6 teslim
def teslim_sorunlari(film):
    """Arsiv/teslim oncesi: guncel lisans raporu, kapali inceleme notlari, Rec.709 etiketli master'lar."""
    film = Path(film)
    teslim = film / "08_teslim"
    sorun = []
    rapor, haklar = teslim / "LICENSE_REPORT.md", teslim / "rights.json"
    if not rapor.exists():
        sorun.append("lisans raporu yok ('lisans <film>' calistir)")
    elif haklar.exists() and haklar.stat().st_mtime > rapor.stat().st_mtime:
        sorun.append("lisans raporu eski: rights.json rapordan sonra degismis ('lisans <film>' yeniden)")
    notlar = _ortak.json_oku(film / "05_kurgu" / "inceleme.json", {"notlar": []}).get("notlar", [])
    acik = [n for n in notlar if n.get("durum") == "acik"]
    if acik:
        sorun.append(f"{len(acik)} acik inceleme notu var ('inceleme liste', duzelt, 'inceleme kapat')")
    # teslim masterlari .mp4 (hevc10/h264) ya da .mov (ProRes): hepsi Rec.709 etiket denetiminden gecer
    for m in sorted(p for klasor in (teslim, teslim / "masters") for uz in ("*.mp4", "*.mov") for p in klasor.glob(uz)):
        renk = rec709_sorunu(video_akisi(m))
        if renk:
            sorun.append(f"{m.name} Rec.709 degil: {renk}")
    return sorun


# ---------------------------------------------------------------- A7 bellek
MLX_BOSTA_RSS_GB_MAX = 20.0   # 0 yuklu model varken MLX-Serve'in bos Metal onbellegi (macOS otomatik geri alir)


def mlx_rss_gb():
    """Calisan MLX-Serve sureclerinin toplam RSS'i (GB). Olculemezse 0."""
    r = subprocess.run(["ps", "-axo", "rss=,command="], capture_output=True, text=True)
    kb = 0
    for satir in r.stdout.splitlines():
        parca = satir.strip().split(None, 1)
        if len(parca) == 2 and parca[0].isdigit() and MLX_SUREC.search(parca[1]):
            kb += int(parca[0])
    return kb / (1024 * 1024)


def _mlx_yuklu_model_var_mi():
    """MLX-Serve'de gercekten yuklu model var mi? Ulasiilamazsa True doner (guvenli taraf)."""
    import json
    import urllib.request

    taban = _ortak.mlx_url().rstrip("/")
    try:
        with urllib.request.urlopen(f"{taban}/v1/models", timeout=1.5) as resp:
            veri = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:  # noqa: BLE001
        return True
    modeller = veri.get("data")
    if not isinstance(modeller, list):
        return True
    for m in modeller:
        if not isinstance(m, dict):
            continue
        state = str(m.get("state") or "").lower()
        if m.get("loaded") is True or int(m.get("bytes_resident") or 0) > 0 or state in ("loaded", "ready", "active"):
            return True
    return False


def mlx_bellek_sorunu(rss_gb, esik_gb=MLX_RSS_GB_MAX):
    if rss_gb <= esik_gb:
        return ""
    # MLX-Serve API 0 yuklu model bildiriyorsa RSS yalnizca macOS'un geri alabilecegi bos Metal onbellegidir;
    # kullaniciyi durdurma (yalnizca gercekten yuklu model varsa veya asiri bellek sizintisi > 20 GB ise uyar).
    if esik_gb == MLX_RSS_GB_MAX and rss_gb <= MLX_BOSTA_RSS_GB_MAX and not _mlx_yuklu_model_var_mi():
        return ""
    return (f"MLX-Serve {rss_gb:.1f} GB bellek tutuyor (esik {esik_gb:g} GB): H3 ~29 GB ister, 48 GB'ta tasar. "
            "Cekim sekmesindeki 'MLX Modellerini Bosalt' dugmesine basin veya MLX-Serve'i yeniden baslatin")


_VM_SAYFA = re.compile(r"page size of (\d+) bytes")
# purgeable bilerek yok: purgeable sayfalar active/inactive sayilarinin icinde de yer alir; eklemek cift sayimdir.
_VM_SATIR = re.compile(r"^(Pages (?:free|inactive|speculative)):\s+(\d+)\.?$")
BOS_RAM_OLCULEMEDI = "Boş RAM ölçülemedi; güvenlik için çekim başlatılmıyor"


def bos_ram_gb():
    """macOS bos RAM (GB): vm_stat free + inactive + speculative sayfalari (GUI telemetrisiyle ayni formul,
    gui/backend/telemetry.py read_macos_ram). Olculemezse None: BELLEK kapisi bu durumda KAPALIDIR."""
    try:
        r = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=2.0, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    sayfa, toplam, bulundu = 16384, 0, False
    for satir in (r.stdout or "").splitlines():
        m = _VM_SAYFA.search(satir)
        if m:
            sayfa = int(m.group(1))
            continue
        m = _VM_SATIR.match(satir.strip())
        if m:
            toplam += int(m.group(2))
            bulundu = True
    return (toplam * sayfa) / (1024 ** 3) if bulundu else None


def h3_bos_ram_esigi():
    return float(_ortak.ayarlar().get("h3_bos_ram_gb_min", H3_BOS_RAM_GB_MIN))


def bos_ram_sorunu(bos_gb, esik_gb=H3_BOS_RAM_GB_MIN):
    if bos_gb is None:
        return BOS_RAM_OLCULEMEDI
    if bos_gb >= esik_gb:
        return ""
    return (f"bos RAM {bos_gb:.1f} GB (en az {esik_gb:g} GB): H3 ~29 GB ister, 48 GB'ta tasar. "
            "'RAM / Modelleri Bosalt' ile bellegi bosaltip yeniden deneyin")


def bellek_sorunu(rss_gb, bos_gb, mlx_esik_gb=MLX_RSS_GB_MAX, bos_esik_gb=H3_BOS_RAM_GB_MIN):
    """Birlesik BELLEK kapisi: MLX-Serve RSS'i ve bos RAM (Paket1 G4; 2026-12-04 OOM olayi)."""
    sorunlar = [x for x in (mlx_bellek_sorunu(rss_gb, mlx_esik_gb), bos_ram_sorunu(bos_gb, bos_esik_gb)) if x]
    return "; ".join(sorunlar)


# ---------------------------------------------------------------- brief
def _sade(metin):
    return metin.lower().translate(str.maketrans("çğıöşüâî", "cgiosuai"))


def brief_eksik_alanlar(yol):
    p = Path(yol)
    dolu = set()
    for satir in (p.read_text(encoding="utf-8").splitlines() if p.exists() else []):
        if ":" not in satir:
            continue
        etiket, deger = satir.split(":", 1)
        deger = deger.strip().strip("*").strip()
        if not deger or (deger.startswith("(") and deger.endswith(")")):
            continue
        etiket = _sade(etiket.split("(")[0])
        dolu.update(ad for ad, kok in BRIEF_ZORUNLU.items() if kok in etiket)
    return [ad for ad in BRIEF_ZORUNLU if ad not in dolu]


def brief_sorunu(film):
    """Yeni hat: zorunlu alanlar dolu mu. Eski hat: _ortak'taki 5 icerikli satir kurali."""
    if not zorunlu_mu(film):
        return _ortak.brief_sorunu(film)
    eksik = brief_eksik_alanlar(Path(film) / "00_brief" / "brief.md")
    return f"brief'te zorunlu alan(lar) bos: {', '.join(eksik)}" if eksik else ""


# ---------------------------------------------------------------- uygulama
def atlama_yaz(film, kapi, gerekce, komut=""):
    veri = onay_oku(film)
    kayit = {"kapi": kapi, "gerekce": gerekce.strip(), "komut": komut, "zaman": simdi()}
    _ortak.json_yaz(onay_yolu(film), {**veri, "atlamalar": [*veri["atlamalar"], kayit]})


ATLANAMAZ_KAPILAR = frozenset({"BELLEK"})


def uygula(film, kapi, sorun, dry_run=False, atla=None, komut="", en_az=ZORUNLU_SURUM):
    """Kapiyi uygular: sorun yoksa sessiz gecer; varsa yeni hat filminde yalniz sert kapilar cikis 3 ile durdurur,
    uyari kademesi yazar ve devam eder.
    dry-run ve eski hat filmi yalniz uyarir; --kapi-atla gerekcesi onaylar.json'a yazilip gecilir
    (BELLEK kapisi OOM guvenligi nedeniyle --kapi-atla ile atlanamaz)."""
    if not sorun:
        return
    print(f"{kapi} KAPISI: {sorun}.", file=sys.stderr)
    if dry_run:
        print("(dry-run: plan yine de gosteriliyor)", file=sys.stderr)
        return
    if not zorunlu_mu(film, en_az=en_az):
        print(f"({'.'.join(map(str, en_az))} oncesi film: uyari verildi, engellenmedi)", file=sys.stderr)
        return
    if _kapi_kademe.kademe(kapi) == "uyari":
        print("(uyari: engel degil; yonetmen isterse sonra onaylar)", file=sys.stderr)
        return
    if atla and atla.strip():
        if str(kapi).strip().upper() in ATLANAMAZ_KAPILAR:
            print(f"{kapi} KAPISI --kapi-atla ile atlanamaz (OOM guvenligi).", file=sys.stderr)
            sys.exit(3)
        atlama_yaz(film, kapi, atla, komut)
        print(f"(kapi yonetmen gerekcesiyle atlandi ve onaylar.json'a yazildi: {atla.strip()})", file=sys.stderr)
        return
    sys.exit(3)
