"""Kelime senkronlu altyazi cekirdegi (saf islevler; ses ya da model cagirmaz).

Senaryo metni esastir: ekrana yazilan kelimeler senaryodan gelir, konusma tanima (mlx-whisper kelime zaman damgasi)
yalniz her kelimenin NE ZAMAN soylendigini verir. Tanima bir kelimeyi yanlis duyarsa yazim bozulmaz, zamani alinir.

  kelime_listesi(whisper_json)        -> [{"k", "bas", "son"}]
  sessizlige_yasla(kelimeler, sessizlikler) -> kelime baslarini konusmanin gercek basina ceker
  hizala(metin, tanilan, sure)        -> senaryo kelimeleri + zaman
  cue_kur(kelimeler)                  -> [{"bas", "son", "satirlar", "kelimeler"}]
  srt_metni(cues) / ass_olaylari(cues) / ass_yaz(cues, yol, genislik, yukseklik)
"""
from __future__ import annotations

import difflib
import re
import textwrap
import unicodedata
from pathlib import Path
from typing import Any

MAX_KARAKTER = 42          # satir basina (yayin altyazi standardi)
MAX_SATIR = 2
DURAKSAMA_SN = 0.6         # bundan uzun sessizlik yeni altyazi baslatir
MIN_SURE_SN = 1.0          # en kisa replik bile bu kadar ekranda kalir
ARA_SN = 0.04              # iki altyazi arasinda birakilan bosluk (24 fps'te bir kare)
CUMLE_SONU = (".", "!", "?", "…")
OKUMA_SINIRI = 17          # karakter/sn

Kelime = dict[str, Any]
Cue = dict[str, Any]


def _yalin(kelime: str) -> str:
    """Eslestirme anahtari: kucuk harf, aksansiz, noktalamasiz ("İstanbul." == "istanbul")."""
    ayrik = unicodedata.normalize("NFKD", kelime.replace("ı", "i").replace("İ", "i").lower())
    return "".join(c for c in ayrik if c.isalnum())


def kelime_listesi(whisper_json: dict[str, Any]) -> list[Kelime]:
    """mlx-whisper JSON'undaki bolumlerin kelimelerini tek siraya dizer (bos kelimeler atilir)."""
    cikti = []
    for bolum in whisper_json.get("segments") or []:
        for w in bolum.get("words") or []:
            k = str(w.get("word", "")).strip()
            if k:
                cikti.append({"k": k, "bas": float(w["start"]), "son": float(w["end"])})
    return cikti


def sessizlik_araliklari(ffmpeg_cikti: str, sure: float) -> list[tuple[float, float]]:
    """ffmpeg `silencedetect` gunlugunden [(bas, son)] cikarir; kapanmamis son sessizlik dosya sonuna kadar surer."""
    araliklar: list[tuple[float, float]] = []
    acik: float | None = None
    for m in re.finditer(r"silence_(start|end): (-?[0-9.]+)", ffmpeg_cikti):
        deger = max(0.0, float(m.group(2)))
        if m.group(1) == "start":
            acik = deger
        elif acik is not None:
            araliklar.append((acik, deger))
            acik = None
    if acik is not None and sure > acik:
        araliklar.append((acik, float(sure)))
    return araliklar


def sessizlige_yasla(kelimeler: list[Kelime], sessizlikler: list[tuple[float, float]],
                     min_kalan: float = 0.05) -> list[Kelime]:
    """Tanima, duraksamadan sonraki kelimenin basini sessizligin icine koyar (altyazi erken belirir). Basi bir
    sessizligin icinde kalan kelimeyi o sessizligin bittigi ana (konusmanin gercek basina) ceker."""
    cikti = []
    for k in kelimeler:
        yeni = k
        for bas, son in sessizlikler:
            if bas <= k["bas"] < son and k["son"] - son >= min_kalan:
                yeni = {**k, "bas": son}
                break
        cikti.append(yeni)
    return cikti


def _dagit(kelimeler: list[str], bas: float, son: float) -> list[Kelime]:
    """Bir zaman araligini kelimelere harf sayisiyla orantili boler (uzun kelime daha uzun surer)."""
    agirlik = [max(1, len(_yalin(k))) for k in kelimeler]
    toplam = float(sum(agirlik))
    cikti, t = [], bas
    for k, a in zip(kelimeler, agirlik):
        bitis = t + (son - bas) * a / toplam
        cikti.append({"k": k, "bas": round(t, 3), "son": round(bitis, 3)})
        t = bitis
    if cikti:
        cikti[-1]["son"] = round(son, 3)
    return cikti


