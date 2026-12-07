#!/usr/bin/env python3
"""sinema-studyo hikaye: anlatim -> sinopsis (-> senaryo) zinciri. Her halka bir oncekine bagli, yonetmen onaylar.

  hikaye.py anlatim <film> (--dosya f | --metin "...") [--json]    yonetmenin anlatimini kaydeder (cumle, sinopsis ya da senaryo)
  hikaye.py sinopsis <film> [--yeniden] [--json]                 anlatimdan sinopsis taslagi (yerel model)
  hikaye.py kaydet <film> sinopsis (--dosya f | --metin "...") [--json]   elle duzenlenen metni taslak olarak kaydeder
  hikaye.py onayla <film> sinopsis --not "..." [--json]          yonetmen onayi (not zorunlu)
  hikaye.py kimlik-birlestir <film> [--yaz] [--json]  yinelenen TR+EN kimlikleri bul/birlestir (varsayilan salt okunur)
  hikaye.py sureklilik <film> [--yaz] [--kaynak otomatik] [--json]  brief+anlatim(+senaryo)dan karakter/mekan/nesne/saat onerisi
  hikaye.py sahneler <film> [--yeniden] [--json]                 onayli sinopsisten sahne listesi (baslik + ozet)
  hikaye.py senaryo <film> [--sahne N] [--not "..."] [--yeniden] [--json]   sahne ayrintisi: kayitli kimliklerle sinirli
  hikaye.py baglanti <film> [--json]                             kuralla baglanti denetimi (sahne, kayit, plan, ses)
  hikaye.py paketler [--json]                                    dramaturji paketlerini listeler (film, reklam-av, dikey-9-16, ai-seffaflik)
  hikaye.py denetle <film> [--paket a,b] [--ayar k=v] [--kaydet] [--json]   paket lint'i (yalniz uyari); --kaydet secimi senaryo.json'a yazar
  hikaye.py ice-aktar <film> [--yaz] [--yeniden] [--json]        mevcut plan + anlatim pik satirlarindan sahneler kurar
  hikaye.py anlatim-tur <film> [--tur fikir|sinopsis|plan_listesi|tam_senaryo] [--json]   anlatim girdi turunu algilar/kaydeder
  hikaye.py plan-ice-aktar <film> [--yaz] [--yeniden] [--json]   plan listesi anlatimindan LLM'siz plan + sahne kurar (varsayilan dry-run)
  hikaye.py plan-taslagi <film> [--yaz] [--json]                 plani olmayan sahneler icin plan iskeleti (onayli senaryo gerekir)
  hikaye.py ses-taslagi <film> [--yaz] [--cue-olarak-uygula]     sahne notlarindan ses plani + muzik cue taslagi (06_ses/)
  hikaye.py sfx-oner <film> [--yaz] [--json]                     ses notlarindan efekt/ortam istemleri -> 06_ses/sound.json
  hikaye.py olay-sfx <film> [--yaz] [--json]                     take goruntusunden olaylar -> olay tabanli efektler (not tabanli efektlerin yerine)
  hikaye.py kaydet <film> senaryo --dosya f.json                 duzenlenen sahneleri taslak olarak kaydeder
  hikaye.py onayla <film> senaryo --not "..."                    senaryo onayi
  hikaye.py durum <film> [--json]                                halkalarin durumu: yok | taslak | onayli | bayat
  hikaye.py sekanslar <film> [--json]                            perdeden tureyen kalici sekanslar (SEQ-I, SEQ-IIA, ...)
  hikaye.py sekans-oner <film> [--yaz] [--kaynak otomatik] [--json]   perdesiz senaryoya uc perde onerisi (kuralla; perde varsa dokunmaz)
  hikaye.py karakter-bagla <film> [--yaz] [--kaynak otomatik] [--json]  metinde gecen kayitli karakterleri sahnelere ve 4-gruplu kimlikleri planlara baglar
  hikaye.py plan-bagla <film> [--yaz] [--json]                   shotlist planlarini continuity.json kimliklerine (4 grup) baglar
  hikaye.py shard <film> <SEQ> [--json]                          tek sekansin baglam paketi: sahne, plan, kimlik, durum, onceki kapanis
  hikaye.py durumlar <film> [--json]                             uzak sureklilik: continuity.json 'durumlar' celiskileri
  hikaye.py tamam <film> [--json]                                film tamamlanma denetimi (secili take, tekrar, bosluk, hedef sure)

Dosyalar: 00_brief/anlatim.md (kaynak) -> 02_senaryo/sinopsis.md; durum ve ozetler 02_senaryo/hikaye.json.
Ust halka degisirse alttaki 'bayat' olur ve uzerine yazilmaz. Var olan sinopsis yalniz --yeniden ile ezilir
(eskisi sinopsis.md.bak olarak saklanir). Model kapaliysa hicbir dosyaya dokunulmaz.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _brief_temel  # noqa: E402
import _bulut_kullanim  # noqa: E402
import _dramaturji_yuvasi  # noqa: E402
import _girdi_turu  # noqa: E402
import _ortak  # noqa: E402
import _plan_bagla  # noqa: E402
import _plan_ice  # noqa: E402
import _prompt_saglayici  # noqa: E402
import _sahne_bagla  # noqa: E402
import _senaryo  # noqa: E402
import _uzun_metraj  # noqa: E402
import _yorumcu  # noqa: E402

SISTEM = """Sen bir film yapimcisinin yazi asistanisin. Yonetmenin anlatimindan Turkce bir SINOPSIS yaz.
Kurallar: yalniz anlatimda olanlardan yaz; yeni olay, karakter, yer ya da son uydurma. Anlatim spoiler icermiyorsa sen de icermeyen bir ozet yaz.
Uc perdeli akis (kurulum, catisma, doruk) tek bir metinde, 150 ile 300 kelime, duz paragraflar, baslik ve madde isareti yok.
Anlatimdaki ozel adlari aynen koru. Filmde tanimli ogeler verilirse (karakter, mekan, nesne) adlarini degistirme ve
birbirine karistirma: ayri adlar ayri seylerdir (ornegin iki ayri gemi ayri gemidir). Markdown, baslik ve kalin yazi kullanma.
Sadece sinopsis metnini dondur."""
SISTEM_TUREV = """

NOT: Anlatim zaten yapilandirilmis (sinopsis, plan listesi ya da senaryo). Yazdigin metin yalniz TURETILMIS KISA OZETTIR;
kaynak degildir, anlatimin yerine gecmez. Anlatimdaki cekim, sure ve ses ipuclarini yok sayma, ama ozet kisa kalsin."""
MAX_ANLATIM = 30000
DOGRUDAN_TURLER = ("plan_listesi", "tam_senaryo")
TUREV_TURLER = ("sinopsis", "plan_listesi", "tam_senaryo")


def bilinenler(film):
    """continuity.json'daki adlandirilmis ogeler: modelin birbirine karistirmamasi icin tam kisa sartname (en fazla 260 karakter)."""
    c = _ortak.json_oku(film / "continuity.json", {}) or {}
    etiket = {"characters": "Karakterler", "locations": "Mekanlar", "objects": "Nesneler", "time_of_day": "Saat"}
    satirlar = []
    for g, ad in etiket.items():
        parca = []
        for k, v in (c.get(g) or {}).items():
            tr = str((v or {}).get("tr") or "") if isinstance(v, dict) else ""
            tur = str((v or {}).get("tur") or "") if isinstance(v, dict) and g == "characters" else ""
            baslik = tr.split(":")[0].strip() if ":" in tr[:40] else k.replace("_", " ")
            ayrinti = tr.split(":", 1)[1].strip() if ":" in tr[:40] else (tr or _ortak.sureklilik_tarifi(v))
            tur_ek = f"[{tur}] " if tur else ""
            parca.append(f"{baslik} ({tur_ek}{ayrinti[:260]})" if ayrinti else baslik)
        if parca:
            satirlar.append(f"{ad}: " + "; ".join(parca))
    return "\n".join(satirlar)


def temizle(metin):
    """Modelin istemeden ekledigi markdown'i ayiklar; yalniz isaretli (# ya da ** **) baslik satirini atar."""
    satirlar = metin.strip().splitlines()
    ilk = satirlar[0].strip() if satirlar else ""
    if len(satirlar) > 2 and (ilk.startswith("#") or (ilk.startswith("**") and ilk.endswith("**"))) and not satirlar[1].strip():
        satirlar = satirlar[2:]
    return "\n".join(s.lstrip("#").strip() if s.lstrip().startswith("#") else s for s in satirlar).replace("**", "").strip()


def ozet(metin):
    return hashlib.sha1(metin.strip().encode("utf-8")).hexdigest()[:12]


def yollar(film):
    return film / "00_brief" / "anlatim.md", film / "02_senaryo" / "sinopsis.md", film / "02_senaryo" / "hikaye.json"


def _oku(p):
    return p.read_text(encoding="utf-8") if p.exists() else ""


def anlatim_tur_kaydi(film):
    """hikaye.json `anlatim_tur` kaydi (yoksa None: eski film, fikir yolu)."""
    k = (_ortak.json_oku(yollar(film)[2], {}) or {}).get("anlatim_tur")
    return k if isinstance(k, dict) and k.get("tur") in _girdi_turu.TURLER else None


def anlatim_tur_goster(film):
    """Kayitliysa kaydi, degilse anlatimi anlik algilar (yazmaz): {tur, otomatik, kanit}."""
    k = anlatim_tur_kaydi(film)
    if k:
        return {"tur": k["tur"], "otomatik": bool(k.get("otomatik")), "kanit": k.get("kanit") or {}}
    t = _girdi_turu.girdi_turu(_oku(yollar(film)[0]))
    return {"tur": t["tur"], "otomatik": True, "kanit": t["kanit"]}


