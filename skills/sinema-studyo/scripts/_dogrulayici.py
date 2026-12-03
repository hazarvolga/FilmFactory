"""Omurga A2: dogrulayicilar. Bir adimin ciktisi dogru mu? (dosya var mi degil).

Her dogrulayici saf: dogrula(film) -> {ad, durum, neden, oneri, olcum}. Hicbiri dosya yazmaz; pahali olcumler
(ffmpeg) dosya imzasina (yol, mtime, boyut) gore bellekte onbellekte tutulur.
durum: gecti | kaldi | uygulanmaz (bu filmde denetlenecek sey yok) | eksik (henuz olculecek cikti yok) | hata.
"""
import json
import math
import shutil
import subprocess
from pathlib import Path

import _ortak

# Olcutler (spec 3.4)
GORUNUR_ORT_MIN = 24.0   # 0-255 gri ortalama: altindaki kare siyah sayilir
GORUNUR_STD_MIN = 4.0    # duz tek renk kare (bos sahne) icerik sayilmaz
MASTER_LUFS_HEDEF = -14.0
MASTER_LUFS_TOLERANS = 0.5
MASTER_SURE_TOLERANS_SN = 0.5
AN_SON_PAYI_SN = 0.25    # klibin son 0.25 sn'sine konan an otomatik isaret kusuru sayilir (K34)
OLCUM_KARE_FPS = 2
OLCUM_BOYUT = "64:36"
FFMPEG_ZAMAN_ASIMI_SN = 60
GUVENILIR_BOY_KAYNAKLARI = ("tarif_sayi", "yonetmen", "kayit")
GECERLI_MOTORLAR = frozenset({"h3", "kod", "blender"})

_ONBELLEK = {}


def _sonuc(ad, durum, neden="", oneri=None, olcum=None):
    return {"ad": ad, "durum": durum, "neden": neden, "oneri": oneri, "olcum": olcum or {}}


def _oneri(eylem, hedef_adim):
    return {"eylem": eylem, "hedef_adim": hedef_adim}


def _ffmpeg():
    yol = Path("/opt/homebrew/bin/ffmpeg")
    return str(yol) if yol.is_file() else (shutil.which("ffmpeg") or "ffmpeg")


def _onbellekli(tur, video, hesap):
    st = Path(video).stat()
    anahtar = (tur, str(Path(video).resolve()), st.st_mtime_ns, st.st_size)
    if anahtar not in _ONBELLEK:
        _ONBELLEK[anahtar] = hesap(video)
    return _ONBELLEK[anahtar]


# ---------------------------------------------------------------- olcum yardimcilari (gercek)