def _bosluklari_doldur(kelimeler: list[Kelime | None], metin: list[str], sure: float) -> list[Kelime]:
    """Zamani bulunamayan (None) kelimeleri, onceki kelimenin sonu ile sonrakinin basi arasina yerlestirir."""
    cikti: list[Kelime] = []
    i = 0
    while i < len(kelimeler):
        if kelimeler[i] is not None:
            cikti.append(kelimeler[i])
            i += 1
            continue
        j = i
        while j < len(kelimeler) and kelimeler[j] is None:
            j += 1
        bas = cikti[-1]["son"] if cikti else 0.0
        son = kelimeler[j]["bas"] if j < len(kelimeler) else max(bas, sure)
        cikti.extend(_dagit(metin[i:j], bas, max(bas, son)))
        i = j
    return cikti


def hizala(metin: str, tanilan: list[Kelime], sure: float) -> list[Kelime]:
    """Senaryo kelimelerine zaman verir. `tanilan` bossa (ses yok / tanima basarisiz) sureye orantili dagitir."""
    sozcukler = metin.split()
    if not sozcukler:
        return []
    if not tanilan:
        return _dagit(sozcukler, 0.0, float(sure))
    eslesen: list[Kelime | None] = [None] * len(sozcukler)
    karsilastir = difflib.SequenceMatcher(a=[_yalin(k) for k in sozcukler], b=[_yalin(t["k"]) for t in tanilan],
                                          autojunk=False)
    for islem, i1, i2, j1, j2 in karsilastir.get_opcodes():
        if islem == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                eslesen[i] = {"k": sozcukler[i], "bas": tanilan[j]["bas"], "son": tanilan[j]["son"]}
        elif islem == "replace":                    # yanlis duyulan kelimeler: ayni konumun zaman araligi paylasilir
            for i, k in zip(range(i1, i2), _dagit(sozcukler[i1:i2], tanilan[j1]["bas"], tanilan[j2 - 1]["son"])):
                eslesen[i] = k
    dolu = _bosluklari_doldur(eslesen, sozcukler, float(sure))
    return _sinirla(dolu, float(sure))


def _sinirla(kelimeler: list[Kelime], sure: float) -> list[Kelime]:
    """Zamanlari sirali ve [0, sure] icinde tutar (tanima sureyi biraz asabilir ya da ust uste binebilir)."""
    cikti, onceki = [], 0.0
    for k in kelimeler:
        bas = min(max(float(k["bas"]), onceki), sure) if sure > 0 else max(float(k["bas"]), onceki)
        son = max(bas, min(float(k["son"]), sure) if sure > 0 else float(k["son"]))
        cikti.append({**k, "bas": bas, "son": son})
        onceki = bas
    return cikti


def _satirlar(kelimeler: list[Kelime], max_kar: int) -> list[str]:
    return textwrap.wrap(" ".join(k["k"] for k in kelimeler), max_kar, break_long_words=False, break_on_hyphens=False)


def _yeni_cue_gerek(simdiki: list[Kelime], sonraki: Kelime, max_kar: int, max_satir: int, duraksama: float) -> bool:
    if sonraki.get("yeni"):
        return True
    if sonraki["bas"] - simdiki[-1]["son"] > duraksama:
        return True
    metin = " ".join(k["k"] for k in simdiki)
    if simdiki[-1]["k"].endswith(CUMLE_SONU) and len(metin) >= max_kar // 2:
        return True
    return len(_satirlar([*simdiki, sonraki], max_kar)) > max_satir