def _dogrudan(kayit, anlatim):
    """Kayitli tur plan_listesi/tam_senaryo ve metinden plan satirlari cikiyorsa sinopsis sikistirmasi atlanir."""
    return bool(kayit) and kayit.get("tur") in DOGRUDAN_TURLER and bool(_plan_ice.satirlari_ayir(anlatim)[0])


def dogrudan_mi(film):
    return _dogrudan(anlatim_tur_kaydi(film), _oku(yollar(film)[0]))


def anlatim_tur_yaz(film, tur=None):
    """Anlatim turunu hikaye.json'a (kilit altinda) yazar; tur verilmezse algilar ve otomatik=True olur."""
    return _girdi_turu.kaydet(film, tur)


def _onay_normalize(onay):
    """Eski hikaye.json kayitlarinda 'kaynak' yoksa varsayilan 'yonetmen' olarak okunur."""
    if not isinstance(onay, dict):
        return onay
    return {**onay, "kaynak": onay.get("kaynak") or "yonetmen"}


def durum_hesapla(film):
    anlatim_p, sin_p, js_p = yollar(film)
    anlatim, sin = _oku(anlatim_p), _oku(sin_p)
    st = _ortak.json_oku(js_p, {}) or {}
    kayit = st.get("sinopsis") or {}
    if not sin.strip():
        d = "yok"
    elif kayit.get("ust_ozet") != ozet(anlatim):
        d = "bayat"
    elif kayit.get("metin_ozet") != ozet(sin):
        d = "taslak"  # elle ya da disaridan degisti: onay gecersiz
    else:
        d = kayit.get("durum", "taslak")
    tur_kaydi = st.get("anlatim_tur") if isinstance(st.get("anlatim_tur"), dict) else None
    dogrudan = _dogrudan(tur_kaydi, anlatim)
    sin_neden = str(kayit.get("neden") or "")
    if not sin_neden and dogrudan:
        sin_neden = f"Anlatım türü {tur_kaydi['tur']} olduğu için sinopsis sıkıştırması atlandı."
    return {"anlatim": {"var": bool(anlatim.strip()), "ozet": ozet(anlatim), "karakter": len(anlatim.strip())},
            "sinopsis": {"durum": f"atlandi ({tur_kaydi['tur']})" if dogrudan else d, "ham_durum": d,
                         "neden": sin_neden,
                         "turetilmis": bool(kayit.get("turetilmis")), "model": kayit.get("model", ""),
                         "zaman": kayit.get("zaman", ""), "onay": _onay_normalize(kayit.get("onay")), "karakter": len(sin.strip())},
            "senaryo": senaryo_durum(film, st, sin, anlatim if dogrudan else None),
            "anlatim_tur": anlatim_tur_goster(film), "anlatim_tur_kayitli": anlatim_tur_kaydi(film) is not None}


def _icerik_ozet(veri):
    # `planlar` ve `yeni_oneriler` asagi akistaki baglanti/oneri ust verisidir; senaryo metni degismedikce onayi dusurmez.
    sahneler = [{k: v for k, v in s.items() if k not in ("planlar", "yeni_oneriler")} for s in (veri.get("sahneler") or [])]
    return ozet(json.dumps(sahneler, ensure_ascii=False, sort_keys=True))


def _icerik_ozet_eski(veri, plansiz=False, planlarsiz=False):
    """Eski hikaye.json kayitlariyla geriye donuk uyum."""
    sahneler = veri.get("sahneler") or []
    if planlarsiz:
        sahneler = [{k: v for k, v in s.items() if k != "planlar"} for s in sahneler]
    elif plansiz:
        sahneler = [{**s, "planlar": []} for s in sahneler]
    return ozet(json.dumps(sahneler, ensure_ascii=False, sort_keys=True))


def _icerik_eslesir(kayit_ozet, veri):
    if not kayit_ozet:
        return False
    return kayit_ozet in (
        _icerik_ozet(veri),
        _icerik_ozet_eski(veri, planlarsiz=True),
        _icerik_ozet_eski(veri),
        _icerik_ozet_eski(veri, plansiz=True),
    )


def senaryo_durum(film, st, sin, ust_metin=None):
    """`ust_metin`: dogrudan yolda (plan listesi) sinopsisin yerine ust halka olan anlatim metni."""
    ust = sin if ust_metin is None else ust_metin
    veri = _senaryo.yukle(film)
    sahneler = veri.get("sahneler") or []
    kayit = st.get("senaryo") or {}
    if not sahneler:
        d = "yok"
    elif kayit.get("ust_ozet") and kayit["ust_ozet"] != ozet(ust):
        d = "bayat"
    elif not _icerik_eslesir(kayit.get("icerik_ozet"), veri):
        d = "taslak"
    else:
        d = kayit.get("durum", "taslak")
    return {"durum": d, "sahne": len(sahneler), "detayli": sum(1 for s in sahneler if s.get("detay")),
            "model": kayit.get("model") or veri.get("model") or "",
            "zaman": kayit.get("zaman", ""), "onay": _onay_normalize(kayit.get("onay")), "kaynak": kayit.get("kaynak", "uretim"),
            "uyarilar": _senaryo.senaryo_uyarilari(film, sahneler)}


def _varsayilan_senaryo_modeli(kaynak):
    if kaynak == "plan_listesi":
        return "plan_listesi"
    if kaynak == "shotlist":
        return "kural_tabanli"
    return str(_yorumcu.hikaye_modeli() or "kural_tabanli")


def _senaryo_kaynagi_sez(film, veri, onceki=None):
    onceki_k = str((onceki or {}).get("kaynak") or "").strip()
    if onceki_k and onceki_k != "uretim":
        return onceki_k
    sahneler = (veri or {}).get("sahneler") or []
    if sahneler and all(isinstance(s, dict) and s.get("kaynak") == "plan_listesi" for s in sahneler):
        return "plan_listesi"
    if sahneler and all(isinstance(s, dict) and s.get("kaynak") == "shotlist" for s in sahneler):
        return "shotlist"
    if dogrudan_mi(film):
        return "plan_listesi"
    return onceki_k or "uretim"


def _senaryo_durum_yaz(film, durum, model="", onay=None, ust="", kaynak="uretim"):
    _, sin_p, js_p = yollar(film)
    st = _ortak.json_oku(js_p, {}) or {}
    onceki = st.get("senaryo") or {}
    veri = _senaryo.yukle(film)
    etkin_kaynak = kaynak or _senaryo_kaynagi_sez(film, veri, onceki)
    if etkin_kaynak == "uretim":
        etkin_kaynak = _senaryo_kaynagi_sez(film, veri, onceki)
    etkin_model = str(model or onceki.get("model") or veri.get("model") or _varsayilan_senaryo_modeli(etkin_kaynak))
    if (veri.get("sahneler") or []) and not str(veri.get("model") or "").strip():
        _senaryo.kaydet(film, {**veri, "model": etkin_model})
    kayit = {"durum": durum, "ust_ozet": ust, "icerik_ozet": _icerik_ozet(veri), "model": etkin_model,
             "zaman": dt.datetime.now().isoformat(timespec="seconds"), "kaynak": etkin_kaynak}
    if onay:
        kayit["onay"] = onay
    _ortak.json_yaz(js_p, {**st, "senaryo": kayit})


def _sinopsis_atlandi_yaz(film, tur, ust_ozet=""):
    """Plan listesi / tam senaryo yolunda sinopsis.md yoksa hikaye.json icine acik atlandi kaydi yazar."""
    _, sin_p, js_p = yollar(film)
    if _oku(sin_p).strip():
        return
    st = _ortak.json_oku(js_p, {}) or {}
    mevcut = st.get("sinopsis") if isinstance(st.get("sinopsis"), dict) else {}
    neden = f"Anlatım türü {tur} olduğu için sinopsis sıkıştırması atlandı."
    if (mevcut.get("durum") == "atlandi" and mevcut.get("tur") == tur
            and mevcut.get("neden") == neden and mevcut.get("ust_ozet") == ust_ozet):
        return
    kayit = {
        "durum": "atlandi",
        "neden": neden,
        "tur": tur,
        "ust_ozet": ust_ozet,
        "zaman": dt.datetime.now().isoformat(timespec="seconds"),
    }
    _ortak.json_yaz(js_p, {**st, "sinopsis": kayit})


def _onayli_sinopsis(film):
    """Senaryo zinciri onayli sinopsisten baslar: (metin, ozet) doner, degilse hata.
    Plan listesi/tam senaryo (dogrudan yol): ust halka anlatimin kendisidir, sinopsis onayi aranmaz."""
    if dogrudan_mi(film):
        metin = _oku(yollar(film)[0])
        return metin, ozet(metin)
    d = durum_hesapla(film)["sinopsis"]["ham_durum"]
    if d != "onayli":
        _ortak.hata(f"once sinopsisi onaylayin (durum: {d})", 2)
    metin = _oku(yollar(film)[1])
    return metin, ozet(metin)