def _kare_olc_ham(video):
    r = subprocess.run([_ffmpeg(), "-v", "error", "-i", str(video), "-vf",
                        f"fps={OLCUM_KARE_FPS},scale={OLCUM_BOYUT},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True, timeout=FFMPEG_ZAMAN_ASIMI_SN, check=True)
    veri = r.stdout
    if not veri:
        raise ValueError(f"{Path(video).name}: kare okunamadi")
    n = len(veri)
    ort = sum(veri) / n
    std = math.sqrt(sum((b - ort) ** 2 for b in veri) / n)
    return {"ort": round(ort, 2), "std": round(std, 2)}


def kare_olc(video):
    """Orneklenen karelerde gri ortalama ve standart sapma (0-255)."""
    return _onbellekli("kare", video, _kare_olc_ham)


def lufs_olc(video):
    import mix
    return _onbellekli("lufs", video, lambda v: mix.measure(str(v))["integrated_lufs"])


def sure_olc(video):
    return _onbellekli("sure", video, _ortak.ffprobe_sure)


def _gorunur_mu(olcum):
    return olcum["ort"] >= GORUNUR_ORT_MIN and olcum["std"] >= GORUNUR_STD_MIN


def _gorunmezlik_nedeni(olcum):
    if olcum["ort"] < GORUNUR_ORT_MIN:
        return f"siyah (ortalama {olcum['ort']:.0f}/255)"
    return f"düz tek renk, içerik yok (sapma {olcum['std']:.1f})"


# ---------------------------------------------------------------- ortak okuma

def _shotlar(film):
    return (_ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}).get("shots") or []


def _secili_takeler(film):
    """{shot: take video yolu} yalniz SECILDI ve diskte olan takeler."""
    log = _ortak.take_log(film)
    sonuc = {}
    for shot in dict.fromkeys(x.get("shot") for x in log if x.get("shot")):
        take = _ortak.secili_take(log, shot)
        video = Path(film) / "04_cekim" / "takes" / f"{take}.mp4" if take else None
        if video and video.exists():
            sonuc[shot] = video
    return sonuc


def _sureklilik(film):
    yol = Path(film) / "continuity.json"
    return _ortak.json_oku(yol, None) if yol.exists() else None  # yoksa sys.exit degil: dogrulayici 'eksik' der


# ---------------------------------------------------------------- take_gorunur (K32)

def take_gorunur(film, olc=None):
    olc = olc or kare_olc
    takeler = _secili_takeler(film)
    if not takeler:
        return _sonuc("take_gorunur", "eksik", "Seçili take yok.")
    olcum, sorunlar = {}, []
    for shot, video in takeler.items():
        o = olc(video)
        olcum[shot] = o
        if not _gorunur_mu(o):
            sorunlar.append(f"{shot}: {_gorunmezlik_nedeni(o)}")
    if sorunlar:
        return _sonuc("take_gorunur", "kaldi", "Görünür içerik yok: " + "; ".join(sorunlar),
                      _oneri("Planı yeniden çek (kamera, ışık ve nesne kadrajını denetle)", "cekim"), olcum)
    return _sonuc("take_gorunur", "gecti", f"{len(takeler)} seçili take görünür içerik taşıyor.", None, olcum)


# ---------------------------------------------------------------- master_olcum (K40, K41, K44)

def _master_dosyasi(film):
    # Bilincli olarak yalniz .mp4: olculen, kurgu cozunurlugundeki hevc10 onizleme masteridir (karar kuyrugu Master durağı).
    # ProRes .mov teslim dosyasi burada olculmez; Rec.709 etiketini _kapi.teslim_sorunlari denetler.
    adaylar = [p for p in (Path(film) / "08_teslim" / "masters").glob("*.mp4") if p.is_file()]
    return max(adaylar, key=lambda p: p.stat().st_mtime_ns) if adaylar else None


def _beklenen_sure(film):
    if (Path(film) / "05_kurgu" / "edit.json").exists():
        kesim, _fps = _ortak.kesmeler(film)
        if kesim:
            return kesim[-1][1]
    return sum(float(s.get("duration_s") or 0) for s in _shotlar(film))


def master_olcum(film, olc=None, lufs=None, sure=None):
    olc, lufs, sure = olc or kare_olc, lufs or lufs_olc, sure or sure_olc
    master = _master_dosyasi(film)
    if master is None:
        return _sonuc("master_olcum", "eksik", "Master yok.")
    kare, olculen_lufs, olculen_sure = olc(master), lufs(master), sure(master)
    beklenen = _beklenen_sure(film)
    dortk = any((Path(film) / "08_teslim" / "4k").glob("*.mp4"))
    olcum = {"dosya": master.name, "kare": kare, "lufs": olculen_lufs, "sure": olculen_sure,
             "beklenen_sure": beklenen, "4k": dortk}
    sorunlar, oneri = [], None
    if not _gorunur_mu(kare):
        sorunlar.append(f"görüntü {_gorunmezlik_nedeni(kare)}")
        oneri = _oneri("Çekimdeki görünmez planları düzelt, sonra master'ı yeniden üret", "cekim")
    if beklenen and abs(olculen_sure - beklenen) > MASTER_SURE_TOLERANS_SN:
        sorunlar.append(f"süre {olculen_sure:.2f} sn, kurgu {beklenen:.2f} sn")
        oneri = oneri or _oneri("Master'ı güncel kurgudan yeniden üret", "master")
    if abs(olculen_lufs - MASTER_LUFS_HEDEF) > MASTER_LUFS_TOLERANS:
        sorunlar.append(f"ses {olculen_lufs:.1f} LUFS (hedef {MASTER_LUFS_HEDEF:.0f} ± {MASTER_LUFS_TOLERANS})")
        oneri = oneri or _oneri("Miksi -14 LUFS'a göre yeniden yap", "miks")
    dortk_notu = "" if dortk else " 4K master yok (yalnız 1080p)."
    if sorunlar:
        return _sonuc("master_olcum", "kaldi", f"{master.name}: " + "; ".join(sorunlar) + "." + dortk_notu, oneri, olcum)
    return _sonuc("master_olcum", "gecti", f"{master.name}: görüntü, süre ve ses ölçümü uygun." + dortk_notu, None, olcum)


# ---------------------------------------------------------------- gercek_boy (K33)

def gercek_boy(film):
    """Blender'in kullanacagi boy (_gercek_boy.boy_coz: kayit > tarifteki sayi > tip tablosu) her 3B nesnede var mi?"""
    import _gercek_boy
    cont = _sureklilik(film)
    if cont is None:
        return _sonuc("gercek_boy", "eksik", "Süreklilik kaydı yok.")
    glbli = {k: v for k, v in (cont.get("objects") or {}).items() if isinstance(v, dict) and v.get("glb")}
    if not glbli:
        return _sonuc("gercek_boy", "uygulanmaz", "3B modeli olan nesne yok.")
    eksik, kontrol, olcum = [], [], {}
    for nid, n in glbli.items():
        boy = _gercek_boy.boy_coz(n)
        olcum[nid] = boy or {"gercek_boy_m": None, "boy_kaynagi": None}
        if boy is None:
            eksik.append(nid)
        elif boy["boy_kaynagi"] not in GUVENILIR_BOY_KAYNAKLARI or boy.get("boy_guven") != "yuksek":
            kontrol.append(f"{nid} {boy['gercek_boy_m']:g} m ({boy['boy_kaynagi']})")
    if eksik:
        return _sonuc("gercek_boy", "kaldi", "Gerçek boyu bilinmeyen 3B nesne: " + ", ".join(eksik)
                      + " (Blender modeli kendi ölçeğinde koyar).",
                      _oneri("Nesnenin gerçek boyunu (metre) gir", "gercek_boy"), olcum)
    notu = f" Tahmini boy, kontrol edin: {', '.join(kontrol)}." if kontrol else ""
    return _sonuc("gercek_boy", "gecti", f"{len(glbli)} 3B nesnenin gerçek boyu var." + notu, None, olcum)


# ---------------------------------------------------------------- tek_kimlik (K8, K12)

def _ayni_ad(a, b):
    ad_a = _ortak.kimlik_belirtecleri(a.get("tr"))
    return bool(ad_a) and ad_a == _ortak.kimlik_belirtecleri(b.get("tr"))


def _cakismalar(grup, kayitlar, kimlik_kurali):
    ids = [k for k, v in kayitlar.items() if isinstance(v, dict)]
    cift = []
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if (kimlik_kurali and _ortak.ayni_varlik(a, b)) or _ayni_ad(kayitlar[a], kayitlar[b]):
                cift.append(f"{grup} {a} = {b}")
    return cift


def tek_kimlik(film):
    cont = _sureklilik(film)
    if cont is None:
        return _sonuc("tek_kimlik", "eksik", "Süreklilik kaydı yok.")
    cift = (_cakismalar("nesne", cont.get("objects") or {}, kimlik_kurali=True)
            + _cakismalar("mekân", cont.get("locations") or {}, kimlik_kurali=False))
    if cift:
        return _sonuc("tek_kimlik", "kaldi", "Aynı varlığın iki kaydı olabilir: " + "; ".join(cift) + ".",
                      _oneri("Kayıtları birleştir (tek kimlik, tek 3B model)", "sureklilik"), {"ciftler": cift})
    return _sonuc("tek_kimlik", "gecti", "Her varlığın tek kaydı var.")


# ---------------------------------------------------------------- kesilemez_an (K34, K36)

def _plan_suresi(film, shot, take, sure):
    video = Path(film) / "04_cekim" / "takes" / f"{take}.mp4" if take else None
    if video and video.exists():
        return sure(video)
    return float(shot.get("duration_s") or 0)


def _an_sorunu(film, shot, sure):
    import _tarif
    kart = shot.get("niyet") or {}
    an = kart.get("an") or {}
    sn = an.get("sn")
    if not isinstance(sn, (int, float)) or isinstance(sn, bool):
        return f"{shot['id']}: kesilemez ama asıl an işaretlenmemiş" if kart.get("kesilemez") else None
    dur = _plan_suresi(film, shot, an.get("take"), sure)
    if dur and sn > dur - AN_SON_PAYI_SN:
        return f"{shot['id']}: an {sn:.2f} sn, klibin son {AN_SON_PAYI_SN} sn'sinde ({dur:.2f} sn); otomatik işaret"
    pencere = _tarif.kesilemez_penceresi(kart) if _tarif.tur_var_mi(kart.get("plan_turu")) else None
    if kart.get("kesilemez") and pencere and dur and pencere[1] > dur:
        return f"{shot['id']}: kesilemez pencere {pencere[0]:.2f}-{pencere[1]:.2f} sn klipten ({dur:.2f} sn) taşıyor"
    return None


def kesilemez_an(film, sure=None):
    sure = sure or sure_olc
    if not _secili_takeler(film):
        return _sonuc("kesilemez_an", "eksik", "Seçili take yok.")
    ilgili = [s for s in _shotlar(film)
              if (s.get("niyet") or {}).get("kesilemez") or isinstance(((s.get("niyet") or {}).get("an") or {}).get("sn"), (int, float))]
    if not ilgili:
        return _sonuc("kesilemez_an", "uygulanmaz", "Kesilemez ya da işaretli an yok.")
    sorunlar = [m for m in (_an_sorunu(film, s, sure) for s in ilgili) if m]
    if sorunlar:
        return _sonuc("kesilemez_an", "kaldi", "; ".join(sorunlar) + ".",
                      _oneri("Asıl anı take içinde elle işaretle", "kesilemez_an"), {"plan": len(ilgili)})
    return _sonuc("kesilemez_an", "gecti", f"{len(ilgili)} planın asıl anı klip içinde.", None, {"plan": len(ilgili)})


# ---------------------------------------------------------------- look (A4: kilit Karar A'da, burada icerik)

_LOOK_META = frozenset({"schema_version", "kilitli", "kilit_notu", "kilit_tarihi", "kilit_gecmisi", "yasakli_terimler",
                        "referans_etiket", "isim_yasagi_dogrulandi"})


def _look_yapraklari(veri, onek=""):
    """Look DNA'nin anlamli (meta olmayan) dolu yapraklari: {yol: deger}."""
    sonuc = {}
    for k, v in (veri or {}).items():
        if k in _LOOK_META:
            continue
        if isinstance(v, dict):
            sonuc.update(_look_yapraklari(v, f"{onek}{k}."))
        elif v not in ("", None, [], {}):
            sonuc[f"{onek}{k}"] = v
    return sonuc


def look_belirli(film):
    """Look DNA sablondan farkli en az bir anlamli alan tasiyor mu? Kilit aranmaz (kilit Karar A'nin parcasi)."""
    import _look_dna
    sablon = _look_yapraklari(_look_dna.sablon())
    dolu = {k: v for k, v in _look_yapraklari(_look_dna.yukle(film)).items() if sablon.get(k) != v}
    if not dolu:
        return _sonuc("look_belirli", "eksik", "Look DNA şablon halinde; film için belirlenmedi.")
    return _sonuc("look_belirli", "gecti", f"Look DNA'da {len(dolu)} alan belirlendi.", None, {"alan": len(dolu)})


def look_tutarli(film):
    """Look DNA yasakli terim ve ozel ad icermiyor mu? Kilitsiz DNA gecer."""
    import _look_dna
    veri = _look_dna.yukle(film)
    if not veri:
        return _sonuc("look_tutarli", "eksik", "Look DNA yok.")
    uyarilar = _look_dna.dogrula(veri)
    if uyarilar:
        return _sonuc("look_tutarli", "kaldi", "; ".join(uyarilar[:3]),
                      _oneri("Look DNA'daki terimi gözlenebilir nitelikle değiştir", "look_oneri"))
    return _sonuc("look_tutarli", "gecti", "Look DNA yasaklı terim ve özel ad içermiyor.")


# ---------------------------------------------------------------- motor_secili ve animatik_var

def motor_secili(film):
    """Shotlist'teki her planin engine alani dolu ve h3|kod|blender icinde mi?"""
    shots = _shotlar(film)
    if not shots:
        return _sonuc("motor_secili", "eksik", "Shotlist'te plan yok.")
    sorunlar = []
    for s in shots:
        sid = s.get("id") or "?"
        motor = str(s.get("engine") or "").strip().lower()
        if not motor:
            sorunlar.append(f"{sid}: motor boş")
        elif motor not in GECERLI_MOTORLAR:
            sorunlar.append(f"{sid}: geçersiz motor ({motor})")
    if sorunlar:
        return _sonuc("motor_secili", "kaldi", "Motor seçimi eksik veya geçersiz: " + "; ".join(sorunlar[:5]) + ".",
                      _oneri("Her planın engine alanını h3, kod veya blender olarak belirle", "motor_secimi"),
                      {"toplam": len(shots), "sorunlu": len(sorunlar)})
    return _sonuc("motor_secili", "gecti", f"{len(shots)} planın motoru seçili.", None, {"toplam": len(shots)})


def _animatik_dosyasi(film):
    previz = Path(film) / "03_previz"
    if not previz.is_dir():
        return None
    adaylar = [p for p in previz.rglob("*.mp4")
               if p.is_file() and ("animat" in p.name.lower() or p.parent.name.lower() in ("animatic", "animatik"))]
    return max(adaylar, key=lambda p: p.stat().st_mtime_ns) if adaylar else None


def animatik_var(film, sure=None):
    """03_previz altinda animatik mp4 var ve suresi > 0 mi?"""
    sure = sure or sure_olc
    dosya = _animatik_dosyasi(film)
    if dosya is None:
        return _sonuc("animatik_var", "eksik", "Animatik MP4 yok.")
    olculen = float(sure(dosya) or 0)
    olcum = {"dosya": dosya.name, "sure": olculen}
    if olculen <= 0:
        return _sonuc("animatik_var", "kaldi", f"{dosya.name}: süre 0 sn (boş veya bozuk video).",
                      _oneri("Animatiği yeniden üret (sinema.py storyboard animatic)", "animatik"), olcum)
    return _sonuc("animatik_var", "gecti", f"{dosya.name}: {olculen:.2f} sn.", None, olcum)


# ---------------------------------------------------------------- calistirici

DOGRULAYICILAR = {
    "take_gorunur": take_gorunur,
    "master_olcum": master_olcum,
    "gercek_boy": gercek_boy,
    "tek_kimlik": tek_kimlik,
    "kesilemez_an": kesilemez_an,
    "look_belirli": look_belirli,
    "look_tutarli": look_tutarli,
    "motor_secili": motor_secili,
    "animatik_var": animatik_var,
}


def calistir(film, adlar):
    """{ad: sonuc}. Coken dogrulayici 'hata' doner; durum hesabi surer (kaldi sanilmaz, gecti de sayilmaz)."""
    sonuc = {}
    for ad in adlar:
        try:
            sonuc[ad] = DOGRULAYICILAR[ad](Path(film))
        except Exception as e:  # noqa: BLE001 - olcum hatasi rapor edilir
            sonuc[ad] = _sonuc(ad, "hata", f"{ad} çalışamadı: {e}")
    return sonuc


if __name__ == "__main__":
    import sys
    print(json.dumps(calistir(sys.argv[1], list(DOGRULAYICILAR)), ensure_ascii=False, indent=2))