def cue_kur(kelimeler: list[Kelime], max_kar: int = MAX_KARAKTER, max_satir: int = MAX_SATIR,
            duraksama: float = DURAKSAMA_SN, min_sure: float = MIN_SURE_SN) -> list[Cue]:
    """Kelimeleri altyazi bloklarina toplar: en fazla `max_satir` satir, satir basina `max_kar` karakter.
    Uzun duraksamada, cumle sonunda ve `yeni: True` isaretli kelimede (baska bir replik) yeni blok baslar."""
    gruplar: list[list[Kelime]] = []
    for k in kelimeler:
        if gruplar and not _yeni_cue_gerek(gruplar[-1], k, max_kar, max_satir, duraksama):
            gruplar[-1] = [*gruplar[-1], k]
        else:
            gruplar.append([k])
    cues = []
    for n, grup in enumerate(gruplar):
        bas = grup[0]["bas"]
        son = max(grup[-1]["son"], bas + min_sure)
        if n + 1 < len(gruplar):
            son = min(son, gruplar[n + 1][0]["bas"] - ARA_SN)
        cues.append({"bas": round(bas, 3), "son": round(max(son, bas + ARA_SN), 3),
                     "satirlar": _satirlar(grup, max_kar), "kelimeler": grup})
    return cues


def srt_zaman(sn: float) -> str:
    ms = int(round(sn * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def srt_metni(cues: list[Cue]) -> str:
    bloklar = [f"{n}\n{srt_zaman(c['bas'])} --> {srt_zaman(c['son'])}\n" + "\n".join(c["satirlar"])
               for n, c in enumerate(cues, 1)]
    return "\n\n".join(bloklar) + "\n" if bloklar else ""


def hizli_cuelar(cues: list[Cue], sinir: int = OKUMA_SINIRI) -> list[tuple[int, int]]:
    """Okuma hizi siniri asan bloklar: [(sira, karakter/sn)]."""
    cikti = []
    for n, c in enumerate(cues, 1):
        cps = len(" ".join(c["satirlar"])) / max(c["son"] - c["bas"], 0.1)
        if cps > sinir:
            cikti.append((n, int(round(cps))))
    return cikti


def _ass_kelime(kelime: str) -> str:
    return kelime.replace("{", "(").replace("}", ")")      # suslu parantez ASS'te etiket acar


def ass_olaylari(cues: list[Cue]) -> list[tuple[int, int, str]]:
    r"""Her blok icin (bas_ms, son_ms, metin). Metinde her kelime `{\k<santisaniye>}` ile vurgulanir; sure, bir
    sonraki kelimenin basina kadardir (aradaki nefes onceki kelimede kalir). Satir kirimi `\N`."""
    olaylar = []
    for c in cues:
        kel = c["kelimeler"]
        satir_sonlari, toplam = set(), 0
        for s in c["satirlar"][:-1]:
            toplam += len(s.split())
            satir_sonlari.add(toplam - 1)
        parcalar = []
        for i, k in enumerate(kel):
            bitis = kel[i + 1]["bas"] if i + 1 < len(kel) else k["son"]
            cs = max(1, int(round((bitis - k["bas"]) * 100)))
            ayrac = "" if i == len(kel) - 1 else ("\\N" if i in satir_sonlari else " ")
            parcalar.append(f"{{\\k{cs}}}{_ass_kelime(k['k'])}{ayrac}")
        olaylar.append((int(round(c["bas"] * 1000)), int(round(c["son"] * 1000)), "".join(parcalar)))
    return olaylar


def ass_yaz(cues: list[Cue], yol: str | Path, genislik: int = 1920, yukseklik: int = 1080) -> None:
    """Kelime vurgulu .ass yan dosyasi (DaVinci Resolve / YouTube / libass oynaticilar). pysubs2 (MIT) gerekir."""
    import pysubs2

    dosya = pysubs2.SSAFile()
    dosya.info["PlayResX"] = str(int(genislik))
    dosya.info["PlayResY"] = str(int(yukseklik))
    dosya.info["WrapStyle"] = "2"                           # satir kirimlari yalniz bizim \N'lerimizde
    stil = pysubs2.SSAStyle(fontname="Helvetica Neue", fontsize=round(yukseklik * 0.05), bold=True, outline=2.0,
                            shadow=0.0, alignment=pysubs2.Alignment.BOTTOM_CENTER, marginv=round(yukseklik * 0.06),
                            primarycolor=pysubs2.Color(255, 255, 255), secondarycolor=pysubs2.Color(150, 150, 150),
                            outlinecolor=pysubs2.Color(0, 0, 0))
    dosya.styles["Default"] = stil
    for bas_ms, son_ms, metin in ass_olaylari(cues):
        dosya.events.append(pysubs2.SSAEvent(start=bas_ms, end=son_ms, text=metin))
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    dosya.save(str(yol))