def _senaryo_yaz(film, veri):
    p = _senaryo.yol(film)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        shutil.copy2(p, p.with_name(p.name + ".bak"))
    veri = dict(veri)
    if (veri.get("sahneler") or []) and not str(veri.get("model") or "").strip():
        st = _ortak.json_oku(yollar(film)[2], {}) or {}
        onceki = st.get("senaryo") if isinstance(st.get("senaryo"), dict) else {}
        etkin_kaynak = _senaryo_kaynagi_sez(film, veri, onceki)
        veri["model"] = str(onceki.get("model") or _varsayilan_senaryo_modeli(etkin_kaynak))
    toplanan = _senaryo.yeni_oneri_topla(veri.get("sahneler") or [])
    gorulen = {(str(y.get("tur") or "").lower(), str(y.get("ad") or "").strip().lower()) for y in toplanan}
    for y in veri.get("yeni_oneriler") or []:
        if isinstance(y, dict) and y.get("kaynak") == "sureklilik_suzgec":
            k = (str(y.get("tur") or "").lower(), str(y.get("ad") or "").strip().lower())
            if k not in gorulen:
                gorulen.add(k)
                toplanan.append(y)
    veri["yeni_oneriler"] = toplanan
    _senaryo.kaydet(film, veri)


def _yaz_durum(film, sin_metin, durum, model="", onay=None, eski=None, turetilmis=None):
    anlatim_p, sin_p, js_p = yollar(film)
    st = _ortak.json_oku(js_p, {}) or {}
    kayit = {"durum": durum, "ust_ozet": ozet(_oku(anlatim_p)), "metin_ozet": ozet(sin_metin),
             "model": model or (eski or {}).get("model", ""), "zaman": dt.datetime.now().isoformat(timespec="seconds")}
    if turetilmis if turetilmis is not None else bool((eski or {}).get("turetilmis")):
        kayit["turetilmis"] = True     # kaynak degil: anlatimdan turetilmis kisa ozet
    if onay:
        kayit["onay"] = onay
    _ortak.json_yaz(js_p, {**st, "sinopsis": kayit})


def _sinopsis_yaz(film, metin):
    _, sin_p, _ = yollar(film)
    sin_p.parent.mkdir(parents=True, exist_ok=True)
    if sin_p.exists():
        shutil.copy2(sin_p, sin_p.with_name(sin_p.name + ".bak"))
    tmp = sin_p.with_name(f".{sin_p.name}.tmp.{os.getpid()}")
    tmp.write_text(metin.strip() + "\n", encoding="utf-8")
    os.replace(tmp, sin_p)


def uret(anlatim, gonder=None, bilinen="", tur="fikir"):
    """Anlatim -> sinopsis metni (hikaye modeli). Hata: _ortak.hata (cikis kodu 3: model kapali)."""
    if not anlatim.strip():
        _ortak.hata("anlatim bos: once filmi anlatin (00_brief/anlatim.md)", 2)
    govde = {"model": _yorumcu.hikaye_modeli(), "temperature": 0.3, "max_tokens": 900,
             "messages": [{"role": "system", "content": SISTEM + (SISTEM_TUREV if tur in TUREV_TURLER else "")},
                          {"role": "user", "content": anlatim.strip()[:MAX_ANLATIM]
                           + (f"\n\nFilmde tanimli ogeler (adlarini degistirme, birbirine karistirma):\n{bilinen}" if bilinen else "")}]}
    gonder = gonder or _yorumcu.hikaye_sohbet
    try:
        metin = gonder(govde)["choices"][0]["message"]["content"]
    except _prompt_saglayici.SaglayiciHatasi as exc:
        _ortak.hata(exc.mesaj, 3 if exc.kod == 503 else (2 if exc.kod == 2 else 4))
    except _yorumcu._mlx_istemci.MlxHatasi as exc:
        _ortak.hata(exc.mesaj, 3)
    except (urllib.error.URLError, OSError):
        _ortak.hata("yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir); hicbir dosyaya dokunulmadi", 3)
    except (KeyError, IndexError, TypeError):
        _ortak.hata("dil modelinin yaniti okunamadi; tekrar deneyin", 4)
    if not str(metin).strip():
        _ortak.hata("dil modeli bos sinopsis dondurdu; tekrar deneyin", 4)
    return temizle(str(metin)), govde["model"]


def _cikti(a, veri, satir):
    print(json.dumps(veri, ensure_ascii=False) if a.json else satir)


def k_sinopsis(a, gonder=None):
    film = _ortak.film_yolu(a.film)
    anlatim_p, sin_p, _ = yollar(film)
    d = durum_hesapla(film)["sinopsis"]["ham_durum"]
    if d != "yok" and not a.yeniden:
        _ortak.hata(f"sinopsis zaten var (durum: {d}); ezmek icin --yeniden (eskisi sinopsis.md.bak olur)", 2)
    tur = (anlatim_tur_kaydi(film) or {}).get("tur", "fikir")
    with _bulut_kullanim.film_baglami(film):
        metin, model = uret(_oku(anlatim_p), gonder, bilinenler(film), tur)
    _sinopsis_yaz(film, metin)
    _yaz_durum(film, metin, "taslak", model, turetilmis=tur in TUREV_TURLER)
    if gonder is None:
        _yorumcu.hikaye_bosalt()
    _cikti(a, durum_hesapla(film), f"sinopsis taslagi yazildi: {sin_p} ({len(metin)} karakter, model {model})")


def k_kaydet(a):
    film = _ortak.film_yolu(a.film)
    metin = Path(a.dosya).read_text(encoding="utf-8") if a.dosya else (a.metin or "")
    if not metin.strip():
        _ortak.hata("kaydedilecek metin bos", 2)
    _sinopsis_yaz(film, metin)
    _yaz_durum(film, metin.strip(), "taslak", eski=(_ortak.json_oku(yollar(film)[2], {}) or {}).get("sinopsis"))
    _cikti(a, durum_hesapla(film), "sinopsis taslak olarak kaydedildi (onay icin: hikaye.py onayla)")


def k_onayla(a):
    film = _ortak.film_yolu(a.film)
    d = durum_hesapla(film)["sinopsis"]["ham_durum"]
    if d == "yok":
        _ortak.hata("onaylanacak sinopsis yok", 2)
    if d == "bayat":
        _ortak.hata("sinopsis bayat: anlatim degisti; once sinopsisi yeniden yazin ya da kaydedin", 2)
    if not (a.not_ or "").strip():
        _ortak.hata("--not zorunlu: onay notunu kendi sozlerinizle yazin", 2)
    _, sin_p, js_p = yollar(film)
    eski = (_ortak.json_oku(js_p, {}) or {}).get("sinopsis")
    kaynak = getattr(a, "kaynak", "yonetmen") or "yonetmen"
    if kaynak not in ("yonetmen", "otomatik"):
        _ortak.hata(f"gecersiz onay kaynagi: {kaynak!r}", 2)
    _yaz_durum(film, _oku(sin_p), "onayli", eski=eski,
               onay={"not": a.not_.strip(), "zaman": dt.datetime.now().isoformat(timespec="seconds"), "kaynak": kaynak})
    _cikti(a, durum_hesapla(film), "sinopsis onaylandi")


def k_anlatim(a):
    film = _ortak.film_yolu(a.film)
    metin = Path(a.dosya).read_text(encoding="utf-8") if a.dosya else (a.metin or "")
    if not metin.strip():
        _ortak.hata("anlatim bos olamaz", 2)
    if len(metin) > MAX_ANLATIM:
        _ortak.hata(f"anlatim en fazla {MAX_ANLATIM} karakter olmali (simdi {len(metin)})", 2)
    p = yollar(film)[0]
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        shutil.copy2(p, p.with_name(p.name + ".bak"))
    tmp = p.with_name(f".{p.name}.tmp.{os.getpid()}")
    tmp.write_text(metin.strip() + "\n", encoding="utf-8")
    os.replace(tmp, p)
    onceki = anlatim_tur_kaydi(film)
    if not onceki or onceki.get("otomatik"):
        anlatim_tur_yaz(film)      # algila ve yenile; yonetmenin elle sectigi tur (otomatik=False) korunur
    _cikti(a, durum_hesapla(film), f"anlatim kaydedildi: {p} ({len(metin.strip())} karakter)")


def k_sahneler(a, gonder=None):
    film = _ortak.film_yolu(a.film)
    sin, ust = _onayli_sinopsis(film)
    if durum_hesapla(film)["senaryo"]["durum"] != "yok" and not a.yeniden:
        _ortak.hata("senaryo zaten var; ezmek icin --yeniden (eskisi senaryo.json.bak olur)", 2)
    with _bulut_kullanim.film_baglami(film):
        liste, model = _senaryo.sahne_listesi_uret(
            sin,
            _oku(yollar(film)[0]),
            bilinenler(film),
            gonder,
            olcek={"sure_sn": _senaryo.brief_hedef_sure(film), "plan_sayisi": _brief_temel.brief_plan_sayisi(film)},
        )
    sahneler = [{"id": f"s{i:02d}", "no": i, "baslik": x["baslik"].strip(), "ozet": str(x.get("ozet", "")).strip(), "detay": False,
                 "planlar": [], "yeni_oneriler": []} for i, x in enumerate(liste, 1)]
    _senaryo_yaz(film, {"sahneler": sahneler, "model": model or _varsayilan_senaryo_modeli("uretim")})
    _senaryo_durum_yaz(film, "taslak", model, ust=ust)
    _brief_temel.temel_kaynak_yaz(film)
    if gonder is None:
        _yorumcu.hikaye_bosalt()
    _cikti(a, durum_hesapla(film), f"{len(sahneler)} sahne listelendi: {_senaryo.yol(film)}")


def k_senaryo(a, gonder=None):
    film = _ortak.film_yolu(a.film)
    sin, ust = _onayli_sinopsis(film)
    veri = _senaryo.yukle(film)
    sahneler = veri.get("sahneler") or []
    if not sahneler:
        _ortak.hata("once sahne listesi: hikaye.py sahneler", 2)
    if a.sahne is not None and not any(s["no"] == a.sahne for s in sahneler):
        _ortak.hata(f"sahne yok: {a.sahne}", 2)
    gecis = getattr(a, "gecis", 2) or 2
    hedef = [
        s for s in sahneler
        if (s["no"] == a.sahne if a.sahne is not None
            else (a.yeniden or not s.get("detay") or (gecis == 2 and s.get("kimlik_kilitli") is False)))
    ]
    ids, cont = _senaryo.kimlikler(film)
    bilinen, anlatim = bilinenler(film), _oku(yollar(film)[0])
    model = ""
    if hedef and _senaryo.yol(film).exists():
        _senaryo.yedekle_v1(_senaryo.yol(film))
    pk_ek = _dramaturji_yuvasi.sahne_ek(veri)
    for s0 in hedef:
        s = {**s0, "dramaturji_ek": {**(s0.get("dramaturji_ek") or {}), **pk_ek}} if pk_ek else s0
        sahne = dict(s)
        if a.not_:
            sahne["ozet"] = f"{s.get('ozet', '')} (Yonetmen notu: {a.not_.strip()})"
        with _bulut_kullanim.film_baglami(film):
            detay, model = _senaryo.sahne_detay_uret(sahne, sahneler, sin, anlatim, ids, bilinen, gonder, gecis=gecis)
        i = sahneler.index(s0)
        # kayitli varlik yeni oneri olarak kalmasin, metinde gecen kayitli karakter baglansin (model atlasa da)
        sahneler[i] = _sahne_bagla.kimlikleri_coz({**_senaryo.birlestir(s, detay), "yeni_oneriler": detay["yeni_oneriler"]},
                                                  cont, gecis=gecis)
        _senaryo_yaz(film, {**veri, "schema_version": _senaryo.SCHEMA_VERSION, "son_gecis": gecis,
                            "model": model or veri.get("model") or _varsayilan_senaryo_modeli("uretim"),
                            "sahneler": sahneler})
        _senaryo_durum_yaz(film, "taslak", model, ust=ust)
    if not hedef:
        st_once = (_ortak.json_oku(yollar(film)[2], {}) or {}).get("senaryo") or {}
        etkin_kaynak = _senaryo_kaynagi_sez(film, veri, st_once)
        mevcut_model = model or veri.get("model") or st_once.get("model") or _varsayilan_senaryo_modeli(etkin_kaynak)
        _senaryo_yaz(film, {**veri, "model": mevcut_model, "sahneler": sahneler})
        _senaryo_durum_yaz(film, "taslak", mevcut_model, ust=ust, kaynak=etkin_kaynak)
    _brief_temel.temel_kaynak_yaz(film)
    if gonder is None:
        _yorumcu.hikaye_bosalt()
    _cikti(a, durum_hesapla(film), f"{len(hedef)} sahne yazildi (gecis {gecis})")


def _senaryo_duzelt(a, oneri, uygula, ozet_satir, ek=None):
    """Kuralla senaryo duzeltmesi: --yaz yoksa yalniz oneri. Pilot (--kaynak otomatik) onayli senaryoya yazmaz;
    yonetmen yazarsa icerik degisir ve onay yeniden gerekir (ajan onay yazmaz)."""
    film = _ortak.film_yolu(a.film)
    veri = _senaryo.yukle(film)
    ek = ek or {}
    sonuc = {"oneri": oneri, **ek, "yazildi": False}
    if a.yaz and (oneri or any(ek.values())):
        durum = durum_hesapla(film)["senaryo"]["durum"]
        if durum == "onayli" and getattr(a, "kaynak", "yonetmen") == "otomatik":
            sonuc["neden"] = "senaryo onayli: pilot onayli senaryoya yazmaz; yonetmen uygulayip yeniden onaylar"
        else:
            _senaryo.yedekle_v1(_senaryo.yol(film))
            _senaryo_yaz(film, {**veri, "sahneler": [uygula(s) for s in veri.get("sahneler") or []]})
            sonuc["yazildi"] = True
            if durum == "onayli":
                sonuc["uyari"] = "senaryo degisti: onayi Hikaye ekranindan yeniden verin"
    _cikti(a, sonuc, ozet_satir + (" (yazildi)" if sonuc["yazildi"] else f" ({sonuc.get('neden') or 'kaydetmek icin --yaz'})"))


def k_karakter_bagla(a):
    """Sahne metninde adi gecen kayitli karakterleri `karakterler`e ekler ve shotlist planlarini 4 grupta baglar."""
    film = _ortak.film_yolu(a.film)
    _, cont = _senaryo.kimlikler(film)
    veri = _senaryo.yukle(film)
    sahneler = veri.get("sahneler") or []
    karakterler = cont.get("characters") if isinstance(cont.get("characters"), dict) else {}
    oneri = _sahne_bagla.baglanmamis_karakterler(sahneler, cont)
    cozulen = {s["id"]: c for s in sahneler if isinstance(s, dict) and s.get("id")
               and (c := _sahne_bagla.cozulen_karakter_onerileri(s, karakterler, oneri.get(s["id"]) or []))}

    def uygula(s):
        # yalniz onizlemedeki karakterler eklenir ve onlara cozulen karakter onerileri dusulur; mekan/saat/nesne
        # onerilerine dokunulmaz. Onizleme = yazilan. Gecis bayragi degismez (kimlik_kilitli senaryo hattinindir).
        ek, dus = oneri.get(s.get("id")) or [], set(cozulen.get(s.get("id")) or [])
        if not ek and not dus:
            return s
        kalan = [y for y in s.get("yeni_oneriler") or []
                 if not (isinstance(y, dict) and y.get("tur") == "karakter" and y.get("ad") in dus)]
        return {**s, "karakterler": [*(s.get("karakterler") or []), *ek], "yeni_oneriler": kalan}

    plan_bag = _plan_bagla.planlari_bagla(film, yaz=bool(a.yaz))
    sonuc = {
        "oneri": oneri,
        "cozulen_oneri": cozulen,
        "yazildi": False,
        "plan_baglari": plan_bag["planlar"],
        "plan_guncellenen": plan_bag["guncellenen"],
        "eslesmeyen_planlar": plan_bag["eslesmeyen"],
        "bagsiz_planlar": plan_bag["bagsiz_planlar"],
        "plan_uyarilar": plan_bag["uyarilar"],
        "plan_yazildi": plan_bag["yazildi"],
    }
    if a.yaz and (oneri or cozulen):
        durum = durum_hesapla(film)["senaryo"]["durum"]
        if durum == "onayli" and getattr(a, "kaynak", "yonetmen") == "otomatik":
            sonuc["neden"] = "senaryo onayli: pilot onayli senaryoya yazmaz; yonetmen uygulayip yeniden onaylar"
        else:
            _senaryo.yedekle_v1(_senaryo.yol(film))
            _senaryo_yaz(film, {**veri, "sahneler": [uygula(s) for s in sahneler]})
            sonuc["yazildi"] = True
            if durum == "onayli":
                sonuc["uyari"] = "senaryo degisti: onayi Hikaye ekranindan yeniden verin"
    if plan_bag["yazildi"] and not sonuc.get("neden"):
        sonuc["yazildi"] = True
    plan_ek = f", {len(plan_bag['guncellenen'])} plan guncellendi" if plan_bag["guncellenen"] else ""
    ozet_satir = f"{len(oneri)} sahnede baglanmamis kayitli karakter{plan_ek}"
    _cikti(a, sonuc, ozet_satir + (" (yazildi)" if sonuc["yazildi"] else f" ({sonuc.get('neden') or 'kaydetmek icin --yaz'})"))


def k_plan_bagla(a):
    """03_previz/shotlist.json planlarini ve 02_senaryo/senaryo.json sahnelerini continuity.json kimliklerine (4 grup) baglar."""
    film = _ortak.film_yolu(a.film)
    kaynak = getattr(a, "kaynak", "yonetmen") or "yonetmen"
    r = _plan_bagla.planlari_bagla(film, yaz=bool(a.yaz), kaynak=kaynak if a.yaz else None)
    sr = _plan_bagla.sahneleri_bagla(film, yaz=bool(a.yaz), kaynak=kaynak, plan_baglari=r["planlar"])
    r = {
        **r,
        "sahne_baglari": sr["sahneler"],
        "sahne_guncellenen": sr["guncellenen"],
        "sahne_yazildi": sr["yazildi"],
        "uyarilar": [*r["uyarilar"], *(u for u in sr["uyarilar"] if u not in r["uyarilar"])],
    }
    satir = (
        f"{len(r['guncellenen'])}/{len(r['planlar'])} plan, {len(sr['guncellenen'])}/{len(sr['sahneler'])} sahne baglandi"
        + (" (yazildi)" if (r["yazildi"] or sr["yazildi"]) else " (kaydetmek icin --yaz)")
        + (f", {len(r['bagsiz_planlar'])} bagsiz plan" if r["bagsiz_planlar"] else "")
        + "".join(f"\nUYARI: {u}" for u in r["uyarilar"])
    )
    _cikti(a, r, satir)


def k_sekans_oner(a):
    """Hicbir sahnede perde yoksa uc perdeli sekans onerisi (kurulum, catisma, doruk); perde varsa dokunmaz."""
    film = _ortak.film_yolu(a.film)
    oneri = _sahne_bagla.perde_oner(_senaryo.yukle(film).get("sahneler") or [])
    _senaryo_duzelt(a, oneri, lambda s: {**s, "perde": oneri[s["id"]]} if s.get("id") in oneri else s,
                    f"{len(set(oneri.values()))} perdelik sekans onerisi" if oneri else "sekans zaten var ya da sahne yok")


def k_baglanti(a):
    film = _ortak.film_yolu(a.film)
    yaz = bool(getattr(a, "yaz", False))
    kaynak = getattr(a, "kaynak", "yonetmen") or "yonetmen"
    if yaz:
        plan_bag = _plan_bagla.planlari_bagla(film, yaz=True, kaynak=kaynak)
        sahne_bag = _plan_bagla.sahneleri_bagla(film, yaz=True, kaynak=kaynak, plan_baglari=plan_bag["planlar"])
    else:
        plan_bag = None
        sahne_bag = _plan_bagla.sahneleri_bagla(film, yaz=False, kaynak=kaynak)
    b = _senaryo.baglanti(film)
    b = {
        **b,
        "sahne_bag_onerileri": sahne_bag["sahneler"],
        "sahne_guncellenen": sahne_bag["guncellenen"],
        "yazildi": bool(yaz and (sahne_bag["yazildi"] or (plan_bag or {}).get("yazildi"))),
    }
    if plan_bag is not None:
        b["plan_guncellenen"] = plan_bag["guncellenen"]
    satir = (f"sahne {b['sayilar']['sahne']}, plan {b['sayilar']['plan']}, eksik kayit {len(b['eksik_kayit'])}, "
             f"sahnesiz plan {len(b['planlar_sahnesiz'])}")
    satir += "".join(f"\nUYARI: {u}" for u in b.get("senaryo_uyarilari") or [])
    _cikti(a, b, satir)


def _ayar_coz(ciftler):
    out = {}
    for c in ciftler or []:
        k, _, v = str(c).partition("=")
        if not k.strip() or not _:
            _ortak.hata(f"--ayar KEY=DEGER bekleniyor: {c}", 2)
        try:
            out[k.strip()] = json.loads(v)
        except ValueError:
            out[k.strip()] = v
    return out


def k_paketler(a):
    liste = _dramaturji_yuvasi.paketler()
    if a.json:
        print(json.dumps(liste, ensure_ascii=False))
        return
    for p in liste:
        print(f"{p['id']:14} [{p['tur']}] v{p['surum']}  {p['ad']}: {p['aciklama']}")


def k_denetle(a):
    """Paket lint'i: yalniz UYARI uretir (cikis kodu hep 0). --kaydet secimi senaryo.json'a yazar (onayi dusurmez)."""
    film = _ortak.film_yolu(a.film)
    veri = _senaryo.yukle(film)
    acik = [x.strip() for x in (a.paket or "").split(",") if x.strip()] or _dramaturji_yuvasi.secili(veri)
    istenen = acik or _dramaturji_yuvasi.secili(_brief_temel.etkin_veri(film, veri))   # Tur'den turetme yalniz okuma zamaninda
    bilinmeyen = [x for x in istenen if x not in _dramaturji_yuvasi.PAKETLER]
    if bilinmeyen:
        _ortak.hata(f"bilinmeyen paket: {', '.join(bilinmeyen)} (hikaye.py paketler)", 2)
    ayar = _ayar_coz(a.ayar)
    if a.kaydet and (acik or ayar):
        veri = {**veri, "dramaturji_paket": acik or veri.get("dramaturji_paket") or [],
                "dramaturji_ayar": {**(veri.get("dramaturji_ayar") or {}), **ayar}}
        _senaryo_yaz(film, veri)
    elif ayar:
        veri = {**veri, "dramaturji_ayar": {**(veri.get("dramaturji_ayar") or {}), **ayar}}
    uyari = _dramaturji_yuvasi.denetle(istenen, _brief_temel.etkin_veri(film, veri)) if istenen else []   # sosyal medya: format en-boydan turetilir
    _cikti(a, {"paketler": _dramaturji_yuvasi.coz(istenen), "uyarilar": uyari},
           "\n".join([f"paketler: {', '.join(_dramaturji_yuvasi.coz(istenen)) or '(secili yok)'}"] + [f"  UYARI {u}" for u in uyari]))


def k_ice_aktar(a):
    film = _ortak.film_yolu(a.film)
    sahneler = _senaryo.ice_aktar(film)
    if not sahneler:
        _ortak.hata("shotlist'te plan yok: ice aktarilacak bir sey yok", 2)
    if not a.yaz:
        _cikti(a, {"sahne": len(sahneler), "ornek": sahneler[:2], "yazildi": False}, f"{len(sahneler)} sahne kurulabilir (yazmak icin --yaz)")
        return
    if durum_hesapla(film)["senaryo"]["durum"] != "yok" and not a.yeniden:
        _ortak.hata("senaryo zaten var; ezmek icin --yeniden (eskisi senaryo.json.bak olur)", 2)
    _senaryo_yaz(film, {"sahneler": sahneler, "model": "kural_tabanli"})
    _senaryo_durum_yaz(film, "taslak", model="kural_tabanli", ust="", kaynak="shotlist")
    _cikti(a, durum_hesapla(film), f"{len(sahneler)} sahne ice aktarildi (kaynak: shotlist + anlatim pik satirlari)")


def k_anlatim_tur(a):
    """Anlatim girdi turunu algilar ve kaydeder; --tur ile yonetmen elle belirler (otomatik=False)."""
    film = _ortak.film_yolu(a.film)
    if not _oku(yollar(film)[0]).strip():
        _ortak.hata("anlatim yok: once filmi anlatin (00_brief/anlatim.md)", 2)
    if a.tur and a.tur not in _girdi_turu.TURLER:
        _ortak.hata(f"bilinmeyen anlatim turu: {a.tur!r} (gecerli: {', '.join(_girdi_turu.TURLER)})", 2)
    kayit = anlatim_tur_yaz(film, a.tur)
    k = kayit["kanit"]
    _cikti(a, {"anlatim_tur": kayit},
           f"anlatim turu: {kayit['tur']} ({'otomatik' if kayit['otomatik'] else 'yonetmen'}; {k['pik_satir']} plan satiri, "
           f"{k['slugline']} slugline, {k['kelime']} kelime)")


def k_plan_ice_aktar(a):
    """Plan listesi anlatimindan LLM'siz plan + sahne kurar. Varsayilan dry-run; onay yazmaz (sahneler taslak kalir)."""
    film = _ortak.film_yolu(a.film)
    anlatim = _oku(yollar(film)[0])
    if not anlatim.strip():
        _ortak.hata("anlatim yok: once filmi anlatin (00_brief/anlatim.md)", 2)
    h = _plan_ice.hazirla(film, anlatim, a.yeniden)
    if not h["satirlar"]:
        _ortak.hata("anlatimda plan satiri yok ('12. sc03_sh01 (Revize) · Baslik: aciklama' bicimi); plan listesi degil", 2)
    if h["engel"]:
        _ortak.hata(h["engel"], 5)
    if not a.yaz:
        _cikti(a, {"yazildi": False, "planlar": [p["id"] for p in h["yazilacak"]], "sahneler": len(h["satirlar"]) if h["sahne_yaz"] else 0,
                   "atlanan": h["atlanan"], "yedek": ""},
               f"[dry-run] {len(h['yazilacak'])} plan, {len(h['satirlar']) if h['sahne_yaz'] else 0} sahne yazilabilir, "
               f"{len(h['atlanan'])} atlanir (yazmak icin --yaz)")
        return
    anlatim_tur_once = anlatim_tur_kaydi(film)
    if not anlatim_tur_once:
        _girdi_turu.taze_zincirde_kaydet(film)    # F6 oncesi anlatim: taze zincirde turu otomatik kaydet (yonetmen turu ezilmez)
    sonuc = _plan_ice.uygula(film, anlatim, a.yeniden, state_guncelle=False)
    etkin_tur = (anlatim_tur_kaydi(film) or {}).get("tur") or "plan_listesi"
    if sonuc["sahneler"]:
        if not dogrudan_mi(film):
            anlatim_tur_yaz(film, "plan_listesi")   # acik komut: ust halka artik anlatimin kendisi (sinopsis sikistirmasi yok)
            etkin_tur = "plan_listesi"
        _senaryo_durum_yaz(film, "taslak", model="plan_listesi", ust=ozet(anlatim), kaynak="plan_listesi")
        _sinopsis_atlandi_yaz(film, etkin_tur, ust_ozet=ozet(anlatim))
        _brief_temel.temel_kaynak_yaz(film)
    else:
        mevcut_sen = _senaryo.yukle(film)
        if (mevcut_sen.get("sahneler") or []) and not str(mevcut_sen.get("model") or "").strip():
            _senaryo_yaz(film, {**mevcut_sen, "model": "plan_listesi"})
            _senaryo_durum_yaz(film, "taslak", model="plan_listesi", ust=ozet(anlatim), kaynak="plan_listesi")
        if dogrudan_mi(film):
            _sinopsis_atlandi_yaz(film, etkin_tur, ust_ozet=ozet(anlatim))
    yazildi = bool(sonuc["planlar"] or sonuc["sahneler"])
    if yazildi:
        import durum
        durum.guncelle(film)
    _cikti(a, {"yazildi": yazildi, "planlar": sonuc["planlar"], "sahneler": sonuc["sahneler"], "atlanan": sonuc["atlanan"],
               "yedek": sonuc["yedek"]},
           f"{len(sonuc['planlar'])} plan, {sonuc['sahneler']} sahne yazildi (taslak; onay yonetmenindir), {len(sonuc['atlanan'])} atlandi")


def k_kaydet_senaryo(a):
    film = _ortak.film_yolu(a.film)
    ham = json.loads(Path(a.dosya).read_text(encoding="utf-8")) if a.dosya else {}
    sahneler = ham.get("sahneler") if isinstance(ham, dict) else ham
    if not isinstance(sahneler, list) or not sahneler:
        _ortak.hata("kaydedilecek sahne listesi bos", 2)
    ids, _ = _senaryo.kimlikler(film)
    temiz = []
    for i, s in enumerate(sahneler, 1):
        t = {**_senaryo.temizle_sahne(s, ids), "id": s.get("id") or f"s{i:02d}", "no": i}
        for k in ("baslik", "ozet", "slugline", "olay", "perde", "sure_sn", "planlar", "detay", "kaynak"):
            if k in s:
                t[k] = s[k]
        t.setdefault("baslik", f"Sahne {i}")
        temiz.append(t)
    onceki = durum_hesapla(film)["senaryo"]
    mevcut_veri = _senaryo.yukle(film)
    etkin_kaynak = _senaryo_kaynagi_sez(film, {**mevcut_veri, "sahneler": temiz}, onceki)
    etkin_model = str(mevcut_veri.get("model") or onceki.get("model") or _varsayilan_senaryo_modeli(etkin_kaynak))
    _senaryo_yaz(film, {**mevcut_veri, "model": etkin_model, "sahneler": temiz})
    _senaryo_durum_yaz(film, "taslak", model=etkin_model,
                       ust=(_ortak.json_oku(yollar(film)[2], {}) or {}).get("senaryo", {}).get("ust_ozet", ""),
                       kaynak=etkin_kaynak)
    _cikti(a, durum_hesapla(film), f"{len(temiz)} sahne taslak olarak kaydedildi")


def k_onayla_senaryo(a):
    film = _ortak.film_yolu(a.film)
    d = durum_hesapla(film)["senaryo"]
    if d["durum"] == "yok":
        _ortak.hata("onaylanacak senaryo yok", 2)
    if d["durum"] == "bayat":
        _ortak.hata("senaryo bayat: sinopsis degisti; once sahneleri yeniden yazin ya da kaydedin", 2)
    if d["detayli"] < d["sahne"]:
        _ortak.hata(f"{d['sahne'] - d['detayli']} sahnenin ayrintisi yazilmadi (hikaye.py senaryo)", 2)
    if not (a.not_ or "").strip():
        _ortak.hata("--not zorunlu: onay notunu kendi sozlerinizle yazin", 2)
    ust = (_ortak.json_oku(yollar(film)[2], {}) or {}).get("senaryo", {}).get("ust_ozet", "")
    kaynak = getattr(a, "kaynak", "yonetmen") or "yonetmen"
    if kaynak not in ("yonetmen", "otomatik"):
        _ortak.hata(f"gecersiz onay kaynagi: {kaynak!r}", 2)
    _senaryo_durum_yaz(film, "onayli", ust=ust,
                       onay={"not": a.not_.strip(), "zaman": dt.datetime.now().isoformat(timespec="seconds"), "kaynak": kaynak},
                       kaynak=d["kaynak"])
    _cikti(a, durum_hesapla(film), "senaryo onaylandi")


def _alt_halkalari_bayatlat(film):
    """Senaryo onayi geri alindiginda alt halkalari (planlar, niyet, keyframe, storyboard, karar_a vb.) bayat isaretler."""
    import _kapi
    bayat = []
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    if sl.get("shots"):
        bayat.append("planlar")
    onay_p = _kapi.onay_yolu(film)
    if not onay_p.exists():
        return bayat
    veri = _kapi.onay_oku(film)
    onaylar = dict(veri.get("onaylar") or {})
    degisti = False
    neden = "Senaryo onayı geri alındı"
    bayat_ozet = "bayat:senaryo_onay_geri_al"
    for tekil in ("storyboard", "karar_a", "picture_lock"):
        k = onaylar.get(tekil)
        if isinstance(k, dict):
            onaylar[tekil] = {**k, "ozet": bayat_ozet, "bayat_neden": neden}
            bayat.append(tekil)
            degisti = True
    for grup in ("niyet", "keyframe", "tema"):
        g = onaylar.get(grup)
        if isinstance(g, dict) and g:
            yeni_g = {}
            for kid, k in g.items():
                if isinstance(k, dict):
                    yeni_g[kid] = {**k, "ozet": bayat_ozet, "bayat_neden": neden}
                else:
                    yeni_g[kid] = k
            onaylar[grup] = yeni_g
            bayat.append(grup)
            degisti = True
    if degisti:
        _ortak.json_yaz(onay_p, {**veri, "onaylar": onaylar})
    return bayat


def k_onay_geri_al_senaryo(a):
    """Senaryo onayini kaldirir (durum -> taslak), senaryo.json metnine DOKUNMAZ, alt halkalari bayat isaretler."""
    film = _ortak.film_yolu(a.film)
    _, _, js_p = yollar(film)
    st = _ortak.json_oku(js_p, {}) or {}
    sen_kayit = dict(st.get("senaryo") or {})
    d = durum_hesapla(film)["senaryo"]
    if d["durum"] != "onayli" and not sen_kayit.get("onay"):
        _ortak.hata("Senaryo zaten onaylı değil.", 5)
    bayat = _alt_halkalari_bayatlat(film)
    sen_kayit.pop("onay", None)
    sen_kayit["durum"] = "taslak"
    sen_kayit["zaman"] = dt.datetime.now().isoformat(timespec="seconds")
    sen_kayit["onay_geri_al"] = {
        "zaman": sen_kayit["zaman"],
        "not": (getattr(a, "not_", "") or "").strip(),
    }
    sen_kayit["alt_halkalar_bayat"] = bayat
    if not sen_kayit.get("model"):
        sen_kayit["model"] = _varsayilan_senaryo_modeli(sen_kayit.get("kaynak") or d.get("kaynak") or "uretim")
    _ortak.json_yaz(js_p, {**st, "senaryo": sen_kayit})
    _cikti(a, durum_hesapla(film), "senaryo onayi geri alindi (taslak; metin korundu, alt halkalar bayat)")


def _onayli_senaryo(film):
    d = durum_hesapla(film)["senaryo"]["durum"]
    if d != "onayli":
        _ortak.hata(f"once senaryoyu onaylayin (durum: {d}); yazmadan onizleme icin --yaz vermeyin", 2)


def k_plan_taslagi(a):
    film = _ortak.film_yolu(a.film)
    planlar = _senaryo.plan_taslagi(film)
    if a.yaz and planlar:
        _onayli_senaryo(film)
        _senaryo.plan_taslagi_yaz(film, planlar, state_guncelle=False)
        # Eski ozetle onaylanmis filmlerde `planlar` eklenince hikaye.json ozetini yeni bicime tazele.
        _, _, js_p = yollar(film)
        st = _ortak.json_oku(js_p, {}) or {}
        if (st.get("senaryo") or {}).get("durum") == "onayli":
            st["senaryo"] = {**st["senaryo"], "icerik_ozet": _icerik_ozet(_senaryo.yukle(film))}
            _ortak.json_yaz(js_p, st)
        import durum
        durum.guncelle(film)
    uyarilar = [
        f"{p['id']}: {u}"
        for p in planlar
        for u in ((p.get("niyet") or {}).get("uyarilar") or [])
    ]
    satir = f"{len(planlar)} plansiz sahne" + (" icin plan eklendi" if a.yaz and planlar else " (eklemek icin --yaz)")
    satir += "".join(f"\nUYARI: {u}" for u in uyarilar)
    _cikti(a, {"planlar": planlar, "yazildi": bool(a.yaz and planlar), "uyarilar": uyarilar}, satir)


def k_ses_taslagi(a):
    film = _ortak.film_yolu(a.film)
    t = _senaryo.ses_taslagi(film)
    if not t["sahneler"]:
        _ortak.hata("senaryoda sahne yok", 2)
    yazildi = uygulandi = False
    if a.yaz or a.cue_olarak_uygula:
        _onayli_senaryo(film)
        ses_dir = film / "06_ses"
        ses_dir.mkdir(parents=True, exist_ok=True)
        _ortak.json_yaz(ses_dir / "ses_taslagi.json", {k: t[k] for k in ("fps", "toplam_sn", "sahneler", "not")})
        _ortak.json_yaz(ses_dir / "cue_taslagi.json", {"fps": t["fps"], "not": t["not"], "cues": t["cues"]})
        yazildi = True
        if a.cue_olarak_uygula:
            cue = ses_dir / "cue_sheet.json"
            if cue.exists():
                _ortak.hata("cue_sheet.json zaten var; taslak ona dokunmaz (06_ses/cue_taslagi.json elle birlestirilir)", 2)
            if not t["cues"]:
                _ortak.hata("taslakta cue yok: sahnelerde muzik notu yazili degil", 2)
            _ortak.json_yaz(cue, {"fps": t["fps"], "cues": t["cues"]})
            uygulandi = True
    _cikti(a, {"sahne": len(t["sahneler"]), "cue": len(t["cues"]), "toplam_sn": t["toplam_sn"], "yazildi": yazildi, "uygulandi": uygulandi, "cues": t["cues"]},
           f"{len(t['sahneler'])} sahne, {len(t['cues'])} cue taslagi, {t['toplam_sn']} sn")


def k_durum(a):
    film = _ortak.film_yolu(a.film)
    s = durum_hesapla(film)
    satir = f"anlatim: {'var' if s['anlatim']['var'] else 'yok'} | sinopsis: {s['sinopsis']['durum']}"
    satir += "".join(f"\nUYARI: {u}" for u in (s.get("senaryo") or {}).get("uyarilar") or [])
    _cikti(a, s, satir)


def k_sureklilik(a, gonder=None):
    """Sureklilik onerisi; --yaz ile continuity.json'a eklenir (var olan kimlik ve kilit ezilmez)."""
    import _kimlik
    import _sureklilik
    film = _ortak.film_yolu(a.film)
    brief_p, anlatim_p = film / "00_brief" / "brief.md", yollar(film)[0]
    brief = brief_p.read_text(encoding="utf-8") if brief_p.exists() else ""
    anlatim = (anlatim_p.read_text(encoding="utf-8") if anlatim_p.exists() else "") + _sureklilik.senaryo_ozeti(film)
    shots = (_ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}).get("shots") or []
    try:
        kayitli = _kimlik.kayitli_ozet(_ortak.json_oku(film / "continuity.json", {}) or {})
        with _bulut_kullanim.film_baglami(film):
            sonuc = _sureklilik.oner(brief, shots, gonder=gonder, anlatim=anlatim, kayitli=kayitli)
    except _sureklilik.OneriHatasi as exc:
        _ortak.hata(exc.mesaj, 3 if exc.kod == 503 else (2 if exc.kod in (2, 422) else 4))
    finally:
        if gonder is None:
            _yorumcu.hikaye_bosalt()   # dil modeli bellekten cikar: sonraki adim gorsel uretimi (48 GB)
    eklenen, es = _sureklilik.yaz_ayrintili(film, sonuc["oneri"], kaynak=a.kaynak) if a.yaz else ([], [])
    plan_bag = None
    if a.yaz:
        if sonuc.get("yeni_oneriler"):
            _sureklilik.yeni_onerileri_kaydet(film, sonuc["yeni_oneriler"])
        plan_bag = _plan_bagla.planlari_bagla(
            film,
            yaz=True,
            plan_baglari_ipucu=sonuc["oneri"].get("plan_baglari"),
        )
        _plan_bagla.sahneleri_bagla(
            film,
            yaz=True,
            kaynak=a.kaynak,
            plan_baglari=plan_bag["planlar"],
        )
    sonuc["uyarilar"] = [
        *sonuc["uyarilar"],
        *(f"{i}: kayitli '{k}' ile ayni varlik, ayri kimlik eklenmedi" for _, i, k in es),
        *((plan_bag or {}).get("uyarilar") or []),
    ]
    sayi = {g: len(sonuc["oneri"].get(g) or {}) for g in _sureklilik.GRUPLAR}
    cikti_ek = {"plan_baglari_sonuc": plan_bag} if plan_bag is not None else {}
    _cikti(a, {**sonuc, **cikti_ek, "yazildi": bool(a.yaz), "eklenen": [f"{g}.{i}" for g, i in eklenen]},
           f"oneri: {sayi}" + (f"; continuity.json'a eklenen: {len(eklenen)}" if a.yaz else " (kaydetmek icin --yaz)")
           + "".join(f"\nUYARI: {u}" for u in sonuc["uyarilar"]))


def k_kimlik_birlestir(a):
    """Mevcut filmde yinelenen (TR+EN) kimlikleri listeler; --yaz ile tek kimlikte birlestirir (varsayilan salt okunur)."""
    import _kimlik
    film = _ortak.film_yolu(a.film)
    s = _kimlik.kimlik_birlestir(film, yaz=bool(a.yaz))
    satir = [f"{len(s['birlestirilecek'])} yinelenen kimlik" + (" birlestirildi" if s["yazildi"] else " (kaydetmek icin --yaz)")]
    satir += [f"  {b['grup']}: {b['silinen']} -> {b['kanonik']} ({b['neden']})" for b in s["birlestirilecek"]]
    satir += [f"  OLASI (elle bakin): {o['grup']}: {' ~ '.join(o['kimlikler'])} ({o['neden']})" for o in s["olasi"]]
    _cikti(a, s, "\n".join(satir))


def k_sfx_oner(a, gonder=None):
    """ses_taslagi.json efekt/ortam notlari -> Ingilizce SFX istemleri; --yaz ile sound.json (otomatik ogeler)."""
    import _ses_oner
    film = _ortak.film_yolu(a.film)
    taslak = _ortak.json_oku(film / "06_ses" / "ses_taslagi.json", {}) or {}
    oneriler = _ses_oner.oneriler(taslak)
    try:
        with _bulut_kullanim.film_baglami(film):
            istemler = _ses_oner.cevir([o["not_tr"] for o in oneriler], gonder=gonder)
    except RuntimeError as exc:
        _ortak.hata(str(exc), 3)
    finally:
        if gonder is None and oneriler:
            _yorumcu.bosalt()   # sonraki adim ses modeli (Stable Audio) bellege girecek
    items = _ses_oner.yaz(film, oneriler, istemler) if a.yaz else []
    eksik = sorted({o["not_tr"] for o in oneriler} - set(istemler))
    _cikti(a, {"oneriler": oneriler, "istemler": istemler, "yazildi": [i["id"] for i in items], "cevrilemeyen": eksik},
           f"{len(oneriler)} ses onerisi ({len(istemler)} istem)" + (f"; sound.json'a {len(items)} oge" if a.yaz else "")
           + (f"\nUYARI: cevrilemeyen not: {', '.join(eksik)}" if eksik else ""))


def k_olay_sfx(a, gonder=None):
    """Kurgudaki take'lerin goruntusunden olaylari cikarir; efektleri bu olaylardan uretir (not tabanli efektlerin yerine).
    Ortam sesi ve elle eklenenler korunur. Model hic yanit vermezse sound.json'a dokunulmaz."""
    import _olay
    film = _ortak.film_yolu(a.film)
    ed = _ortak.json_oku(film / "05_kurgu" / "edit.json", {}) or {}
    klipler = [k for k in ed.get("klipler") or [] if k.get("take")]
    if not klipler:
        _ortak.hata("05_kurgu/edit.json'da take yok; once dailies secimi ve kurgu hazirligi gerekir.", 3)
    hareket = _ortak.json_oku(film / "05_kurgu" / "hareket.json", {}) or {}
    with _bulut_kullanim.film_baglami(film):
        veri = _olay.olaylari_cikar(film, klipler, hareket, gonder=gonder)
    if gonder is None:
        try:
            import mlx_medya
            _yorumcu.bosalt(mlx_medya.model_sec("vision"))   # sonraki adim ses modeli (Stable Audio) bellege girecek
        except SystemExit:
            pass
    calisan = [t for t, v in veri.items() if "hata" not in v]
    if not calisan:
        _ortak.hata("Olay cikarilamadi (hareket analizi eksik ya da goru modeli/MLX-Serve kapali): " + "; ".join(
            f"{v['shot']}: {v['hata']}" for v in veri.values())[:300], 3)
    _ortak.json_yaz(film / "05_kurgu" / "olaylar.json", veri)
    yeni = _olay.efekt_ogeleri(veri)
    plan_yol = film / "06_ses" / "sound.json"
    plan = _ortak.json_oku(plan_yol, {"items": []}) or {"items": []}
    gidecek = [i for i in plan.get("items") or [] if i.get("kaynak") == "olay" or (i.get("kaynak") == "otomatik" and i.get("rol") == "effects")]
    if not yeni:
        # Goruntuden hic olay cikmadiysa (sade kamera planlari) not tabanli efektler olay efektlerinin YERINE gecmez: korunur.
        gidecek = [i for i in gidecek if i.get("kaynak") == "olay"]
    kalan = [i for i in plan.get("items") or [] if i not in gidecek]
    if a.yaz:
        for i in gidecek:
            if i.get("out"):
                (film / i["out"]).unlink(missing_ok=True)
        plan_yol.parent.mkdir(parents=True, exist_ok=True)
        _ortak.json_yaz(plan_yol, {**plan, "items": kalan + yeni})
    olay_sayisi = sum(len(v["olaylar"]) for v in veri.values())
    _cikti(a, {"olaylar": veri, "yazildi": [i["id"] for i in yeni] if a.yaz else [], "silinen": [i["id"] for i in gidecek] if a.yaz else []},
           f"{olay_sayisi} olay ({len(calisan)}/{len(veri)} take cozuldu)" + (f"; sound.json: {len(gidecek)} efekt degisti, {len(yeni)} olay efekti" if a.yaz else ""))


def k_oneri_yoksay(a):
    """Kayitsiz bir oneriyi kayda almadan gecer (K25/K27): baglanti denetimi onu bir daha eksik saymaz."""
    film = _ortak.film_yolu(a.film)
    liste = _senaryo.oneri_yok_say(film, a.ad, a.tur)
    _cikti(a, {"yok_sayilan": liste}, f"yok sayildi: {a.ad} ({len(liste)} oneri yok sayiliyor)")


def k_oneri_terfi(a):
    """Senaryodaki yeni_oneriler ve kayitsiz serbest_beyan ogelerini continuity.json'a terfi ettirir."""
    import _sureklilik
    film = _ortak.film_yolu(a.film)
    tumu = bool(getattr(a, "tumu", False))
    adlar = None if (tumu or not getattr(a, "id", None)) else list(a.id)
    kaynak = getattr(a, "kaynak", "senaryo_terfi") or "senaryo_terfi"
    sonuc = _sureklilik.onerileri_terfi_et(
        film, adlar=adlar, yaz=bool(getattr(a, "yaz", False)), kaynak=kaynak, tumu=tumu,
    )
    _cikti(
        a,
        sonuc,
        f"{len(sonuc['eklenen'])} oge terfi"
        + (" edildi" if sonuc.get("yazildi") else " adayi (kaydetmek icin --yaz)")
        + (f", {len(sonuc['atlanan'])} atlandi" if sonuc.get("atlanan") else ""),
    )


def k_lining(a):
    """Script Lining & Coverage Map uretir (_lining.lining_hesapla / lining_yaz)."""
    import _lining
    film = _ortak.film_yolu(a.film)
    yaz = bool(getattr(a, "yaz", False))
    if yaz:
        _, sonuc = _lining.lining_yaz(film)
    else:
        sonuc = _lining.lining_hesapla(film)
    sahneler = (sonuc or {}).get("sahneler") or []
    eksik = sum(int(s.get("eksik_beat_sayisi") or 0) for s in sahneler if isinstance(s, dict))
    _cikti(a, sonuc, f"{len(sahneler)} sahne coverage map ({eksik} eksik beat)" + (" yazildi" if yaz else ""))


def k_geri_al(a):
    """senaryo.json.v1.bak veya continuity.json.v1.bak yedegini geri yukler."""
    film = _ortak.film_yolu(a.film)
    try:
        sonuc = _senaryo.geri_al(film, hedef=a.hedef)
    except (FileNotFoundError, ValueError) as exc:
        _ortak.hata(str(exc), 2)
    _cikti(a, sonuc, f"{a.hedef} geri yuklendi: {sonuc['dosya']} <- {sonuc['yedek']}")


def _bas(veri, json_mu, satirlar):
    if json_mu:
        print(json.dumps(veri, ensure_ascii=False))  # tek satir: GUI son satiri JSON olarak okur
        return
    for satir in satirlar:
        print(satir)


def k_sekanslar(a):
    seq = _uzun_metraj.sekanslar(_ortak.film_yolu(a.film))
    _bas(seq, a.json, [f"{s['id']}: perde {s['perde'] or '-'} | {len(s['sahneler'])} sahne, {len(s['planlar'])} plan, "
                       f"{s['sure_s']:g} sn" for s in seq] or ["Sahne yok (02_senaryo/senaryo.json)."])


def k_shard(a):
    try:
        paket = _uzun_metraj.shard(_ortak.film_yolu(a.film), a.sekans)
    except KeyError as exc:
        _ortak.hata(str(exc.args[0]), 2)
    onceki = paket["onceki_kapanis"]
    _bas(paket, a.json, [
        f"{paket['sekans']['id']}: {len(paket['sahneler'])} sahne, {len(paket['planlar'])} plan",
        "Kimlikler: " + "; ".join(f"{g}: {', '.join(v)}" for g, v in paket["kimlikler"].items() if v),
        f"Gecerli durum: {len(paket['durumlar'])}",
        f"Onceki kapanis: {onceki['sekans']} / {onceki['son_sahne']} / {onceki['son_plan']}" if onceki else "Ilk sekans.",
    ])


def k_durumlar(a):
    r = _uzun_metraj.uzak_sureklilik(_ortak.film_yolu(a.film))
    _bas(r, a.json, [f"{r['durum_sayisi']} kalici durum."] + [f"CELISKI: {c}" for c in r["celiskiler"]]
         + [f"UYARI: {u}" for u in r["uyarilar"]])


def k_tamam(a):
    r = _uzun_metraj.tamamlanma(_ortak.film_yolu(a.film))
    _bas(r, a.json, [f"Tamamlanma: {r['durum']}"] + [f"- {m['ad']}: {m['durum']} ({m['detay']})" for m in r["maddeler"]])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("anlatim"); p.add_argument("film"); p.add_argument("--dosya"); p.add_argument("--metin"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("sinopsis"); p.add_argument("film"); p.add_argument("--yeniden", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("sahneler"); p.add_argument("film"); p.add_argument("--yeniden", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("senaryo"); p.add_argument("film"); p.add_argument("--sahne", type=int); p.add_argument("--not", dest="not_", default="")
    p.add_argument("--gecis", type=int, choices=[1, 2], default=2)
    p.add_argument("--yeniden", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("oneri-terfi"); p.add_argument("film"); p.add_argument("--tumu", action="store_true")
    p.add_argument("--id", action="append", default=[]); p.add_argument("--kaynak", choices=["senaryo_terfi", "yonetmen", "otomatik"], default="senaryo_terfi")
    p.add_argument("--yaz", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("oneri-yoksay"); p.add_argument("film"); p.add_argument("ad")
    p.add_argument("--tur", choices=sorted(_senaryo.TUR_KIMLIK_GRUBU)); p.add_argument("--json", action="store_true")
    p = alt.add_parser("lining"); p.add_argument("film"); p.add_argument("--yaz", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("geri-al"); p.add_argument("film"); p.add_argument("--hedef", choices=["senaryo", "continuity"], required=True)
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("plan-taslagi"); p.add_argument("film"); p.add_argument("--yaz", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("ses-taslagi"); p.add_argument("film"); p.add_argument("--yaz", action="store_true"); p.add_argument("--json", action="store_true")
    p.add_argument("--cue-olarak-uygula", dest="cue_olarak_uygula", action="store_true")
    p = alt.add_parser("baglanti"); p.add_argument("film"); p.add_argument("--yaz", action="store_true")
    p.add_argument("--kaynak", choices=["yonetmen", "otomatik"], default="yonetmen"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("paketler"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("denetle"); p.add_argument("film"); p.add_argument("--paket", default="")
    p.add_argument("--ayar", action="append", default=[]); p.add_argument("--kaydet", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("olay-sfx"); p.add_argument("film"); p.add_argument("--yaz", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("sfx-oner"); p.add_argument("film"); p.add_argument("--yaz", action="store_true")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("sureklilik"); p.add_argument("film"); p.add_argument("--yaz", action="store_true")
    p.add_argument("--kaynak", choices=["yonetmen", "otomatik"], default="yonetmen"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("kimlik-birlestir"); p.add_argument("film"); p.add_argument("--yaz", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("ice-aktar"); p.add_argument("film"); p.add_argument("--yaz", action="store_true"); p.add_argument("--yeniden", action="store_true")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("anlatim-tur"); p.add_argument("film"); p.add_argument("--tur"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("plan-ice-aktar"); p.add_argument("film"); p.add_argument("--yaz", action="store_true")
    p.add_argument("--yeniden", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("kaydet"); p.add_argument("film"); p.add_argument("halka", choices=["sinopsis", "senaryo"])
    p.add_argument("--dosya"); p.add_argument("--metin"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("onayla"); p.add_argument("film"); p.add_argument("halka", choices=["sinopsis", "senaryo"])
    p.add_argument("--not", dest="not_", default="")
    p.add_argument("--kaynak", choices=["yonetmen", "otomatik"], default="yonetmen")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("onay-geri-al"); p.add_argument("film"); p.add_argument("halka", choices=["senaryo"])
    p.add_argument("--not", dest="not_", default="")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("durum"); p.add_argument("film"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("sekanslar"); p.add_argument("film"); p.add_argument("--json", action="store_true")
    for ad in ("sekans-oner", "karakter-bagla"):
        p = alt.add_parser(ad); p.add_argument("film"); p.add_argument("--yaz", action="store_true")
        p.add_argument("--kaynak", choices=["yonetmen", "otomatik"], default="yonetmen"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("plan-bagla"); p.add_argument("film"); p.add_argument("--yaz", action="store_true")
    p.add_argument("--kaynak", choices=["yonetmen", "otomatik"], default="yonetmen"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("shard"); p.add_argument("film"); p.add_argument("sekans"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("durumlar"); p.add_argument("film"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("tamam"); p.add_argument("film"); p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    film_arg = getattr(a, "film", None)
    with _bulut_kullanim.film_baglami(_ortak.film_yolu(film_arg) if film_arg else None):
        if a.komut == "kaydet" and a.halka == "senaryo":
            return k_kaydet_senaryo(a)
        if a.komut == "onayla" and a.halka == "senaryo":
            return k_onayla_senaryo(a)
        if a.komut == "onay-geri-al" and a.halka == "senaryo":
            return k_onay_geri_al_senaryo(a)
        {"sekanslar": k_sekanslar, "sekans-oner": k_sekans_oner, "karakter-bagla": k_karakter_bagla, "plan-bagla": k_plan_bagla, "shard": k_shard, "durumlar": k_durumlar, "tamam": k_tamam,
         "anlatim": k_anlatim, "sinopsis": k_sinopsis, "kaydet": k_kaydet, "onayla": k_onayla, "durum": k_durum, "sahneler": k_sahneler, "senaryo": k_senaryo,
         "oneri-terfi": k_oneri_terfi, "oneri-yoksay": k_oneri_yoksay, "lining": k_lining, "geri-al": k_geri_al,
         "baglanti": k_baglanti, "paketler": k_paketler, "denetle": k_denetle, "sureklilik": k_sureklilik, "kimlik-birlestir": k_kimlik_birlestir, "sfx-oner": k_sfx_oner, "olay-sfx": k_olay_sfx, "ice-aktar": k_ice_aktar, "anlatim-tur": k_anlatim_tur,
         "plan-ice-aktar": k_plan_ice_aktar, "plan-taslagi": k_plan_taslagi, "ses-taslagi": k_ses_taslagi}[a.komut](a)


if __name__ == "__main__":
    main()
