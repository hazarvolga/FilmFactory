#!/usr/bin/env python3
"""sinema-studyo gorsel masasi: referanstan uretim, bolgesel duzeltme, ekran bindirme.

Sorun -> cozum:
  * Her kare sifirdan metinle uretilince karakter ve mekan kayar  -> once REFERANS (karakter karti, mekan plakasi),
    sonra her keyframe bu referanslardan DUZENLEME olarak uretilir (Qwen-Image-Edit, coklu goruntu).
  * Kucuk bir degisiklik icin tum sahne yeniden uretiliyor     -> BOLGESEL duzeltme: yalniz secilen bolge yeniden
    uretilir, bolge disindaki pikseller birebir korunur (model degil, kompozit garanti eder).
  * Monitor / TV / telefon ekranlari                          -> EKRAN katmani: ekran icerigi ayri uretilir ve
    plakaya (resim veya sabit kamerali video) kose sabitlemeyle bindirilir. Tek ekrani degistirmek GPU istemez.
  * Uzuv deformasyonu                                         -> storyboard'u ESKIZ modunda yap; foto-gercekci
    keyframe icin daha guclu modeli kullan; anatomi kontrolu ajanin gozle incelemesiyle (SKILL.md kurali).

Komutlar:
  gorsel.py karakter <film> --ad ayse [--tarif "..."] [--kaynak foto.png] [--aday 3]  karakter karti (on, 3/4, profil, boy)
  gorsel.py sayfa    <film> --ad ayse [--yol otomatik|flux|3b] [--prop "..."] [--dry-run] [--json]
        karakter sayfasi: on (t2i ya da 3B turntable'dan edit) + 9 panel on'dan edit, sabit yerlesimle birlesik PNG
  gorsel.py sayfa-panel <film> --ad ayse --sayfa ayse__sayfa__s42 --panel eller --talimat "<English>" [--bolge x,y,w,h] [--temel panel|on]
        tek paneli yeni surumde (_r1, _r2...) duzeltir; t2i yok, kaynak sayfa degismez
  gorsel.py isik     <film> --ad sabah [--mekan santiye] [--aday 2]           isik referansi (mekan varsa ayni yer yeniden isiklanir)
  gorsel.py mekan    <film> --ad guvenlik_odasi [--tarif "..."] [--aday 3]          bos mekan plakasi (insansiz)
  gorsel.py revize   <film> --karakter ayse|--mekan oda --dosya <aday.png> --talimat "<English change>"
        secili adaydan duzenleme ile yeni aday (r1, r2...); eskisi silinmez
  gorsel.py kare-al  <film> --karakter|--mekan|--nesne|--saat AD --kare 03_previz/keyframes/x.png   storyboard karesini aday yapar
  gorsel.py foto-ekle <film> --karakter|--mekan|--nesne|--saat AD --dosya foto.jpg                  gercek fotografi aday yapar
  gorsel.py nesne-plan <film> --nesne AD --planlar sc01_sh01,sc02_sh03                              nesnenin planlari (shotlist props)
  gorsel.py onayla   <film> --karakter ayse|--mekan oda --dosya <png>               continuity.json'a referans olarak yazar
  gorsel.py kare     <film> --shot sc02_sh03 [--aday 2] [--mod foto|eskiz] [--hangi baslangic|bitis|ikisi] [--dry-run]
        shotlist'teki karakter ve mekan referanslarindan duzenleme ile keyframe (referans yoksa metinden)
  gorsel.py duzelt   <goruntu> (--bolge x,y,w,h | --maske m.png) --talimat "<English edit>" [-o out.png] [--yumusak 12]
        yalniz bolgeyi yeniden uretir; bolge disi piksel-piksel ayni kalir (dogrulanir)
  gorsel.py detay    <goruntu> --bolge x,y,w,h [--talimat "..."] [--hedef 1536]
        ayrinti gecisi: bolgeyi kirpar, yuksek cozunurlukte (varsayilan 1536 px) yeniden isler, yerine oturtur.
        Kucuk nesneler, yuzler, eller, ekran yazilari, urun detaylari icin. Bolge disi birebir korunur.
  gorsel.py ekran tanimla <film> --shot sc02_sh03 --ad M3 --koseler x1,y1,x2,y2,x3,y3,x4,y4   (sol-ust, sag-ust, sag-alt, sol-alt)
  gorsel.py ekran icerik  <film> --shot sc02_sh03 --ad M3 (--dosya ekran.png|ekran.mp4 | --uret "<prompt>")
  gorsel.py ekran bindir  <film> --shot sc02_sh03 [--kaynak plaka.png|take.mp4] [-o out]
        tum ekranlari perspektifle bindirir (sabit kamera). Ekran ayarlari: parlaklik, tarama, opaklik
  gorsel.py kaynak   <film> --nesne ID [--sorgu "..."] [--json]            gercek kaynak gorsel (Commons, lisansli) bul + goru modeliyle puanla
  gorsel.py kaynak-sec <film> --nesne ID --dosya <foto> [--kaynak otomatik]   kaynagi sec, kaynaktan yapi karti uret
  gorsel.py denetle  <goruntu.png> --film F --kart NESNE [--json]            kareyi nesnenin yapi kartina gore denetle
  gorsel.py denetle  <goruntu.png> [--kisi N] [--json]                       yerel goru modeliyle kisi sayisi (keyframe kapisi)
  gorsel.py motorlar                                                                 tanimli gorsel motorlari

Motorlar (config.json -> gorsel): MLX-Serve (FLUX.2 klein; metinden uretim ve /v1/images/edits ile duzenleme), mflux (Z-Image, Qwen-Image, Qwen-Image-Edit),
mlx-gen veya kendi argv sablonun. Bayraklar surume gore degisebilir: ilk kullanimda --dry-run ve --help ile dogrula.
"""
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _asset_state  # noqa: E402
import _kayitsiz_esya  # noqa: E402
import _look_dna  # noqa: E402
import _prompt_zengin  # noqa: E402
import _bulut_kip  # noqa: E402
import _google_gorsel  # noqa: E402
import _ortak  # noqa: E402
import _kaynak_komut  # noqa: E402
import _karakter_sayfa_komut  # noqa: E402
import _referans  # noqa: E402
import _yapi  # noqa: E402
import _tarif  # noqa: E402
import _referans_yolu  # noqa: E402
import _iskelet  # noqa: E402
import _karakter  # noqa: E402
import _mekan_denetim  # noqa: E402
import _plan_bagla  # noqa: E402
import _sureklilik  # noqa: E402
from _referans_yolu import tasit_mi  # noqa: E402,F401
from _ortak import hata, json_oku, json_yaz  # noqa: E402

VARSAYILAN_MOTOR = {
    "t2i": "mlx-serve",
    "edit": "mlx-serve",
    "argv": {
        "mflux-zimage": ["mflux-generate-z-image-turbo", "--prompt", "{prompt}", "--width", "{w}", "--height", "{h}",
                         "--seed", "{seed}", "--steps", "9", "--output", "{cikti}"],
        "mflux-qwen": ["mflux-generate-qwen", "--prompt", "{prompt}", "--width", "{w}", "--height", "{h}",
                       "--seed", "{seed}", "--steps", "20", "--output", "{cikti}"],
        "mflux-qwen-edit": ["mflux-generate-qwen-edit", "--model", "{edit_model}", "--image-paths", "{gorseller*}",
                            "--prompt", "{prompt}", "--steps", "20", "--seed", "{seed}", "--quantize", "{quantize}",
                            "--output", "{cikti}"],
        "mlxgen-qwen-edit": ["mlxgen", "generate", "--model", "{edit_model}", "--image", "{gorseller*}",
                             "--prompt", "{prompt}", "--steps", "20", "--seed", "{seed}", "--output", "{cikti}"],
    },
    "edit_model": "Qwen/Qwen-Image-Edit-2511",
    # 48 GB makinede 20B duzenleme modeli bf16 sigmaz: mflux yukleme sirasinda 4 bite indirir.
    "quantize": 4,
    # Saniye; asilirsa is acik hatayla durur (2026-11-26: sessiz 57 GB indirme "donma" gibi gorundu).
    "zaman_asimi_sn": 1200,
    # Yaklasik indirme boyutu (GB), uyari metni icin. Model onbellekte tam degilse indirme yapilmaz, hata verilir.
    "model_gb": {"Qwen/Qwen-Image-Edit-2511": 58},
    # Referans uretiminde sabit negatif listeler. MLX-Serve negatifi yalniz guidance_scale varsayilandan farkliysa
    # uygular (2026-11-26 olcumu: guidance'siz negatif birebir ayni gorseli verdi); 2.5 yaklasik 2x sure.
    "negatif": {
        "karakter": ("text, letters, watermark, caption, logo, dividing lines, borders, frames, collage seams, two faces, "
                     "double face, extra head, duplicate face, face on the back of the head, deformed face, extra limbs, "
                     "extra fingers, distorted hands, blurry, low quality"),
        "mekan": ("text, letters, watermark, caption, logo, people, dividing lines, borders, frames, blurry, low quality, "
                  "oversaturated, electric wires, power lines, drainpipes, modern street lamps, neon, signs, cars, "
                  "whiteboard, screens, television, spotlights"),
        "isik": ("people, faces, text, letters, watermark, logo, dividing lines, borders, frames, blurry, low quality, "
                 "modern objects, neon, signs, buildings, architecture, skyline, town, village, city, landscape, houses, "
                 "towers, ships, moon disc, visible moon, bright moon sphere, roofless room, walls with open sky above, floating walls"),
        "nesne": ("text, letters, watermark, caption, logo, people, dividing lines, borders, frames, collage seams, "
                  "duplicated parts, extra masts, warped hull, distorted rigging, floating parts, blurry, low quality, modern parts"),
    },
    "guidance": 2.5,
}


DONEM_17YY_DISLANANLAR = (
    "electric bulb, filament, LED, plastic, chrome plating, stainless steel, "
    "Phillips screw, hex bolt, rubber tyre, printed label, barcode, modern typeface"
)
KEYFRAME_TARIHSEL_ANAKRONIZM_NEGATIF = (
    "valved trumpet, piston valves, brass band horn, buttoned coat, tailored suit, "
    "modern shirt, wristwatch, kerosene lamp, electric light, modern clothing"
)
KEYFRAME_1800_ONCESI_GENEL_NEGATIF = (
    "valved trumpet, piston valves, tailored suit, wristwatch, kerosene lamp, "
    "electric light, smartphone, plastic, modern sneakers, modern clothing"
)
KEYFRAME_19YY_NEGATIF = (
    "smartphone, neon, plastic, modern sneakers, digital screen, LED, wristwatch, barcode"
)
_DONEM_1800_ONCESI_RE = re.compile(
    r"\b(?:"
    r"1[0-7]\d{2}|1[0-7]xx|"
    r"(?:1[0-8]|[1-9])(?:st|nd|rd|th)(?:[\s-]+century)?|"
    r"(?:1[0-8]|[1-9])\.\s*(?:yy|yüzyıl|yuzyil)|"
    r"eighteenth|seventeenth|sixteenth|fifteenth|fourteenth|thirteenth|twelfth|"
    r"\d{1,4}\s*(?:bc|bce|m\.?ö\.?|mö)|"
    r"medieval|middle\s+ages|ancient|antiquity|renaissance|baroque|"
    r"roman\s+empire|byzantine|viking|bronze\s+age|iron\s+age|stone\s+age|"
    r"prehistoric|orta\s*çağ|ortacag|antik|rönesans|ronesans|bizans"
    r")\b",
    re.IGNORECASE,
)
_DONEM_19YY_RE = re.compile(
    r"\b(?:18\d{2}|18xx|19th(?:[\s-]+century)?|19\.\s*(?:yy|yüzyıl|yuzyil)|"
    r"nineteenth|victorian|belle\s+[eé]poque|edwardian)\b",
    re.IGNORECASE,
)
_BRIEF_ISTEK_ESLESME: dict[str, re.Pattern[str]] = {
    "tailored suit": re.compile(r"\b(?:tak[iı]m\s+elbise\w*|tailored\s+suit|smokin\w*|tuxedo)\b", re.IGNORECASE),
    "modern clothing": re.compile(r"\b(?:tak[iı]m\s+elbise\w*|modern\s+(?:clothing|k[iı]yafet|giysi)\w*)\b", re.IGNORECASE),
    "modern shirt": re.compile(r"\b(?:modern\s+(?:shirt|g[oö]mlek)\w*|tak[iı]m\s+elbise\w*)\b", re.IGNORECASE),
    "buttoned coat": re.compile(r"\b(?:d[uü][gğ]meli\s+(?:palto|ceket|kaban|mont)\w*|buttoned\s+coat|redingot\w*|frak\w*)\b", re.IGNORECASE),
    "kerosene lamp": re.compile(r"\b(?:gaz\s+lambas[iı]\w*|kerosene\s+lamp\w*)\b", re.IGNORECASE),
    "electric light": re.compile(r"\b(?:elektrik\w*\s+(?:i[sş][iı]k|lamba|ampul)\w*|electric\s+(?:light|bulb)|ampul\w*)\b", re.IGNORECASE),
    "electric bulb": re.compile(r"\b(?:ampul\w*|electric\s+bulb\w*)\b", re.IGNORECASE),
    "led": re.compile(r"\bled\s+(?:i[sş][iı]k|lamba|ekran|light|lamp)\w*\b", re.IGNORECASE),
    "wristwatch": re.compile(r"\b(?:kol\s+saati\w*|wristwatch\w*)\b", re.IGNORECASE),
    "valved trumpet": re.compile(r"\b(?:pistonlu\s+trompet\w*|valved\s+trumpet\w*)\b", re.IGNORECASE),
    "piston valves": re.compile(r"\b(?:pistonlu\s+trompet\w*|piston\s+valves?)\b", re.IGNORECASE),
    "brass band horn": re.compile(r"\b(?:bando\s+borusu\w*|brass\s+band\s+horn\w*)\b", re.IGNORECASE),
    "smartphone": re.compile(r"\b(?:ak[iı]ll[iı]\s+telefon\w*|cep\s+telefon\w*|smartphone\w*)\b", re.IGNORECASE),
    "neon": re.compile(r"\bneon\b", re.IGNORECASE),
    "plastic": re.compile(r"\b(?:plastik\w*|plastic)\b", re.IGNORECASE),
    "modern sneakers": re.compile(r"\b(?:spor\s+ayakkab[iı]\w*|sneakers?)\b", re.IGNORECASE),
    "digital screen": re.compile(r"\b(?:dijital\s+ekran\w*|digital\s+screen\w*)\b", re.IGNORECASE),
}
_BRIEF_ON_OLUMSUZ_RE = re.compile(
    r"(?:^|[\s(/\-])(?:no|not|never|without|avoid(?:ing)?)\s+(?:\w+\s+){0,2}$",
    re.IGNORECASE,
)
_BRIEF_SON_OLUMSUZ_RE = re.compile(
    r"^\s*(?:\w+\s+){0,2}(?:yok\w*|yasak\w*|olmas[iı]n|olmadan|olmayan|de[gğ]il\w*)\b",
    re.IGNORECASE,
)


def _brief_olumlu_geciyor_mu(desen, metin):
    """Brief/anlatim metninde oge olumsuzlanmadan ('yok'/'yasak'/'no') acikca isteniyorsa True."""
    s = str(metin or "")
    if not s:
        return False
    for m in desen.finditer(s):
        once = re.split(r"[,.;:!?\n]", s[max(0, m.start() - 40):m.start()])[-1]
        sonra = re.split(r"[,.;:!?\n]", s[m.end():m.end() + 40])[0]
        if _BRIEF_ON_OLUMSUZ_RE.search(once) or _BRIEF_SON_OLUMSUZ_RE.search(sonra):
            continue
        return True
    return False


def _donem_profil_negatifi(etkin_donem):
    """SK-5 KAPSAM P2: Donem+bolge profiline gore yalniz o donem icin gercekten anakronik olan ogeleri dondurur."""
    import _tarif_denetim

    d = str(etkin_donem or "").strip()
    if not d:
        return []
    osmanli_mi = bool(_tarif_denetim._OSMANLI_DONEM_RE.search(d))
    if _DONEM_1800_ONCESI_RE.search(d):
        liste = [KEYFRAME_TARIHSEL_ANAKRONIZM_NEGATIF if osmanli_mi else KEYFRAME_1800_ONCESI_GENEL_NEGATIF]
        if _donem_17yy_ve_oncesi_mi(d):
            liste.append(DONEM_17YY_DISLANANLAR)
        return liste
    if _DONEM_19YY_RE.search(d):
        return [KEYFRAME_19YY_NEGATIF]
    return []
_DONEM_17YY_RE = re.compile(
    r"\b(?:"
    r"1[0-6]\d{2}|1700|1[0-6]xx|"
    r"(?:1[0-7]|[1-9])(?:st|nd|rd|th)(?:[\s-]+century)?|"
    r"(?:1[0-7]|[1-9])\.\s*(?:yy|yüzyıl|yuzyil)|"
    r"seventeenth|sixteenth|fifteenth|fourteenth|thirteenth|twelfth|"
    r"\d{1,4}\s*(?:bc|bce|m\.?ö\.?|mö)|"
    r"medieval|middle\s+ages|ancient|antiquity|renaissance|baroque|"
    r"roman\s+empire|byzantine|viking|bronze\s+age|iron\s+age|stone\s+age|"
    r"prehistoric|orta\s*çağ|ortacag|antik|rönesans|ronesans|bizans"
    r")\b",
    re.IGNORECASE,
)


def _donem_17yy_ve_oncesi_mi(donem_metni):
    """continuity.json donem metni 17. yuzyil ve oncesini isaret ediyorsa True."""
    return bool(_DONEM_17YY_RE.search(str(donem_metni or "")))


def negatif_listesi(tur, film_cont=None, ek=""):
    """Sabit liste + filmin 'kacinilacaklar_en' alani (continuity.json) + donem dislamalari + komut satiri ek'i."""
    c = gcfg()
    donem_ek = DONEM_17YY_DISLANANLAR if (film_cont and _donem_17yy_ve_oncesi_mi(_ortak.donem(film_cont))) else ""
    parca = [(c.get("negatif") or {}).get(tur, ""), donem_ek, str((film_cont or {}).get("kacinilacaklar_en") or ""), ek or ""]
    return ", ".join(p.strip().strip(",") for p in parca if p and p.strip())


def keyframe_negatif(film, cont, shot=None):
    """SK-5 & SK-5 KAPSAM P2 + SK-10 EK-1: Filmin donem+bolge profilinden anakronizm negatifi ve
    varsa plan-duzeyi kacinilacaklar/insan_yok negatifini turetir; brief/anlatim metninde yonetmenin
    acikca istedigi ogeleri suzer. Profilsiz/donemsiz ve plan-negatifsiz filmlerde bos dondurur."""
    etkin_donem = _etkin_donem(film, cont)
    profil_bloklari = _donem_profil_negatifi(etkin_donem)
    shot_bloklari = []
    if isinstance(shot, dict):
        s_neg = str(shot.get("kacinilacaklar_en") or "").strip()
        if s_neg:
            shot_bloklari.append(s_neg)
        if shot.get("insan_yok") and "no people" not in s_neg.lower():
            shot_bloklari.append("no people, no humans, no crew")
    if not profil_bloklari and not shot_bloklari:
        return ""
    brief_parca = []
    if film:
        for rel in ("00_brief/brief.md", "00_brief/anlatim.md"):
            p = Path(film) / rel
            if p.is_file():
                try:
                    brief_parca.append(p.read_text(encoding="utf-8", errors="replace"))
                except OSError:
                    pass
    brief_metin = "\n".join(brief_parca)
    ham_parcalar = [
        *profil_bloklari,
        str((cont or {}).get("kacinilacaklar_en") or ""),
        *shot_bloklari,
    ]
    gorulen = set()
    sonuc = []
    for blok in ham_parcalar:
        for oge in str(blok or "").split(","):
            temiz = oge.strip()
            tl = temiz.lower()
            if not temiz or tl in gorulen:
                continue
            istek_re = _BRIEF_ISTEK_ESLESME.get(tl)
            if istek_re is not None and _brief_olumlu_geciyor_mu(istek_re, brief_metin):
                continue
            gorulen.add(tl)
            sonuc.append(temiz)
    return ", ".join(sonuc)


def hf_onbellek_durumu(model):
    """('tam' | 'yarim' | 'yok'): HF onbellegindeki model. Yarim = .incomplete dosyasi var ya da snapshot yok."""
    if not model or "/" not in model or Path(model).exists():
        return "tam"
    kok = Path(os.environ.get("HF_HUB_CACHE") or Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface") / "hub")
    d = kok / f"models--{model.replace('/', '--')}"
    if not d.is_dir():
        return "yok"
    if any((d / "blobs").glob("*.incomplete")) or not any((d / "snapshots").glob("*/*")):
        return "yarim"
    return "tam"


_flux_model = None


def gcfg():
    c = json.loads(json.dumps(VARSAYILAN_MOTOR))
    k = _ortak.ayarlar().get("gorsel") or {}
    for a, v in k.items():
        if a == "argv":
            c["argv"].update(v)
        else:
            c[a] = v
    return c


def hizala(n, k=16):
    return max(k, int(round(n / k)) * k)


def _google_motor(secim, islem, prompt, cikti, w, h, seed, gorseller, dry, negatif):
    """Google (Nano Banana) yolu: duzenleme mevcut kareyi girdi alir (sifirdan uretim yok); seed Google'da kullanilmaz."""
    if islem == "edit" and not gorseller:
        hata("Google duzenleme icin en az bir kaynak goruntu gerekir")
    if dry:
        print(f"DRY-RUN Google {secim} {islem} oran={_google_gorsel.oran(w, h)} referans={len(gorseller)} prompt={prompt[:120]!r}")
        return cikti
    try:
        yan = _google_gorsel.uret(secim, prompt, cikti, w, h, gorseller, negatif)
    except _google_gorsel.GorselHatasi as e:
        hata(str(e))
    Path(str(cikti) + ".json").write_text(json.dumps({"islem": islem, "seed": seed, **yan}, ensure_ascii=False, indent=1), encoding="utf-8")
    return cikti


def calistir_motor(islem, prompt, cikti, w=1344, h=768, seed=42, gorseller=(), dry=False, negatif=""):
    """islem: t2i | edit. Donus: cikti yolu."""
    c = gcfg()
    g = None if _flux_model else _google_gorsel.secim(islem)
    if g:
        return _google_motor(g, islem, prompt, cikti, w, h, seed, gorseller, dry, negatif)
    ad = "mlx-serve" if _flux_model else c[islem]
    if ad == "mlx-serve" and not dry:
        _bulut_kip.yerel_yol_engelle("yerel görsel motoru (mlx-serve)")  # mkdir/ag cagrisindan once
    Path(cikti).parent.mkdir(parents=True, exist_ok=True)
    if ad == "mlx-serve":
        if islem == "t2i":
            govde = {"prompt": prompt, "size": f"{hizala(w)}x{hizala(h)}", "seed": seed, "response_format": "b64_json"}
            if negatif:
                govde.update(negative_prompt=negatif, guidance_scale=c.get("guidance", 2.5))
            if dry:
                print(f"DRY-RUN MLX-Serve POST /v1/images/generations {json.dumps(govde)[:300]}")
                return cikti
            import mlx_medya
            govde["model"] = _flux_model or mlx_medya.model_sec("image", None, False)
            sonuc = mlx_medya.istek(mlx_medya.UC["image"], govde, False)
        else:
            if not gorseller:
                hata("mlx-serve duzenleme icin en az bir kaynak goruntu gerekir")
            alanlar = {"prompt": prompt, "size": f"{hizala(w)}x{hizala(h)}", "seed": seed, "response_format": "b64_json"}
            if dry:
                print(f"DRY-RUN MLX-Serve POST /v1/images/edits {json.dumps(alanlar)[:300]} image[]={len(gorseller)}")
                return cikti
            import mlx_medya
            alanlar["model"] = _flux_model or mlx_medya.model_sec("image", None, False)
            gorseller_sinirli = list(gorseller)[:4]  # MLX-Serve /v1/images/edits: 1 image + maks 3 ref_images
            sonuc = mlx_medya.istek_form(mlx_medya.UC["image_edit"], alanlar, [("image[]", g) for g in gorseller_sinirli])
        veri = (json.loads(sonuc[0]).get("data") or [{}])[0]
        if not veri.get("b64_json") and not veri.get("url"):
            hata("MLX-Serve gorsel dondurmedi: " + sonuc[0][:200].decode("utf-8", "replace"))
        Path(cikti).write_bytes(base64.b64decode(veri["b64_json"]) if veri.get("b64_json") else
                                urllib.request.urlopen(veri["url"]).read())
        model = govde["model"] if islem == "t2i" else alanlar["model"]
        yan = {"islem": islem, "motor": ad, "model": model, "prompt": prompt, "negatif": negatif, "seed": seed, "girdiler": [str(g) for g in gorseller]}
        Path(str(cikti) + ".json").write_text(json.dumps(yan, ensure_ascii=False, indent=1), encoding="utf-8")
        return cikti
    sablon = c["argv"].get(ad)
    if not sablon:
        hata(f"gorsel motoru tanimsiz: {ad} (config gorsel.argv)")
    d = {"prompt": prompt, "cikti": str(cikti), "w": hizala(w), "h": hizala(h), "seed": seed,
         "edit_model": c.get("edit_model", ""), "gorsel1": str(gorseller[0]) if gorseller else "",
         "quantize": c.get("quantize", 4)}
    argv = []
    for x in sablon:
        if x == "{gorseller*}":
            argv += [str(g) for g in gorseller]
        else:
            argv.append(str(x).format(**d))
    print("$ " + " ".join(a if " " not in a else repr(a) for a in argv))
    if dry:
        return cikti
    _bulut_kip.yerel_yol_engelle(f"yerel görsel motoru ({ad})")
    if not shutil.which(argv[0]) and not Path(argv[0]).exists():
        hata(f"{argv[0]} bulunamadi. Kurulum: uv tool install mflux  (veya config gorsel.argv'yi duzelt)")
    model = c.get("edit_model", "") if "{edit_model}" in sablon else ""
    durum = hf_onbellek_durumu(model)
    if durum != "tam" and not c.get("indirme_izni"):
        gb = (c.get("model_gb") or {}).get(model, "?")
        hata(f"{ad}: model {model} onbellekte {'yarim' if durum == 'yarim' else 'yok'} (~{gb} GB indirme). "
             "Sessiz indirme yapilmaz: kullanici onayiyla 'huggingface-cli download "
             f"{model}' calistirin ya da config gorsel.indirme_izni=true verin", 4)
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=c.get("zaman_asimi_sn", 1200))
    except subprocess.TimeoutExpired:
        hata(f"{ad} {c.get('zaman_asimi_sn', 1200)} sn icinde bitmedi; durduruldu (bellek ya da indirme sorunu olabilir)")
    if r.returncode or not Path(cikti).exists():
        hata(f"{ad} basarisiz:\n" + (r.stderr or r.stdout)[-900:])
    yan = {"islem": islem, "motor": ad, "prompt": prompt, "negatif": negatif, "seed": seed, "girdiler": [str(g) for g in gorseller]}
    Path(str(cikti) + ".json").write_text(json.dumps(yan, ensure_ascii=False, indent=1), encoding="utf-8")
    return cikti


# ------------------------------------------------------------------ goruntu yardimcilari (numpy + ffmpeg)
def np_():
    try:
        import numpy as np
        return np
    except ImportError:
        hata("numpy gerekli: pip install numpy")


def oku(yol):
    np = np_()
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                        "-of", "csv=p=0", str(yol)], capture_output=True, text=True)
    w, h = (int(x) for x in r.stdout.strip().split(",")[:2])
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(yol), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 3).copy()


def yaz(dizi, yol):
    h, w = dizi.shape[:2]
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "-",
                    "-frames:v", "1", str(yol)], input=dizi.astype("uint8").tobytes(), check=True)


def boyutla(dizi, w, h):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{dizi.shape[1]}x{dizi.shape[0]}",
                          "-i", "-", "-vf", f"scale={w}:{h}:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         input=dizi.tobytes(), capture_output=True).stdout
    return np_().frombuffer(raw, dtype=np_().uint8).reshape(h, w, 3).copy()


def lineer_harman(bg, fg, alfa, gamma=2.2):
    """Scene-linear Porter-Duff 'over' harmani (gamma 2.2 decode -> blend -> encode; koyu kenar halesini onler).
    alfa<=0 piksellerde bg'yi, alfa>=1 piksellerde fg'yi bit duzeyinde birebir korur."""
    np = np_()
    bg_f = bg.astype(np.float64)
    fg_f = fg.astype(np.float64)
    b = (np.clip(bg_f, 0.0, 255.0) / 255.0) ** gamma
    f = (np.clip(fg_f, 0.0, 255.0) / 255.0) ** gamma
    a = np.clip(alfa, 0.0, 1.0)
    out = np.rint(np.clip((np.clip(b * (1.0 - a) + f * a, 0.0, 1.0) ** (1.0 / gamma)) * 255.0, 0.0, 255.0))
    return np.where(a <= 0.0, bg_f, np.where(a >= 1.0, fg_f, out))


def yumusat(m, r):
    """Maske kenarini r piksel yumusatir (ayrilabilir kutu bulaniklik, 3 gecis ~ gauss)."""
    np = np_()
    if r <= 0:
        return m
    for _ in range(3):
        for ax in (0, 1):
            k = int(r)
            p = np.pad(m, [(k, k) if a == ax else (0, 0) for a in (0, 1)], mode="edge")
            c = np.cumsum(p, axis=ax, dtype=np.float64)
            c = np.concatenate([np.zeros_like(c.take([0], axis=ax)), c], axis=ax)
            n = m.shape[ax]
            m = (c.take(range(2 * k + 1, 2 * k + 1 + n), axis=ax) - c.take(range(0, n), axis=ax)) / (2 * k + 1)
    return m


# ------------------------------------------------------------------ referans: karakter karti, mekan plakasi
def _etkin_donem(film, cont):
    """continuity.json donem alani doluysa onu, bossa brief.md/anlatim.md metninden cikan donemi doner."""
    d = _ortak.donem(cont)
    if d:
        return d
    if not film:
        return ""
    film = Path(film)
    brief_p = film / "00_brief" / "brief.md"
    anlatim_p = film / "00_brief" / "anlatim.md"
    return _sureklilik.donem_cikar(
        brief_p.read_text(encoding="utf-8") if brief_p.is_file() else "",
        anlatim_p.read_text(encoding="utf-8") if anlatim_p.is_file() else "",
    )


def k_karakter(a):
    film = _ortak.film_yolu(a.film)
    cont = json_oku(film / "continuity.json", {})
    k = (cont.get("characters") or {}).get(a.ad, {})
    tarif = a.tarif or _ortak.sureklilik_tarifi(k)
    if not tarif and not a.kaynak:
        hata(f"karakter tarifi yok: --tarif veya continuity.json characters.{a.ad}.lock_tokens")
    kl = film / "01_bible" / "referans" / "karakter"
    # 3 gorunum: dorduncu "yakin plan" panosu bolme cizgisi ve tutarsiz yuz uretiyordu (2026-11-26 olcumu).
    # Gorunumler on / 3-4 / arka: profil, 3-4 ile ayni cikiyordu; arka gorunum kostum surekliligi icin daha degerli.
    tur = _karakter.karakter_turu(k)
    prompt = _karakter.istem(tarif, tur, _etkin_donem(film, cont))
    neg = negatif_listesi("karakter", cont, ", ".join(p for p in (getattr(a, "negatif", ""), _karakter.negatif_ek(tur)) if p))
    for i in range(a.aday):
        out = kl / f"{a.ad}__kart__s{a.seed + i}.png"
        if a.kaynak:
            calistir_motor("edit", f"Using the {_KARAKTER_KELIME[tur]} in image 1, create a {prompt[0].lower() + prompt[1:]} Keep the face, "
                           "hair or fur, body type and clothing or markings identical to image 1.", out, 1664, 928, a.seed + i,
                           [Path(a.kaynak).resolve()], a.dry_run)
        else:
            calistir_motor("t2i", prompt, out, 1664, 928, a.seed + i, (), a.dry_run, neg)
        print(f"aday: {out}")
    print(f"Siradaki: adaylari gozle incele (yuz, eller, oranlar), yonetmene goster, sonra:\n"
          f"  gorsel.py onayla {a.film} --karakter {a.ad} --dosya <secilen>")


_KARAKTER_KELIME = {"insan": "person", "hayvan": "animal", "yaratik": "creature"}
SAHNE_NEGATIF = "front view, bow-on view, distorted masts, miniature model"


def _sahne_baglami(cont, film=None, nesne=""):
    """Nesnenin ILK gectigi planin mekan ve gun saati TARIFI (kimlik degil). Nesne hicbir planda yoksa ortam eklenmez:
    filmin ilk mekani nesneye uymayabilir (ic mekan vb.)."""
    plan = next((s for s in (json_oku(Path(film) / "03_previz" / "shotlist.json", {}) or {}).get("shots") or []
                 if nesne and nesne in (s.get("props") or [])), None) if film else None
    if not plan:
        return ""
    parca = [_baglam_tarifi(cont, grup, plan.get(alan)).strip().rstrip(". ")
             for grup, alan in (("locations", "location"), ("time_of_day", "time")) if plan.get(alan)]
    return ", ".join(p for p in parca if p)


def _tasit_sahne_istemi(tarif, cont, tur="", nesne="", film=None):
    """Tasit referansi: panoyu degil tek sinematik kareyi ister. Olcum 28.11.2026: pano gemiyi onden, kicsiz ve tek
    direkli cizdi; AMAT dilindeki sahne karesi 3 direk + gorunur kic fenerleri verdi. Bakis acisi alt ture gore secilir."""
    alt = _sureklilik.alt_tur(tur, nesne, tarif)
    if alt and alt["id"] == "gemi_yelkenli":
        bakis = ("seen from the stern quarter so the whole hull, every mast and the high stern with its glowing lanterns "
                 "and carved galleries are clearly visible")
        baglam = _sahne_baglami(cont, film, nesne)
        zemin = f", set in {baglam}" if baglam else ""
    elif _sureklilik.gemi_mi(tarif):
        bakis = "seen from the stern quarter so the whole vessel from bow to stern is clearly visible"
        baglam = _sahne_baglami(cont, film, nesne)
        zemin = f", set in {baglam}" if baglam else ""
    else:
        bakis = "seen from a three-quarter rear-side angle so the full silhouette, front/rear details, wheels and body proportions are clearly visible"
        zemin = (", isolated on a solid pure white seamless background (#FFFFFF), even shadowless studio lighting, "
                 "no smoke, no steam, no lens flare, no ground shadow, no scenery, no bridge")
    tarif = tarif.strip().rstrip(". ")
    return (f"Cinematic film frame of {tarif}, {bakis}{zemin}"
            ", photorealistic, even soft studio lighting, sharp geometric detail, one single subject, zero distorted parts.")


_NESNE_EDIT_ACILARI = (
    ("side_profile", "exact side profile view"),
    ("three_quarter_rear", "three-quarter rear view"),
    ("top_detail", "elevated three-quarter top-down view"),
)


def _nesne_pano_istemi(tarif, tasit):
    t = str(tarif or "").strip().rstrip(". ")
    sira = ("side profile (full broadside, every mast and the whole hull visible), three-quarter front view, three-quarter rear view"
            if tasit else "three-quarter front view, side profile, three-quarter rear view")
    return (f"{t}, object reference sheet of the same single object. Three views on one neutral dark grey seamless background, "
            f"left to right: {sira}. Each view is its own full-frame render of the same single object, identical in every detail "
            "and proportion, never three different objects; no dividing lines, borders, frames or text. Even soft light, crisp "
            "material and construction detail, nothing else in the scene, faithful to the description with no invented parts.")


def _nesne_edit_istemi(tarif, tasit, aci_tanim, donem_n=""):
    t = str(tarif or "").strip().rstrip(". ")
    donem_ek = f" Period: {donem_n}." if donem_n else ""
    if tasit:
        return (
            f"Using the exact same single vehicle from image 1 ({t}): keep its exact hull, silhouette, masts, markings, "
            f"materials, colours and proportions identical to image 1; render a new camera angle showing the {aci_tanim}. "
            f"Photorealistic cinema frame, sharp detail, one single subject, zero invented or altered parts.{donem_ek}"
        )
    return (
        f"Using the exact same single object from image 1 ({t}): keep its exact shape, construction, materials, colours, "
        f"wear and proportions identical to image 1; show the {aci_tanim} on the same neutral dark grey seamless background. "
        f"Even soft studio light, crisp material detail, nothing else in the scene, no dividing lines, borders or text.{donem_ek}"
    )


def k_nesne(a):
    """Tekrar eden buyuk nesne icin referans. Yol (`--yol`, ya da nesne kaydindaki `referans_yolu`): otomatik = tasitta iskelet
    (kural tabanli yapi + FLUX boyama; bilesen yoksa sahne karesi), digerlerinde 3 gorunumlu pano. Yan dosyaya yol ve guvence yazilir."""
    film = _ortak.film_yolu(a.film)
    cont = json_oku(film / "continuity.json", {})
    ham = (cont.get("objects") or {}).get(a.ad)
    kayit = ham if isinstance(ham, dict) else {}
    tarif = a.tarif or _ortak.sureklilik_tarifi(ham or {})
    if not tarif:
        hata(f"nesne tarifi yok: --tarif veya continuity.json objects.{a.ad}.description")
    kl = film / "01_bible" / "referans" / "nesne"
    tur, kart = str(kayit.get("tur") or ""), _yapi.kart_oku(kayit)
    tercih = getattr(a, "yol", "otomatik")
    tercih = str(kayit.get("referans_yolu") or "otomatik") if tercih == "otomatik" else tercih
    glb_rel = kayit.get("glb")
    glb_yol = (film / glb_rel) if (isinstance(glb_rel, str) and glb_rel.strip()) else (kl / f"{a.ad}.glb")
    if tercih == "otomatik" and glb_yol.is_file():
        import _glb_kamera
        try:
            aci_dir = kl / f"{a.ad}__glb_aday_ham"
            if a.dry_run:
                aci_png = aci_dir / "kareler" / "000000.png"
            else:
                aci_png = _glb_kamera.glb_acilar_render(
                    glb_yol, [{"az": 38, "el": 14, "dist": 2.65}], aci_dir, width=1664, height=928
                )[0]
            donem_n = _ortak.donem_mekan(cont)
            donem_ek = f", Period: {donem_n}" if donem_n else ""
            if tasit_mi(tarif):
                baglam = _sahne_baglami(cont, film, a.ad)
                baglam_ek = f", {baglam}" if baglam else ""
                prompt = (
                    f"Photorealistic cinema film still of {tarif}. Preserve the exact 3D shape, silhouette, "
                    "proportions, orientation and viewing angle of image 1; replace the untextured grey 3D mesh "
                    f"with authentic realistic period materials, rich surface textures and cinematic lighting{baglam_ek}{donem_ek}. "
                    "No grey clay look, no 3D render artifacts, no text, no watermark."
                )
            else:
                fon = _glb_zit_fon(tarif)
                prompt = (
                    f"Photorealistic studio product photograph of {tarif}. Preserve the exact 3D geometry, "
                    "proportions, parts and viewing angle of image 1; replace the untextured grey 3D mesh "
                    f"with authentic realistic materials, fine surface textures and soft even studio lighting{donem_ek}, "
                    f"on a clean solid {fon}. No grey clay look, no 3D render artifacts, no text, no watermark."
                )
            neg = negatif_listesi("nesne", cont, getattr(a, "negatif", ""))
            for i in range(a.aday):
                out = kl / f"{a.ad}__glb_boyama__s{a.seed + i}.png"
                calistir_motor("edit", prompt, out, 1664, 928, a.seed + i, (aci_png,), a.dry_run, neg)
                if not a.dry_run:
                    _referans_yolu.yan_yaz(out, {"yol": "glb_boyama", "guvence": "yuksek", "glb": str(glb_yol.relative_to(film))})
                print(f"aday: {out}")
            print(f"Siradaki: gorsel.py onayla {a.film} --nesne {a.ad} --dosya <secilen>")
            return
        except _glb_kamera.GlbHatasi as exc:
            print(f"UYARI: 3B GLB aday boyamasi atlandi ({exc}); standart yola geciliyor.", flush=True)
    karar = _referans_yolu.yol_sec(a.ad, tarif, tur, kart, tercih)
    if karar["yol"] == "iskelet":
        try:
            yollar = _referans_yolu.uret(kl, a.ad, tarif, kart, karar["aile"], karar["alt_tur"], a.aday, a.seed, a.dry_run,
                                         calistir_motor, ", ".join(p for p in (_sahne_baglami(cont, film, a.ad), _ortak.donem_mekan(cont)) if p),
                                         kayit.get("iskelet_param"))
            for y in yollar:
                print(f"aday: {y}")
            print(f"Siradaki: gorsel.py onayla {a.film} --nesne {a.ad} --dosya <secilen>")
            return
        except _iskelet.IskeletHatasi as exc:        # bilesen ya da render sorunu: sahne karesine dus, nedenini yaz
            karar = {"yol": "sahne", "neden": f"iskelet kullanilamadi: {exc}"}
    tasit = karar["yol"] in ("sahne", "iskelet") or (karar["yol"] == "pano" and tasit_mi(tarif) and tercih == "pano")
    if karar["yol"] == "sahne":
        prompt, ad_ek = _tasit_sahne_istemi(tarif, cont, tur, a.ad, film), "sahne"
    else:
        prompt, ad_ek = _nesne_pano_istemi(tarif, tasit), "gorunum"
    neg = negatif_listesi("nesne", cont, ", ".join(p for p in (getattr(a, "negatif", ""), SAHNE_NEGATIF if karar["yol"] == "sahne" else "") if p))
    donem_n = _ortak.donem_mekan(cont)
    prompt = " ".join(p for p in (prompt, f"Period: {donem_n}." if donem_n else "") if p)
    kaynak_arg = getattr(a, "kaynak", None)
    birincil = None
    if kaynak_arg:
        kp = Path(kaynak_arg)
        birincil = kp.resolve() if kp.is_absolute() or kp.exists() else (film / kp).resolve()
        if not a.dry_run and not birincil.is_file():
            hata(f"kaynak gorsel bulunamadi: {kaynak_arg}")
    for i in range(a.aday):
        out = kl / f"{a.ad}__{ad_ek}__s{a.seed + i}.png"
        if birincil is None:
            calistir_motor("t2i", prompt, out, 1664, 928, a.seed + i, (), a.dry_run, neg)
            birincil = out
            if karar["yol"] == "sahne" and not a.dry_run:
                _referans_yolu.yan_yaz(out, {"yol": "sahne", "guvence": "dusuk", "neden": karar.get("neden", "")})
        else:
            aci_kod, aci_tanim = _NESNE_EDIT_ACILARI[(i - (0 if kaynak_arg else 1)) % len(_NESNE_EDIT_ACILARI)]
            edit_prompt = _nesne_edit_istemi(tarif, karar["yol"] == "sahne", aci_tanim, donem_n)
            calistir_motor("edit", edit_prompt, out, 1664, 928, a.seed + i, [birincil], a.dry_run, neg)
            if not a.dry_run:
                yan = {"kaynak_gorunum": birincil.name, "gorunum_aci": aci_kod}
                if karar["yol"] == "sahne":
                    yan.update(yol="sahne", guvence="dusuk", neden=karar.get("neden", ""))
                _referans_yolu.yan_yaz(out, yan)
        print(f"aday: {out}")
    print(f"Siradaki: gorsel.py onayla {a.film} --nesne {a.ad} --dosya <secilen>")


GRAFIK_NEGATIF_SIL = {"dividing lines", "borders", "frames", "screens", "television", "whiteboard"}


def _grafik_negatif_temizle(neg):
    parcalar = [p.strip() for p in (neg or "").split(",") if p.strip()]
    return ", ".join(p for p in parcalar if p.lower() not in GRAFIK_NEGATIF_SIL)


def k_isik(a):
    """Gunun saati / isik atmosferi icin gorsel referans: sade, bos bir dekor tarife gore isitilir ve cekilir."""
    film = _ortak.film_yolu(a.film)
    cont = json_oku(film / "continuity.json", {})
    tarif = a.tarif or _ortak.sureklilik_tarifi((cont.get("time_of_day") or {}).get(a.ad, {}))
    if not tarif:
        hata(f"isik tarifi yok: --tarif veya continuity.json time_of_day.{a.ad}.description")
    kl = film / "01_bible" / "referans" / "isik"
    brief_p = film / "00_brief" / "brief.md"
    brief_metin = brief_p.read_text(encoding="utf-8") if brief_p.exists() else ""
    grafik = grafik_niyet_mi({"action": tarif}, cont, brief_metin)
    mekan_ref = None
    if getattr(a, "mekan", None) and not grafik:
        mr = _ortak.sureklilik_ref((cont.get("locations") or {}).get(a.mekan))
        mekan_ref = (film / mr) if mr and (film / mr).exists() else None
        if not mekan_ref:
            print(f"UYARI: {a.mekan} mekaninin onayli referansi yok; isik metinden uretilecek.")
    if mekan_ref:
        prompt = (f"Relight the same place from image 1: keep the architecture, layout, materials and camera exactly the same; "
                  f"change only the light and atmosphere to: {tarif}. No people, no text, no logos; photographic, "
                  "faithful to the described light sources, weather, haze and color temperature.")
    elif grafik:
        prompt = (f"Graphic palette and lighting mood reference plate: {tarif}. Clean flat editorial motion graphic "
                  "surface showing exact color temperature, contrast and graphic atmosphere, no people, no photorealism.")
    else:
        prompt = (f"Lighting and atmosphere reference plate: pure light color and mood swatch only showing {tarif}. "
                  "Smooth atmospheric light gradient, color temperature, shadow tone, mist density and contrast only; "
                  "no buildings, no landscape, no architecture, no town, no skyline, no ships, no moon disc, no horizon structures. "
                  "No people, no text, no logos; light color and mood swatch only.")
    neg = negatif_listesi("isik", cont, getattr(a, "negatif", ""))
    if grafik:
        neg = _grafik_negatif_temizle(neg)
    for i in range(a.aday):
        out = kl / f"{a.ad}__isik__s{a.seed + i}.png"
        if mekan_ref:
            calistir_motor("edit", prompt, out, 1664, 928, a.seed + i, [mekan_ref.resolve()], a.dry_run, neg)
        else:
            calistir_motor("t2i", prompt, out, 1664, 928, a.seed + i, (), a.dry_run, neg)
        print(f"aday: {out}")
    print(f"Siradaki: gorsel.py onayla {a.film} --saat {a.ad} --dosya <secilen>")


GECE_PLAKA_NEGATIF = (
    "bright daylight, sunny blue sky, midday sun, harsh sunlight, clear daytime sky, "
    "bright tourist postcard lighting, vivid daytime colors"
)
_GUNDUZ_MEKAN_RE = _mekan_denetim._GUNDUZ_TERIM_RE
_GECE_SIS_RE = re.compile(
    r"\b(?:"
    r"night(?:time)?|midnight|moonlight|moonlit|full\s+moon|nocturnal|chiaroscuro|"
    r"low[- ]key|darkness|pitch[- ]?(?:black|dark)|twilight|dusk|"
    r"gece\w*|dolunay\w*|ay\s+[iı][sş][iı][gğ]\w*|mehtap\w*|karanl[iı]k\w*|alacakaranl[iı]k\w*"
    r")\b",
    re.IGNORECASE,
)
_SIS_PUS_RE = re.compile(r"\b(?:fog(?:gy)?|mist(?:y)?|haze|overcast|sis(?:li)?|pus(?:lu)?)\b", re.IGNORECASE)
_CHIAROSCURO_RE = re.compile(r"\b(?:chiaroscuro|low[- ]key|y[uü]ksek\s+kontrast\w*)\b", re.IGNORECASE)
_DOLUNAY_RE = re.compile(r"\b(?:moonlight|moonlit|full\s+moon|dolunay\w*|ay\s+[iı][sş][iı][gğ]\w*|mehtap\w*)\b", re.IGNORECASE)


def _film_isik_baglami(film, cont, brief_metin=""):
    """Brief + continuity.json (look/capture_lock/grade_lock) + look_dna.json isik/atmosfer metnini toplar."""
    cont = cont if isinstance(cont, dict) else {}
    parcalar = [
        _brief_olumlu_satirlar(brief_metin),
        str(cont.get("capture_lock") or ""),
        str(cont.get("grade_lock") or ""),
        str(cont.get("look") or "") if isinstance(cont.get("look"), str) else json.dumps(cont.get("look") or "", ensure_ascii=False),
    ]
    if film:
        try:
            dna_parca = _look_dna.dna_prompt_parca(film)
            if dna_parca:
                parcalar.append(dna_parca)
        except Exception:  # noqa: BLE001
            pass
    return " ".join(p.strip() for p in parcalar if p and str(p).strip())


def _mekan_gunduz_mu(ad, kayit, tarif=""):
    tr = str(kayit.get("tr") or "") if isinstance(kayit, dict) else ""
    metin = f"{str(ad or '').replace('_', ' ')} {tr} {tarif or ''}"
    return _mekan_denetim.olumlu_gunduz_var_mi(metin) and not bool(_GECE_SIS_RE.search(metin))


def _mekan_zamani(film, cont, ad, tarif="", brief_metin=""):
    """Mekan plakasi icin zaman/isik tarifi:
    1) shotlist'te bu mekanin en cok kullanildigi time_of_day,
    2) senaryo.json sahnelerinde bu mekanin en cok kullanildigi saat,
    3) mekan kimligi acikca gunduz ise '' (gece dayatilmaz),
    4) brief + continuity.json (look/capture_lock/time_of_day) + Look DNA gece/sis/chiaroscuro ise uyumlu gece/sis isigi."""
    cont = cont if isinstance(cont, dict) else {}
    saatler = cont.get("time_of_day") if isinstance(cont.get("time_of_day"), dict) else {}
    planlar = (json_oku(Path(film) / "03_previz" / "shotlist.json", {}) or {}).get("shots") or []
    sayac = {}
    for pl in planlar:
        if pl.get("location") == ad and pl.get("time") in saatler:
            sayac[pl["time"]] = sayac.get(pl["time"], 0) + 1
    if sayac:
        en_cok = max(sayac, key=lambda k: sayac[k])          # max ilk en buyugu verir: esitlikte ilk gecen
        return _ortak.sureklilik_tarifi(saatler[en_cok]).strip().rstrip(". ")

    sahneler = (json_oku(Path(film) / "02_senaryo" / "senaryo.json", {}) or {}).get("sahneler") or []
    s_sayac = {}
    for sc in sahneler:
        if isinstance(sc, dict) and sc.get("mekan") == ad and sc.get("saat") in saatler:
            s_sayac[sc["saat"]] = s_sayac.get(sc["saat"], 0) + 1
    if s_sayac:
        en_cok_s = max(s_sayac, key=lambda k: s_sayac[k])
        return _ortak.sureklilik_tarifi(saatler[en_cok_s]).strip().rstrip(". ")

    mekan_kayit = (cont.get("locations") or {}).get(ad, {})
    if _mekan_gunduz_mu(ad, mekan_kayit, tarif):
        return ""

    if not brief_metin and film:
        brief_p = Path(film) / "00_brief" / "brief.md"
        brief_metin = brief_p.read_text(encoding="utf-8") if brief_p.is_file() else ""
    baglam = _film_isik_baglami(film, cont, brief_metin)
    mekan_metin = f"{str(ad or '').replace('_', ' ')} {mekan_kayit.get('tr', '') if isinstance(mekan_kayit, dict) else ''} {tarif or ''}"
    gece_baglam = bool(_GECE_SIS_RE.search(f"{baglam} {mekan_metin}"))

    gece_saatler = [
        (tid, _ortak.sureklilik_tarifi(v).strip().rstrip(". "))
        for tid, v in saatler.items()
        if _GECE_SIS_RE.search(f"{tid.replace('_', ' ')} {_ortak.sureklilik_tarifi(v)} {v.get('tr', '') if isinstance(v, dict) else ''}")
    ]
    if gece_saatler and gece_baglam:
        return gece_saatler[0][1]

    if gece_baglam:
        parcalar = ["nighttime"]
        if _DOLUNAY_RE.search(f"{baglam} {mekan_metin}"):
            parcalar.append("cold pale moonlight")
        if _SIS_PUS_RE.search(f"{baglam} {mekan_metin}"):
            parcalar.append("heavy fog and low drifting mist")
        if _CHIAROSCURO_RE.search(f"{baglam} {mekan_metin}"):
            parcalar.append("low-key chiaroscuro lighting with deep shadows")
        else:
            parcalar.append("dim nocturnal shadows and muted cold palette")
        return ", ".join(parcalar)
    return ""


def _mekan_gece_negatif_gerekli(film, cont, ad, tarif, zaman, brief_metin=""):
    """Gece/sis/chiaroscuro baglaminda gunduz mavi gokyuzu/parlak gunes negatiflenmeli; gunduz mekanlar korunur."""
    mekan_kayit = (cont.get("locations") or {}).get(ad, {}) if isinstance(cont, dict) else {}
    if zaman and _mekan_denetim.olumlu_gunduz_var_mi(zaman) and not _GECE_SIS_RE.search(zaman):
        return False
    if _mekan_gunduz_mu(ad, mekan_kayit, tarif) and not (zaman and _GECE_SIS_RE.search(zaman)):
        return False
    baglam = _film_isik_baglami(film, cont, brief_metin)
    return bool(_GECE_SIS_RE.search(f"{zaman or ''} {tarif or ''} {str(ad or '').replace('_', ' ')} {baglam}"))


def k_mekan(a):
    film = _ortak.film_yolu(a.film)
    cont = json_oku(film / "continuity.json", {})
    m = (cont.get("locations") or {}).get(a.ad, {})
    tarif = a.tarif or _ortak.sureklilik_tarifi(m)
    if not tarif:
        hata(f"mekan tarifi yok: --tarif veya continuity.json locations.{a.ad}.lock_tokens")
    kl = film / "01_bible" / "referans" / "mekan"
    brief_p = film / "00_brief" / "brief.md"
    brief_metin = brief_p.read_text(encoding="utf-8") if brief_p.exists() else ""
    grafik = grafik_niyet_mi({"action": tarif, "location": a.ad}, cont, brief_metin)
    ekran = any(w in tarif.lower() for w in ("screen", "monitor", "display", "television", "tv ", "computer"))
    dislanan = [] if grafik else _ortak.mekan_disi_nesneler(cont, tarif)  # hikaye nesneleri plakaya girmez (K10)
    zaman = ""
    if grafik:
        prompt = (f"Flat 2D graphic design background plate of {tarif}. Clean orthographic editorial layout, "
                  "crisp vector lines, faithful to the described palette, grid and geometry, no photorealism, no room interior, no people.")
    else:
        prompt = (f"Empty establishing plate of {tarif}. No people, wide eye-level view, all key props visible and "
                  "unobstructed, " + ("screens and displays switched on but showing plain neutral grey, " if ekran else "")
                  + "lighting exactly as described, photographic, faithful to the description with no invented or substituted "
                  "landmarks, no text.")
        zaman = _mekan_zamani(film, cont, a.ad, tarif=tarif, brief_metin=brief_metin)
        donem_m = _ortak.donem_mekan(cont)
        nesnesiz = (f"None of the story's own objects in frame ({', '.join(dislanan)}): they are composited separately."
                    if dislanan else "")
        prompt = " ".join(p for p in (prompt, f"Time and weather: {zaman}." if zaman else "",
                                      f"Period: {donem_m}." if donem_m else "", nesnesiz, "No people.") if p)
    gece_ek = GECE_PLAKA_NEGATIF if (not grafik and _mekan_gece_negatif_gerekli(film, cont, a.ad, tarif, zaman, brief_metin)) else ""
    neg = negatif_listesi("mekan", cont, ", ".join(x for x in (getattr(a, "negatif", ""), gece_ek, *dislanan) if x))
    if grafik:
        neg = _grafik_negatif_temizle(neg)
    elif ekran:
        neg = neg.replace("screens, television, ", "")
    for i in range(a.aday):
        out = kl / f"{a.ad}__plaka__s{a.seed + i}.png"
        calistir_motor("t2i", prompt, out, 1664, 928, a.seed + i, (), a.dry_run, neg)
        print(f"aday: {out}")
    print(f"Siradaki: gorsel.py onayla {a.film} --mekan {a.ad} --dosya <secilen>. Ekranlar gri: icerik sonra bindirilir.")


CERRAHI_SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["subject", "clothing", "environment", "lighting", "composition"],
    "properties": {
        "subject": {"type": "string"},
        "clothing": {"type": "string"},
        "environment": {"type": "string"},
        "lighting": {"type": "string"},
        "composition": {"type": "string"},
    },
}
CERRAHI_ISTEM = (
    "Describe this reference image concisely in English as structured JSON with 5 fields: "
    "subject (identity, age, face, hair or fur, anatomy), clothing (or markings if bare), "
    "environment (background, props, setting), lighting (light direction, color temperature, mood), "
    "composition (framing, camera angle, number of views). Reply as JSON."
)


def cerrahi_zarf_istem(talimat, ozne):
    """Yapilandirilmis koruma zarfi: yalniz istenen bolumu degistir, geri kalan her seyi koru."""
    return (
        f"MODIFY ONLY: {talimat}. "
        "PRESERVE UNCHANGED: [identity, anatomy, palette, lighting, background]. "
        f"Keep everything else identical to image 1: the same {ozne}, composition, "
        "number of views, background and lighting. Change only what is described."
    )


def _vlm_bosalt():
    """Goru modeli (VLM) cagrisi bittiginde bellekten bosaltir (48 GB Unified Memory guvenligi)."""
    try:
        import _yorumcu
        import mlx_medya
        _yorumcu.bosalt(mlx_medya.model_sec("vision"))
    except (SystemExit, Exception):  # noqa: BLE001
        pass


def cerrahi_json_istem(kaynak, talimat, ozne="subject", gonder=None):
    """Gorseli yerel goru modeliyle 5 alanli JSON'a ayirir ve yalniz hedeflenen degisikligi yamalar.
    Goru modeli kapaliysa/basarisizsa yapilandirilmis koruma zarfina guvenle duser."""
    try:
        bolum = _referans.goru_json(kaynak, CERRAHI_ISTEM, CERRAHI_SEMA, "cerrahi_analiz", gonder=gonder, max_tokens=400)
        if not isinstance(bolum, dict) or not any(str(bolum.get(k) or "").strip() for k in ("subject", "environment", "composition")):
            return cerrahi_zarf_istem(talimat, ozne)
        spec = json.dumps({"preserve": {k: str(bolum.get(k) or "").strip() for k in CERRAHI_SEMA["required"]},
                           "modify_only": talimat}, ensure_ascii=False)
        return (
            f"JSON_EDIT_SPEC: {spec}. "
            "PRESERVE UNCHANGED: [identity, anatomy, palette, lighting, background] and every JSON field not targeted by modify_only. "
            f"MODIFY ONLY: {talimat}. Keep everything else identical to image 1: the same {ozne}, composition, "
            "number of views, background and lighting."
        )
    except (OSError, ValueError, KeyError, TypeError):
        return cerrahi_zarf_istem(talimat, ozne)
    finally:
        if gonder is None:
            _vlm_bosalt()


def k_revize(a):
    """Secili adaydan DUZENLEME ile yeni aday (r1, r2, ...). Eski aday silinmez; yonetmen ikisini karsilastirir."""
    film = _ortak.film_yolu(a.film)
    nesne, saat = getattr(a, "nesne", None), getattr(a, "saat", None)
    alan = "karakter" if a.karakter else "mekan" if a.mekan else "nesne" if nesne else "isik" if saat else ""
    if not alan:
        hata("--karakter, --mekan, --nesne veya --saat")
    ad = a.karakter or a.mekan or nesne or saat
    talimat = (a.talimat or "").strip().rstrip(".")
    if not talimat:
        hata("--talimat bos: ne degisecegini Ingilizce yazin (GUI Turkce notu cevirir)")
    kaynak = Path(a.dosya) if Path(a.dosya).exists() else film / a.dosya
    if not kaynak.exists():
        hata(f"aday dosyasi yok: {a.dosya}")
    if _referans.SAYFA_ISARETI in kaynak.name:   # birlesik sayfa butun halde edit'e gitmez; surum zinciri sayfa-panel'de
        hata("karakter sayfasi panelleri 'gorsel sayfa-panel' ile duzeltilir (yeni _r<n> surumu)")
    klasor = film / "01_bible" / "referans" / alan
    ek = {"karakter": "kart", "mekan": "plaka", "nesne": "gorunum", "isik": "isik"}[alan]
    if alan == "nesne" and "__sahne__" in kaynak.name:
        ek = "sahne"     # genis sahne karesi `__gorunum__` adini alirsa keyframe'de pano gibi kirpilir
    elif alan == "nesne" and "__iskelet__" in kaynak.name:
        ek = "iskelet"
    klasor.mkdir(parents=True, exist_ok=True)
    # f: gercek fotografin NESNE turevi (tek nesneli gorsel, pano degil: tek_gorunum kirpmaz); diger gruplar r
    on = "f" if getattr(a, "foto", False) and alan == "nesne" else "r"
    sayi = 1
    while (klasor / f"{ad}__{ek}__{on}{sayi}.png").exists():
        sayi += 1
    out = klasor / f"{ad}__{ek}__{on}{sayi}.png"
    if getattr(a, "foto", False):
        # Gercek yer/nesne fotografi: yalniz sekil ve oranlari referans al, tarife gore yeniden kur.
        prompt = (f"Using the real place or object shown in image 1 as the exact architectural reference, depict: {talimat}. "
                  "Keep its real shape, proportions and distinctive features; do not substitute another building or object.")
    else:
        if alan == "karakter":
            cont = json_oku(film / "continuity.json", {})
            tur = _karakter.karakter_turu((cont.get("characters") or {}).get(ad))
            ozne = _KARAKTER_KELIME[tur]
        else:
            ozne = "place" if alan == "mekan" else "object" if alan == "nesne" else "set"
        if getattr(a, "cerrahi", False) and not a.dry_run:
            prompt = cerrahi_json_istem(kaynak.resolve(), talimat, ozne)
        else:
            prompt = cerrahi_zarf_istem(talimat, ozne)
    calistir_motor("edit", prompt, out, 1664, 928, a.seed, [kaynak.resolve()], a.dry_run)
    print(f"aday: {out}")


REF_ALAN = {"karakter": ("characters", "karakter"), "mekan": ("locations", "mekan"), "nesne": ("objects", "nesne"),
            "saat": ("time_of_day", "isik")}
AD_RE = __import__("re").compile(r"^[a-z0-9_]{1,40}$")
IMG_MAGIC = {b"\x89PNG": "png", b"\xff\xd8\xff": "jpg", b"RIFF": "webp"}
MAX_FOTO = 15 * 1024 * 1024


def _ref_hedef(a):
    """(klasor, ad) icin --karakter/--mekan/--nesne/--saat; kimlik guvenli, klasor referans/<tur>."""
    secili = [(k, getattr(a, k, None)) for k in REF_ALAN if getattr(a, k, None)]
    if len(secili) != 1:
        hata("tam olarak biri gerekli: --karakter, --mekan, --nesne veya --saat")
    tur, ad = secili[0]
    if not AD_RE.match(ad):
        hata("kimlik yalniz kucuk harf, rakam ve alt cizgi icermeli")
    return _ortak.film_yolu(a.film), REF_ALAN[tur][1], ad


def k_kare_al(a):
    """Onayli storyboard keyframe'ini referans adayi olarak kopyalar (ozgun kare degismez)."""
    film, klasor, ad = _ref_hedef(a)
    kaynak = (film / a.kare).resolve()
    kok = (film / "03_previz" / "keyframes").resolve()
    if kok not in kaynak.parents or kaynak.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp") or not kaynak.exists():
        hata("yalniz 03_previz/keyframes altindaki kareler alinabilir")
    hedef = film / "01_bible" / "referans" / klasor / f"{ad}__kare__{kaynak.stem}{kaynak.suffix.lower()}"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if not hedef.exists():
        shutil.copy2(kaynak, hedef)
    print(f"aday: {hedef}")


def k_foto_ekle(a):
    """Gercek yer/nesne fotografini referans klasorune ekler (PNG, JPEG, WebP; en fazla 15 MB)."""
    film, klasor, ad = _ref_hedef(a)
    p = Path(a.dosya)
    veri = p.read_bytes() if p.exists() else b""
    if not veri or len(veri) > MAX_FOTO:
        hata("fotograf bos ya da 15 MB'den buyuk")
    ext = next((e for m, e in IMG_MAGIC.items() if veri.startswith(m)), None)
    if ext is None or (ext == "webp" and veri[8:12] != b"WEBP"):
        hata("yalniz PNG, JPEG veya WebP fotograf eklenebilir")
    kl = film / "01_bible" / "referans" / klasor
    kl.mkdir(parents=True, exist_ok=True)
    n = 1
    while (kl / f"{ad}__foto__{n}.{ext}").exists():
        n += 1
    (kl / f"{ad}__foto__{n}.{ext}").write_bytes(veri)
    print(f"aday: {kl / f'{ad}__foto__{n}.{ext}'}")


def k_nesne_plan(a):
    """Nesnenin hangi planlarda gorundugunu yazar (shotlist 'props'); digerlerinden cikarir. Nesne once kayitli olmali."""
    film = _ortak.film_yolu(a.film)
    if not a.nesne or not AD_RE.match(a.nesne):
        hata("--nesne kimligi gerekli")
    cont = json_oku(film / "continuity.json", {})
    if a.nesne not in (cont.get("objects") or {}):
        hata(f"nesne once kaydedilmeli (continuity.json objects.{a.nesne})")
    yol = film / "03_previz" / "shotlist.json"
    sl = json_oku(yol, {"shots": []})
    secili = [x for x in (a.planlar or "").split(",") if x.strip()]
    bilinen = {s.get("id") for s in sl.get("shots", [])}
    if [x for x in secili if x not in bilinen]:
        hata("plan bulunamadi: " + ", ".join(x for x in secili if x not in bilinen))
    shots = []
    for s in sl.get("shots", []):
        props = [p for p in (s.get("props") or []) if p != a.nesne]
        if s.get("id") in secili:
            props.append(a.nesne)
        shots.append({**{k: v for k, v in s.items() if k != "props"}, **({"props": props} if props else {})})
    shutil.copy2(yol, yol.with_name("shotlist.json.bak"))
    json_yaz(yol, {**sl, "shots": shots})
    print(f"{a.nesne}: {len(secili)} plan")


def k_onayla(a):
    film = _ortak.film_yolu(a.film)
    p = Path(a.dosya) if Path(a.dosya).exists() else film / a.dosya
    if not p.exists():
        hata(f"dosya yok: {a.dosya}")
    saat = getattr(a, "saat", None)
    alan, ad = (("characters", a.karakter) if a.karakter else ("objects", a.nesne) if getattr(a, "nesne", None)
                else ("time_of_day", saat) if saat else ("locations", a.mekan))
    if not ad:
        hata("--karakter, --mekan, --nesne veya --saat")
    import _karakter_sayfa   # karakter sayfasi: kimlik eslesmeli, 10 panel klasor icinde (yeni alan yazilmaz)
    try:
        _karakter_sayfa.kilit_denetle(film, alan, ad, p)
    except ValueError as exc:
        hata(f"karakter sayfasi kilitlenemez: {exc}")
    stres = []
    for x in a.stres or []:
        sp = Path(x) if Path(x).exists() else film / x
        if not sp.exists():
            hata(f"stres karesi yok: {x}")
        stres.append(str(sp.resolve().relative_to(film)))
    cont_yol = film / "continuity.json"
    with _ortak.dosya_kilidi(cont_yol):
        cont = json_oku(cont_yol, {})
        grup = dict(cont.get(alan) or {})
        kayit = _ortak.sureklilik_sozluk(grup.get(ad))  # duz metin kayit sozluge doner, tarif korunur
        kayit["ref"] = str(p.resolve().relative_to(film))
        kayit["kaynak"] = getattr(a, "kaynak", None) or "yonetmen"   # yonetmen onayi eski "otomatik" kaydi ezer
        # SK-9 EK: yeni referans kilitlendiginde eski bayatlik bayraklari temizlenir
        kayit.pop("ref_bayat", None)
        kayit.pop("ref_bayat_neden", None)
        if stres:
            kayit["stres"] = stres
        cont = {**cont, alan: {**grup, ad: kayit}}
        json_yaz(cont_yol, cont)
    print(f"continuity.json {alan}.{ad}.ref = {kayit['ref']}")
    import _gramer
    _gramer.yazdir(_gramer.stres_uyarilari({alan: {ad: kayit}}))


# ------------------------------------------------------------------ keyframe: referanstan duzenleme
GRAFIK_ISARET = (
    "motion graphic", "motion graphics", "grafik tasarım", "grafik tasarim",
    "düz grafik", "duz grafik", "flat graphic", "flat vector", "vektörel", "vektorel",
    "teknik pafta", "technical board", "technical drawing", "technical drafting",
    "wireframe", "tel kafes", "hairline grid", "hairline ızgara", "hairline izgara",
    "swiss grid", "orthographic", "isometric", "izometrik", "infographic", "infografik",
    "sıfır fotogerçekçi", "sifir fotogercekci", "zero photorealistic", "fotogerçekçi değil",
    "fotogercekci degil", "non-photorealistic",
)
_GRAFIK_KENDI_OLUMSUZ = frozenset({
    "sıfır fotogerçekçi", "sifir fotogercekci", "zero photorealistic",
    "fotogerçekçi değil", "fotogercekci degil", "non-photorealistic",
})
_OLUMSUZ_ONCE = re.compile(r"\b(?:no|not|without|avoid|never|zero|non|yasak)\W*$")
_OLUMSUZ_SONRA = re.compile(r"^\W*(?:olmasın|olmasin|yok|değil|degil|kullanma|istemiyorum|hariç|haric|yasak)\b")
_YAKIN_KADRAJ_RE = re.compile(
    r"\b(?:ecu|cu|mcu)\b|close[\s-]?up|extreme\s+close|medium\s+close|"
    r"yakin|yakın|cok[\s_]?yakin|çok[\s_]?yakın|detay|detail\s+shot|insert|macro",
    re.IGNORECASE,
)
_HAREKETLI_AKSIYON_RE = re.compile(
    r"\b(?:chas(?:e|es|ing)|run(?:s|ning)?|leap(?:s|ing)?|jump(?:s|ing)?|fl(?:y|ies|ying)|"
    r"pounc(?:e|es|ing)|sprint(?:s|ing)?|dash(?:es|ing)?|mid-?air|airborne|"
    r"swim(?:s|ming)?|div(?:e|es|ing)|fall(?:s|ing)?|lung(?:e|es|ing))\b|"
    r"\b(?:koval|koş|kos|zıpla|zipla|uç|uc)",
    re.IGNORECASE,
)


def _grafik_ifade_var(metin):
    """Olumsuzlanan ('no motion graphics', 'grafik yok') eslesmeleri eler."""
    for k in GRAFIK_ISARET:
        if k not in metin:
            continue
        if k in _GRAFIK_KENDI_OLUMSUZ:
            return True
        bas = 0
        while True:
            idx = metin.find(k, bas)
            if idx == -1:
                break
            once = metin[max(0, idx - 28):idx]
            sonra = metin[idx + len(k):idx + len(k) + 24]
            if not _OLUMSUZ_ONCE.search(once) and not _OLUMSUZ_SONRA.search(sonra):
                return True
            bas = idx + len(k)
    return False


def _brief_olumlu_satirlar(brief_metin):
    """Brief'teki yasak/kacinilacak satirlarini grafik algilamasindan cikarir."""
    return "\n".join(
        s for s in (brief_metin or "").splitlines()
        if not any(y in s.lower() for y in ("yasak", "kaçınılacak", "kacinilacak"))
    )


def grafik_niyet_mi(shot, cont=None, brief_metin=""):
    """Plan, niyet, continuity veya brief grafik tasarim / motion graphic / teknik cizim ise True."""
    if str((shot or {}).get("engine") or "").strip().lower() == "kod":
        return True
    cont = cont or {}
    parcalar = [
        ((shot or {}).get("niyet") or {}).get("soz", ""),
        (shot or {}).get("start_state", ""),
        (shot or {}).get("action", ""),
        (shot or {}).get("notes_tr", ""),
        (shot or {}).get("purpose", ""),
        cont.get("capture_lock", ""),
        _brief_olumlu_satirlar(brief_metin),
    ]
    loc = (shot or {}).get("location")
    if loc:
        parcalar.append(_ortak.sureklilik_tarifi((cont.get("locations") or {}).get(loc, "")))
        loc_v = (cont.get("locations") or {}).get(loc)
        if isinstance(loc_v, dict):
            parcalar.append(str(loc_v.get("tr") or ""))
    for pr in (shot or {}).get("props") or []:
        parcalar.append(_ortak.sureklilik_tarifi((cont.get("objects") or {}).get(pr, "")))
        pr_v = (cont.get("objects") or {}).get(pr)
        if isinstance(pr_v, dict):
            parcalar.append(str(pr_v.get("tr") or ""))
    metin = " ".join(str(p) for p in parcalar if p).lower()
    return _grafik_ifade_var(metin)


def _yakin_kadraj_mi(shot):
    """Plan yakin/cok-yakin/detay kadraj mi (genis mekan plakasi kadraji kilitlemesin diye)."""
    metin = f"{(shot or {}).get('size') or ''} {(shot or {}).get('angle') or ''}"
    return bool(_YAKIN_KADRAJ_RE.search(metin))


def _hareketli_aksiyon_mi(shot):
    """Plan kosma/kovalamaca/sicrama/ucma gibi aktif hareket mi (ayakta durma cumlesi dondurmasin)."""
    metin = " ".join(str((shot or {}).get(k) or "") for k in ("start_state", "action", "move"))
    return bool(_HAREKETLI_AKSIYON_RE.search(metin))


def _isik_mekandan_mi(isik_yol, mekan_yol):
    """Isik referansi, mekan plakasindan edit ile mi turetilmis (yan JSON `girdiler`)?"""
    if not isik_yol or not mekan_yol:
        return False
    yan = Path(str(isik_yol) + ".json")
    if not yan.exists():
        return False
    veri = json_oku(yan, {})
    if veri.get("islem") != "edit":
        return False
    hedef = Path(mekan_yol).resolve()
    for g in veri.get("girdiler") or []:
        gp = Path(g)
        if gp.name == hedef.name or (gp.exists() and gp.resolve() == hedef):
            return True
    return False


def _isik_baska_mekandan_mi(isik_yol, mekan_yol):
    """Isik referansi bir mekan plakasindan edit ile turetilmisse ve bu plan farkli bir mekandaysa
    (ya da mekani yoksa) True: yabanci mekanin binalari/duvarlari bu kareye sizmamali."""
    if not isik_yol:
        return False
    yan = Path(str(isik_yol) + ".json")
    if not yan.exists():
        return False
    veri = json_oku(yan, {})
    if veri.get("islem") != "edit" or not (veri.get("girdiler") or []):
        return False
    if mekan_yol is None:
        return True
    return not _isik_mekandan_mi(isik_yol, mekan_yol)


_DENIZ_ACIK_RE = re.compile(r"\b(?:open\s+sea|open\s+water|ocean|sea|waves?|acik\s+deniz|açık\s+deniz|deniz|okyanus|dalga)\w*\b", re.IGNORECASE)
_KAPALI_SEHIR_MEKAN_RE = re.compile(
    r"\b(?:cabin|kamara|room|oda|interior|street|sokak|alley|city|cityscape|sehir|şehir|town|village|galata|tower|kule|office|ofis|kitchen|mutfak|hold|ambar|wharf|shipyard|tersane)\w*\b",
    re.IGNORECASE,
)


_FARKLI_MEKAN_RE = re.compile(
    r"\b(?:open\s+sea|open\s+water|ocean|sea|waves?|acik\s+deniz|açık\s+deniz|deniz|okyanus|dalga|"
    r"forest|woods|orman|desert|col|çöl|mountain|dag|dağ|cave|magara|mağara|street|sokak|alley|"
    r"city|cityscape|sehir|şehir|town|village|galata|cabin|kamara|room|oda|office|ofis|kitchen|mutfak|"
    r"hold|ambar|wharf|shipyard|tersane|deck|guverte|güverte)\w*\b",
    re.IGNORECASE,
)


def _yedek_planla_uyumlu_mu(shot, cont, grup, eid):
    """Tekil kilitli mekan/saat yedeginin bagsiz plana guvenle uyup uymadigini denetler.
    Coklu kimlikli gruplarda ASLA yedek kullanilmaz; celisen mekan/saat sizdirilmaz."""
    tablo = (cont or {}).get(grup) if isinstance((cont or {}).get(grup), dict) else {}
    if len(tablo) != 1 or eid not in tablo:
        return False
    kayit = tablo[eid]
    bilgi = _plan_bagla.plan_metinleri(shot)
    shot_metin = bilgi["tam"]
    if not shot_metin.strip():
        return True
    tr_m, en_m = _plan_bagla._kayit_metni(kayit)
    hedef_metin = f"{str(eid).replace('_', ' ')} {tr_m} {en_m}"
    shot_toks = [w for w in bilgi["tokenler"] if w not in _plan_bagla.GENEL_SOZCUKLER and len(w) >= 3]
    hedef_toks = [w for w in _plan_bagla._token_listesi(hedef_metin) if w not in _plan_bagla.GENEL_SOZCUKLER and len(w) >= 3]
    if grup == "locations":
        if _plan_bagla.acik_deniz_plani_mi(shot_metin) and _plan_bagla.rihtim_veya_guverte_mekani_mi(eid, kayit):
            return False
        if _DENIZ_ACIK_RE.search(shot_metin) and _KAPALI_SEHIR_MEKAN_RE.search(hedef_metin) and not _DENIZ_ACIK_RE.search(hedef_metin):
            return False
        if _KAPALI_SEHIR_MEKAN_RE.search(shot_metin) and _DENIZ_ACIK_RE.search(hedef_metin) and not _KAPALI_SEHIR_MEKAN_RE.search(hedef_metin):
            return False
        if _FARKLI_MEKAN_RE.search(shot_metin):
            return any(_plan_bagla._token_var(ht, shot_toks) for ht in hedef_toks)
        return True
    if grup == "time_of_day":
        for ana, zitlar in _plan_bagla._SAAT_CELISKI.items():
            if _plan_bagla._token_var(ana, hedef_toks) and any(_plan_bagla._token_var(z, shot_toks) for z in zitlar):
                return False
        return True
    return False


_SABLON_KURAL_ISARET = (
    "e.g.",
    "lock character",
    "all doors, wheels",
    "unintended welding sparks",
    "never posing at the camera unless",
)


def _sablon_kural_mi(metin):
    """templates/continuity.json icindeki dokunulmamis talimat sablonu mu?"""
    k = str(metin or "").lower()
    return any(s in k for s in _SABLON_KURAL_ISARET)


def _gorsel_kurallar_metni(cont, karakterler, insansiz=False):
    """continuity.json `gorsel_kurallar` alanini karakter turlerine uygun tek metne cevirir.
    Karaktersiz/insansiz planlarda `bakis_yonu` ve `anatomi` atlanir; sablon talimat metinleri sizdirilmaz."""
    gk = (cont or {}).get("gorsel_kurallar")
    if not gk:
        return ""
    kar_var = bool(karakterler) and not insansiz
    parcalar = []
    if isinstance(gk, dict):
        anatomi = gk.get("anatomi")
        if anatomi and kar_var and not _sablon_kural_mi(anatomi):
            kural = _karakter.anatomi_kurali(cont, karakterler, anatomi)
            if kural and not _sablon_kural_mi(kural):
                parcalar.append(kural.strip().rstrip("."))
        for k, v in gk.items():
            if k == "anatomi" or not v:
                continue
            if k == "bakis_yonu" and not kar_var:
                continue
            if isinstance(v, str) and v.strip() and not _sablon_kural_mi(v):
                parcalar.append(v.strip().rstrip("."))
            elif isinstance(v, list):
                parcalar.extend(
                    str(x).strip().rstrip(".") for x in v
                    if str(x or "").strip() and not _sablon_kural_mi(x)
                )
    elif isinstance(gk, list):
        parcalar.extend(
            str(x).strip().rstrip(".") for x in gk
            if str(x or "").strip() and not _sablon_kural_mi(x)
        )
    elif isinstance(gk, str) and gk.strip() and not _sablon_kural_mi(gk):
        parcalar.append(gk.strip().rstrip("."))
    return ". ".join(p for p in parcalar if p)


def _film_kilitli_yedek(film, cont, grup):
    """continuity.json'da diskte mevcut onayli `ref` dosyasi olan (id, ref) ciftleri."""
    sonuc = []
    for eid, kayit in ((cont or {}).get(grup) or {}).items():
        r = _ortak.sureklilik_ref(kayit)
        if r and (film / r).is_file():
            sonuc.append((eid, r))
    return sonuc


def _baglam_tarifi(cont, grup, kimlik):
    """continuity kimligi -> tarif (kimlik kayitsizsa kimligin kendisi). Isteme `stormy_sea` degil tarif girer."""
    if not kimlik:
        return ""
    return _ortak.sureklilik_tarifi(((cont or {}).get(grup) or {}).get(kimlik)) or kimlik


INSAN_YASAK = ("insan", "kisi", "kişi", "people", "person", "human", "figur", "figür")
def insan_yasak_mi(brief_metin):
    """Brief'in yasaklar satiri insan/kisi/figur iceriyorsa True (insansiz film)."""
    for satir in (brief_metin or "").splitlines():
        if "yasak" in satir.lower() and ":" in satir:
            deger = satir.split(":", 1)[1].lower()
            if any(k in deger for k in INSAN_YASAK):
                return True
    return False


_YER_TUTUCU_START = frozenset({
    "establish the place and the scale",
    "establish the place and scale",
    "establish the scene",
    "establishing shot",
})


_KADRAJ_SOZCUK_RE = re.compile(
    r"\b(?:extreme\s+wide\s+shot|extreme\s+close-?up|medium\s+close-?up|wide\s+shot|medium\s+shot|close-?up|"
    r"establishing\s+shot|low\s+angle|high\s+angle|eye\s+level|bird'?s[- ]eye|dutch\s+angle)\b",
    re.IGNORECASE,
)


def _capture_lock_temizle(metin):
    """capture_lock icindeki plan-bazli kadraj/aci sozcuklerini (Extreme wide shot vb.) temizler."""
    parcalar = [p.strip() for p in str(metin or "").split(",") if p.strip()]
    temiz = [p for p in parcalar if not _KADRAJ_SOZCUK_RE.search(p)]
    return ", ".join(temiz)


def _start_state_gecerli(deger):
    """Bos veya sablon yer tutucu ('establish the place and the scale') ise '' doner."""
    s = str(deger or "").strip()
    if not s or s.rstrip(". ").lower() in _YER_TUTUCU_START:
        return ""
    return s


def plan_tohumu(film_slug, shot_id, base=42):
    """Film + plan kimliginden deterministik tohum (farkli filmler/planlar ayni 42 karesini tekrarlamasin)."""
    ham = hashlib.sha256(f"{film_slug}:{shot_id}:{base}".encode("utf-8")).digest()
    return 100 + (int.from_bytes(ham[:4], "big") % 900000)


def kare_sahnesi(shot, hangi, cont=None, film=None):
    """Keyframe sahne metni. baslangic: gecerli start_state (+ tekrar etmeyen poz/sahneleme action'i) + baglam;
    yer tutucu veya bos start_state durumunda 3 bloklu [KARAKTER/NESNE] + [MEKAN/ISIK] + [AKSIYON/BASLIK] kurulur."""
    boyut, aci = shot.get("size"), shot.get("angle")
    isik = shot.get("lighting") or shot.get("light")
    dna_parca = ""
    if film is not None:
        s_dna = shot if shot.get("lighting") else {**shot, "lighting": shot.get("light") or ""}
        dna_parca = _look_dna.dna_prompt_parca(film, s_dna)
    ham_mood = str(shot.get("mood") or "").strip()
    mood = "" if ham_mood.rstrip(".,;:!? ").lower() in ("", "yok", "none", "n/a", "null", "-") else ham_mood
    baglam = [_baglam_tarifi(cont, "locations", shot.get("location")),
              _baglam_tarifi(cont, "time_of_day", shot.get("time")), dna_parca or isik, mood]
    durum_metin = _asset_state.durum_ozeti(film, shot, cont)
    if durum_metin:
        baglam.append(durum_metin)
    yerlesim_metin = _asset_state.spatial_layout_ozeti(cont, shot.get("location", ""))
    if yerlesim_metin:
        baglam.append(yerlesim_metin)
    if hangi == "bitis":
        if not shot.get("end_prompt") and shot.get("niyet"):
            hata(f"{shot.get('id')}: kartta Ingilizce hedef ya da bitis durumu yok, bitis istemi kurulamadi. "
                 f"'niyet duzelt <film> {shot.get('id')} \"<neye/nereye vardigi>\"' ile tamamla "
                 "ya da shotlist'e elle 'end_prompt' yaz")
        if not shot.get("end_prompt"):
            hata(f"{shot.get('id')}: end_prompt yok; bitis karesi icin once 'niyet yaz' ile karti yazin")
        parcalar = [boyut, aci, shot["end_prompt"], *baglam]
    else:
        ss = _start_state_gecerli(shot.get("start_state"))
        if ss:
            if boyut or aci:
                ss = re.sub(
                    r"^(?:extreme\s+wide|wide|medium\s+close-?up|medium|close-?up|extreme\s+close-?up)\s+shot\s+from\s+[^,]+?\s+capturing\s+",
                    "",
                    ss,
                    flags=re.IGNORECASE,
                ).strip()
            act = str(shot.get("action") or "").strip()
            ek_act = act if (len(act.split()) >= 2 and act.lower() not in ss.lower()) else ""
            parcalar = [boyut, aci, ss, ek_act, *baglam]
        else:
            act = str(shot.get("action") or "").strip()
            if not act:
                ozne_parca = []
                for c in shot.get("characters") or []:
                    t = _ortak.sureklilik_tarifi(((cont or {}).get("characters") or {}).get(c)).strip().rstrip(".")
                    if t:
                        ozne_parca.append(t)
                for pr in shot.get("props") or []:
                    t = _ortak.sureklilik_tarifi(((cont or {}).get("objects") or {}).get(pr)).strip().rstrip(".")
                    if t:
                        ozne_parca.append(t)
                baslik = str(shot.get("purpose") or shot.get("notes_tr") or "").strip()
                act = ", ".join(x for x in ("; ".join(ozne_parca), baslik) if x)
            parcalar = [boyut, aci, shot.get("move") and f"camera {shot['move']}", act, *baglam]
    metin = ", ".join(x for x in parcalar if x)
    # SK-5 & SK-5 P2: Doruk eylem anlari korunur; baslangic karesine end_prompt/end_state asla sizmaz
    eylem_alanlari = (
        ("end_prompt", "end_state", "purpose", "notes_tr", "kaynak_satir", "action")
        if hangi == "bitis"
        else ("purpose", "notes_tr", "kaynak_satir", "action", "start_state")
    )
    eylem_kaynak = " ".join(str(shot.get(k) or "") for k in eylem_alanlari if shot.get(k))
    metin, _ = _prompt_zengin.eylem_koru(metin, eylem_kaynak)
    return metin


def acilis_zengin_sahnesi(s, s_etkin, cont, film):
    """Taze zengin kayittan acilis karesi metni (I6): zengin kadraj + yalniz baslangic durumu (start_state ya da acilis
    karakterleri/nesneleri) + zengin ortam ve isik + durum/yerlesim + kalite. Eylem degisimi girmez. Film duzeyi yedek
    mekan/saat kullanildiysa zengin ortam/isik yerine kurucu baglami girer. Kayit yoksa ''."""
    acilis = _prompt_zengin.acilis_bolumleri(_prompt_zengin.taze_kayit(film, s, cont))
    if not acilis:
        return ""
    ss = _start_state_gecerli(s_etkin.get("start_state"))
    if ss:
        ozne = [ss]
    else:
        gruplar = (("characters", s_etkin.get("start_characters") or s_etkin.get("characters") or []),
                   ("objects", s_etkin.get("props") or []))
        ozne = [t for grup, idler in gruplar for i in idler
                if (t := _ortak.sureklilik_tarifi(((cont or {}).get(grup) or {}).get(i)).strip().rstrip("."))]
    yedek = (s_etkin.get("location"), s_etkin.get("time")) != (s.get("location"), s.get("time"))
    if yedek:
        s_dna = s_etkin if s_etkin.get("lighting") else {**s_etkin, "lighting": s_etkin.get("light") or ""}
        ortam = [_baglam_tarifi(cont, "locations", s_etkin.get("location")),
                 _baglam_tarifi(cont, "time_of_day", s_etkin.get("time")),
                 _look_dna.dna_prompt_parca(film, s_dna) or s_etkin.get("lighting") or s_etkin.get("light")]
    else:
        ortam = [acilis["environment"], acilis["lighting_atmosphere"]]
    durum = [_asset_state.durum_ozeti(film, s_etkin, cont),
             _asset_state.spatial_layout_ozeti(cont, s_etkin.get("location", ""))]
    parca = [acilis["kadraj"], *ozne, *ortam, *durum, acilis["image_quality"]]
    metin = " ".join(p if p.endswith((".", "!", "?")) else p + "." for p in (str(x or "").strip() for x in parca) if p)
    eylem_kaynak = " ".join(
        str(s_etkin.get(k) or "") for k in ("purpose", "notes_tr", "kaynak_satir", "action", "start_state")
        if s_etkin.get(k)
    )
    metin, _ = _prompt_zengin.eylem_koru(metin, eylem_kaynak)
    return metin


def varsayilan_hangi(shot):
    """Kartta iki_kare varsa 'ikisi', aksi halde (kartsiz dahil) 'baslangic'."""
    kart = shot.get("niyet")
    if kart and _tarif.tur_var_mi(kart.get("plan_turu")) and _tarif.tarif(kart["plan_turu"])["iki_kare"]:
        return "ikisi"
    return "baslangic"


def _yan_json_alan_ekle(out, alanlar):
    """Keyframe yan .json dosyasina (varsa) ekstra alanlari ekler; calistir_motor imzasini bozmaz."""
    if not alanlar:
        return
    yan = Path(str(out) + ".json")
    if not yan.is_file():
        return
    veri = json_oku(yan, {}) or {}
    if not isinstance(veri, dict):
        return
    veri.update(alanlar)
    yan.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")


def _yan_json_uyari_ekle(out, uyarilar):
    """Keyframe yan .json dosyasina (varsa) uyarilar listesini ekler; calistir_motor imzasini bozmaz."""
    if not uyarilar:
        return
    yan = Path(str(out) + ".json")
    if not yan.is_file():
        return
    veri = json_oku(yan, {}) or {}
    if not isinstance(veri, dict):
        return
    mevcut = list(veri.get("uyarilar") or [])
    for u in uyarilar:
        if u not in mevcut:
            mevcut.append(u)
    veri["uyarilar"] = mevcut
    yan.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")


def k_kare(a):
    film = _ortak.film_yolu(a.film)
    sl = json_oku(film / "03_previz" / "shotlist.json")
    cont = json_oku(film / "continuity.json", {})
    s = next((x for x in sl.get("shots", []) if x["id"] == a.shot), None)
    if not s:
        hata(f"shot yok: {a.shot}")
    # SK-9 EK: bayat prompt veya kilitli ref_bayat varsa --zorla olmadan uretimi engelle
    bayat_durum = _plan_bagla.plan_bayatlik_durumu(film, s, cont)
    if bayat_durum["prompt_bayat"] or bayat_durum["ref_bayat"]:
        zorla_bayrak = bool(getattr(a, "zorla", False))
        eski_dry_inceleme = (
            bool(getattr(a, "dry_run", False))
            and not hasattr(a, "zorla")
            and not bayat_durum["ref_bayat"]
            and (s.get("prompt_zengin") or {}).get("bayat") is not True
        )
        engel_mesaj = _plan_bagla.bayat_engel_mesaji(bayat_durum)
        if not zorla_bayrak and not eski_dry_inceleme:
            hata(engel_mesaj)
        if zorla_bayrak:
            print(f"UYARI (--zorla): {engel_mesaj}")
    roller = s.get("ref_roles") or {}
    loc_bagli = bool(str(s.get("location") or "").strip())
    loc = s.get("location")
    acik_deniz_yalitildi = False
    shot_kaynak_metin = _plan_bagla.plan_metinleri(s)["tam"]
    if loc and _plan_bagla.acik_deniz_plani_mi(shot_kaynak_metin):
        if _plan_bagla.rihtim_veya_guverte_mekani_mi(loc, (cont.get("locations") or {}).get(loc)):
            print(f"UYARI: {s['id']}: acik deniz planinda '{loc}' mekani yalitildi (rihtim/guverte sizintisi engellendi).")
            loc = ""
            loc_bagli = False
            acik_deniz_yalitildi = True
    if not loc:
        kilitli_loc = _film_kilitli_yedek(film, cont, "locations")
        if len(kilitli_loc) == 1 and _yedek_planla_uyumlu_mu(s, cont, "locations", kilitli_loc[0][0]):
            loc = kilitli_loc[0][0]
    loc_desc = _baglam_tarifi(cont, "locations", loc)
    zaman_bagli = bool(str(s.get("time") or "").strip())
    zaman = s.get("time")
    if not zaman:
        kilitli_saat = _film_kilitli_yedek(film, cont, "time_of_day")
        if len(kilitli_saat) == 1 and _yedek_planla_uyumlu_mu(s, cont, "time_of_day", kilitli_saat[0][0]):
            zaman = kilitli_saat[0][0]
    zr = _ortak.sureklilik_ref((cont.get("time_of_day") or {}).get(zaman)) if zaman else None
    lr = _ortak.sureklilik_ref((cont.get("locations") or {}).get(loc)) if loc else None
    isik_yol = (film / zr) if (zr and (film / zr).exists()) else None
    mekan_yol = (film / lr) if (lr and ((film / lr).is_file() or getattr(a, "dry_run", False))) else None
    if lr and mekan_yol is None:
        print(f"UYARI: {loc} mekan referans dosyasi diskte bulunamadi ({lr}); mekan plakasi olmadan devam ediliyor.")
    yakin = _yakin_kadraj_mi(s)
    hareketli = _hareketli_aksiyon_mi(s)
    isik_mekandan = _isik_mekandan_mi(isik_yol, mekan_yol)
    isik_yabanci_mekan = _isik_baska_mekandan_mi(isik_yol, mekan_yol)
    w, h = _ortak.kare_boyutu(s.get("aspect") or s.get("aspect_ratio") or sl.get("aspect") or sl.get("aspect_ratio") or "16:9")
    brief_p = film / "00_brief" / "brief.md"
    brief_metin = brief_p.read_text(encoding="utf-8") if brief_p.exists() else ""
    grafik = grafik_niyet_mi(s, cont, brief_metin)
    if a.mod == "eskiz":
        stil = ("rough graphite pencil storyboard sketch, loose confident lines, grey tones, simple shading, no color, "
                "film storyboard panel")
    elif grafik:
        stil = "flat 2D editorial motion graphic design frame, crisp vector lines, clean geometry, no photorealism"
    else:
        stil = "photographic film still, natural light, realistic anatomy"
    etkin_donem = _etkin_donem(film, cont)
    look_parcalar = [
        _capture_lock_temizle(cont.get("capture_lock")),
        str(cont.get("grade_lock") or "").strip().rstrip("."),
        etkin_donem,
    ]
    look = ", ".join(p for p in look_parcalar if p)
    if a.mod == "eskiz" or grafik:
        look = ""
    kf_negatif = "" if (a.mod == "eskiz" or grafik) else keyframe_negatif(film, cont, shot=s)
    kl = film / "03_previz" / "keyframes"
    hangi = a.hangi or varsayilan_hangi(s)
    setler = [("baslangic", "")] * (hangi != "bitis") + [("bitis", "__bitis")] * (hangi != "baslangic")
    s_etkin = {
        **s,
        **({"location": ""} if acik_deniz_yalitildi else ({"location": loc} if loc else {})),
        **({"time": zaman} if zaman else {}),
    }
    dna_film = None if (a.mod == "eskiz" or grafik) else film
    sahneler = {ne: kare_sahnesi(s_etkin, ne, cont, film=dna_film) for ne, _ in setler}   # bitis istemi bossa hicbir kare uretilmeden durur
    if dna_film is not None and "baslangic" in sahneler:
        # Taze zengin prompt: acilis karesi yalniz baslangic durumunu cizer (I6); eylem, kamera hareketi, Avoid ve kilit
        # satiri girmez. Kimlik referanslari, gorsel_kurallar ve goz kapisi asagida aynen kurulur.
        zengin = acilis_zengin_sahnesi(s, s_etkin, cont, film)
        if zengin:
            sahneler["baslangic"] = zengin.rstrip(" .")
    baslangic_cikti = None
    for ne, sonek in setler:
        aktif_kar = (s.get("start_characters") if ne == "baslangic" else s.get("end_characters")) or s.get("characters") or []
        aktif_props = list(s.get("props") or [])
        bagsiz_plan = not aktif_kar and not aktif_props and not loc_bagli and not zaman_bagli
        kare_uyarilari = []
        if acik_deniz_yalitildi:
            kare_uyarilari.append("acik deniz planinda rihtim/guverte mekan referansi yalitildi")
        if bagsiz_plan:
            kare_uyarilari.append("plan kimliklere bagli degil")
            print(f"UYARI: {s['id']}: plan kimliklere bagli degil")
        refler, adlar, sayilar = [], [], {t: 0 for t in _karakter.TURLER}
        coklu_pano = False
        glb_kilitli = False
        if ne == "bitis":
            acilis_yol = None
            if s.get("keyframe") and (film / s["keyframe"]).is_file():
                acilis_yol = film / s["keyframe"]
            elif baslangic_cikti and Path(baslangic_cikti).is_file():
                acilis_yol = Path(baslangic_cikti)
            if acilis_yol is not None:
                refler.append(acilis_yol)
                adlar.append(
                    "the exact opening frame of this continuous shot in image 1 "
                    "(lock the exact same camera angle, lens, horizon line, and subject orientation from image 1; "
                    "change ONLY the action/effect to reach the end state without rotating or flipping the subject)"
                )
        for c in aktif_kar:
            kayit_c = (cont.get("characters") or {}).get(c)
            tur = _karakter.karakter_turu(kayit_c)
            sayilar[tur] += 1
            tarif_c = _ortak.sureklilik_tarifi(kayit_c).strip().rstrip(".")
            r = _ortak.sureklilik_ref(kayit_c)
            if r:
                tek = _referans.yuz_kirp(film / r) if (yakin and tur == "insan") else _referans.tek_gorunum(film / r)
                refler.append(tek)
                if any(i in Path(tek).name for i in _referans.PANO_ISARETLERI) and not Path(tek).stem.endswith(("__tek", "__yuz")):
                    coklu_pano = True
                rol = roller.get(c, "close-up face identity reference" if Path(tek).stem.endswith("__yuz") else "identity reference")
                adlar.append(f"the {_karakter.KELIME[tur][0]} from image {len(refler)} ({c}; {rol})"
                             + (f", {tarif_c}" if tarif_c else ""))
            else:
                print(f"UYARI: {c} icin onayli karakter karti yok; kimlik kayabilir (gorsel.py karakter).")
                adlar.append(f"the {_karakter.KELIME[tur][0]} ({tarif_c or c})")
        for pr in aktif_props:
            kayit_p = (cont.get("objects") or {}).get(pr)
            tarif_p = _ortak.sureklilik_tarifi(kayit_p).strip().rstrip(".")
            glb_rel = kayit_p.get("glb") if isinstance(kayit_p, dict) else None
            glb_yol = (film / glb_rel) if (glb_rel and (film / glb_rel).is_file()) else None
            r = _ortak.sureklilik_ref(kayit_p)
            if glb_yol and ne == "baslangic":
                import _glb_kamera
                sira = next((idx for idx, x in enumerate(sl.get("shots") or []) if x.get("id") == s["id"]), 0)
                cam = _glb_kamera.kamera_acisi_coz(s.get("size"), s.get("angle"), sira=sira)
                aci_dir = kl / "_glb" / f"{s['id']}__{pr}"
                try:
                    aci_png = _glb_kamera.glb_acilar_render(glb_yol, [cam], aci_dir, width=w, height=h)[0]
                    refler.append(aci_png)
                    glb_idx = len(refler)
                    kart = _yapi.kart_metni(_yapi.kart_oku(kayit_p))
                    detay = "; ".join(x for x in (
                        "exact 3D geometry and camera-angle reference — preserve this exact silhouette, orientation and proportions; "
                        "relight and blend realistically into the scene",
                        tarif_p,
                        f"structure: {kart}" if kart else "",
                    ) if x)
                    adlar.append(f"the object from image {glb_idx} ({pr}; {detay})")
                    if r and (film / r).is_file():
                        refler.append(_referans.tek_gorunum(film / r))
                        renk_idx = len(refler)
                        adlar.append(
                            f"the color and surface reference for {pr} from image {renk_idx} ("
                            "exact color, surface material, headlight/bumper placement and visual detail reference — "
                            f"apply exact colors and details from image {renk_idx} onto the exact 3D silhouette and "
                            f"camera angle of image {glb_idx}; do NOT invent extra parts or move headlights)"
                        )
                    glb_kilitli = True
                    continue
                except _glb_kamera.GlbHatasi as exc:
                    print(f"UYARI: {pr} GLB kamera renderi basarisiz ({exc}); 2D referansa dusuluyor.")
            if r:
                refler.append(_referans.tek_gorunum(film / r))   # pano nesneyi dev boyutta kopyalatiyordu
                kart = _yapi.kart_metni(_yapi.kart_oku(kayit_p))
                detay = "; ".join(x for x in ("exact shape reference", tarif_p, f"structure: {kart}" if kart else "") if x)
                adlar.append(f"the object from image {len(refler)} ({pr}; {detay})")
            else:
                print(f"UYARI: {pr} icin onayli nesne referansi yok; sekil kayabilir (gorsel.py nesne).")
                if tarif_p:
                    adlar.append(f"the object ({pr}; {tarif_p})")
        isik_no, mekan_ekli = None, False
        if isik_yabanci_mekan:
            kare_uyarilari.append("isik referansi baska bir mekan plakasindan uretilmis; mekan sizintisini onlemek icin keyframe girdisine alinmadi")
        if yakin:
            if isik_yol and not isik_mekandan and not isik_yabanci_mekan:
                refler.append(isik_yol)
                isik_no = len(refler)
        elif isik_mekandan:
            refler.append(isik_yol)       # mekan plakasindan yeniden isiklanmis tek genis plaka: cift genis plaka gonderilmez
            mekan_ekli = True
        else:
            if isik_yol and not isik_yabanci_mekan:
                refler.append(isik_yol)
                isik_no = len(refler)
            if mekan_yol:
                refler.append(mekan_yol)
                mekan_ekli = True
        plan_insansiz = bool(s.get("insan_yok")) or "no people" in str(s.get("kacinilacaklar_en") or "").lower()
        insansiz = (insan_yasak_mi(brief_metin) or plan_insansiz) and not aktif_kar
        kurallar = _gorsel_kurallar_metni(cont, aktif_kar, insansiz=insansiz)
        # Faz 1.5f: kayit disi esya (cadir, tente, tabela, pano, eldeki esya) kareye sizmasin; kayitli olanlar haric
        kurallar = ". ".join(x for x in (kurallar.rstrip(" ."), _kayitsiz_esya.yasak_cumlesi(cont)) if x)
        rel_scale = str(s.get("relative_scale") or "").strip().rstrip(".")
        sahne = sahneler[ne]
        kadraj_etiket = ", ".join(x for x in (s.get("size"), s.get("angle")) if x)
        baslangic_tohum = a.seed if a.seed is not None else plan_tohumu(film.name, s["id"])
        for i in range(a.aday):
            seed = baslangic_tohum + i
            out = kl / f"{s['id']}__{'eskiz' if a.mod == 'eskiz' else 'ref'}__s{seed}{sonek}.png"
            _kare_uret(
                a, out, sahne, seed,
                (refler, adlar, roller, loc_desc, mekan_ekli, isik_no),
                (w, h, stil),
                grafik=grafik, insansiz=insansiz,
                loc_id=loc, sayilar=sayilar, coklu_pano=coklu_pano,
                yakin_kadraj=yakin, hareketli=hareketli,
                look=look, kurallar=kurallar, relative_scale=rel_scale,
                yeni_kadraj=(ne == "baslangic" and not glb_kilitli), kadraj_etiket=kadraj_etiket,
                negatif=kf_negatif,
            )
            if not getattr(a, "dry_run", False):
                if kare_uyarilari:
                    _yan_json_uyari_ekle(out, kare_uyarilari)
                if ne == "baslangic":
                    _yan_json_alan_ekle(out, {"girdi_imzasi": _plan_bagla.keyframe_girdi_imzasi(s, cont)})
            if ne == "baslangic" and baslangic_cikti is None:
                baslangic_cikti = out
            print(f"keyframe adayi: {out}")
    ipucu = ("Ajan kurali: adaylari Read ile ac ve incele (el/parmak, eklem, yuz, referansa benzerlik). Kusurlu bolge icin "
             "'gorsel.py duzelt --bolge', ekranlar icin 'gorsel.py ekran'. Secilen: shotlist 'keyframe' alanina.")
    if hangi != "baslangic":
        ipucu += " Secilen bitis karesi: shotlist 'end_keyframe' alanina."
    print(ipucu)


def _kare_uret(a, out, sahne, seed, ref, cerceve, grafik=False, insansiz=False,
               loc_id=None, sayilar=None, coklu_pano=False, yakin_kadraj=False,
               hareketli=False, look="", kurallar="", relative_scale="",
               yeni_kadraj=False, kadraj_etiket="", negatif=""):
    """Tek aday: referans varsa duzenleme, yoksa metinden uretim. insansiz: brief insani yasakliyor ve planda karakter yok."""
    refler, adlar, roller, loc, lr, *ek = ref
    isik_no = ek[0] if ek else None
    w, h, stil = cerceve
    yok = "No people, no human figures, no crew visible anywhere in the frame. " if insansiz else ""
    if insansiz:
        stil = stil.replace(", realistic anatomy", "")
    look_on = f"{look}. " if look else ""
    kurallar_eki = f"{kurallar}. " if kurallar else ""
    olcek_eki = f"Relative scale: {relative_scale}. " if relative_scale else ""
    avoid_parcalar = [p.strip() for p in str(negatif or "").split(",") if p.strip()][:12]
    avoid_eki = (
        f" Avoid: {', '.join(avoid_parcalar)}."
        if (avoid_parcalar and not grafik and getattr(a, "mod", "foto") != "eskiz")
        else ""
    )
    if not refler:
        kimler_metin = f"Featuring {' and '.join(adlar)}. " if adlar else ""
        prompt = f"{sahne}. {look_on}{kimler_metin}{olcek_eki}{yok}{kurallar_eki}{stil}.{avoid_eki}"
        if negatif:
            calistir_motor("t2i", prompt, out, w, h, seed, (), a.dry_run, negatif)
        else:
            calistir_motor("t2i", prompt, out, w, h, seed, (), a.dry_run)
        return
    loc_rol = (roller.get(loc_id) or roller.get(loc) or "texture and space reference only, do not inherit camera framing") if (loc_id or loc) else ""
    yer = f"in the place shown in image {len(refler)} ({loc_rol})" if lr else (f"in {loc}" if loc else "")
    kimler = " and ".join(adlar) if adlar else "the scene"
    if grafik:
        prompt = (f"{sahne}. Compose a single graphic design frame: {kimler} {yer}. Keep each referenced element's "
                  f"colors, palette, line weight, geometry and graphic style consistent with the reference images. {stil}.")
    else:
        if sayilar is None:
            sayilar = {t: sum(1 for x in adlar if x.startswith(f"the {w_[0]} from image")) for t, w_ in _karakter.KELIME.items()}
        turler = {t for t, n in sayilar.items() if n}
        kisi = sayilar.get("insan", 0)
        sayi = _karakter.sayi_cumlesi(sayilar) + (_karakter.ref_cumlesi(turler) if (turler and coklu_pano) else "")
        if (turler - {"insan"}) and not yakin_kadraj and not hareketli:
            sayi += _karakter.ZEMIN_CUMLESI        # olcum 28.11.2026: olumlu cumle tabak/kaideyi engeller, negative_prompt engellemez
        sayi += olcek_eki
        nesne_adlari = [
            m.group(1)
            for x in adlar
            if (m := re.match(r"^the object from image \d+ \(([^;)]+)", x))
        ]
        nesne_var = bool(nesne_adlari)
        if nesne_var:
            # "relative to the people ... held" yalniz kisi varken: insansiz sahnede insan ve oyuncak olcek ekletiyordu
            sayi += ("Each referenced object appears once, at its real-world size relative to the people and the place, "
                     "held or placed naturally; an object reference sheet shows shape only, never enlarged. " if kisi else
                     "Each referenced object appears once, at its true full real-world scale within the place, never a "
                     "miniature, toy or scale model; an object reference sheet shows shape only. ")
            for pr_ad in dict.fromkeys(nesne_adlari):
                sayi += (f"Exactly ONE single {pr_ad} in the entire frame; NEVER duplicate {pr_ad} "
                         "or add any second tower, building, or extra copy nearby. ")
        sayi += yok
        if isik_no:
            sayi += (f"Take the lighting and color mood from image {isik_no} "
                     "(lighting reference only, light color and mood swatch only; do not copy its buildings, "
                     "landscape, architecture, moon disc, content or camera framing). ")
        sayi += kurallar_eki
        koru = _karakter.koru_ifadesi(turler)
        koru_parca = ([koru] if koru else []) + (["each referenced object's shape and details"] if nesne_var else [])
        koru_cumlesi = f"Keep {' and '.join(koru_parca)} exactly as in their reference image; " if koru_parca else ""
        mekan_cumlesi = ("keep the environment textures, lighting mood and surroundings consistent with the location image "
                         "without copying its exact camera angle. ") if lr else ""
        insan_kurali = "Correct human anatomy, natural hands. " if (not insansiz and "insan" in turler) else ""
        yeniden_kadraj = (
            f"RECOMPOSE FROM A COMPLETELY NEW CAMERA ANGLE AND FRAMING ({kadraj_etiket or 'as described below'}): "
            "use the reference image(s) ONLY for the subject's physical design and materials; NEVER copy the reference "
            "image's camera angle, framing, or background layout. "
        ) if (yeni_kadraj and refler) else ""
        prompt = f"{yeniden_kadraj}{sahne}. {look_on}Compose a single film frame: {kimler} {yer}. {sayi}{koru_cumlesi}{mekan_cumlesi}{insan_kurali}{stil}.{avoid_eki}"
    if negatif:
        calistir_motor("edit", prompt, out, w, h, seed, refler, a.dry_run, negatif)
    else:
        calistir_motor("edit", prompt, out, w, h, seed, refler, a.dry_run)


# ------------------------------------------------------------------ bolgesel duzeltme (piksel kesin)
def k_duzelt(a):
    np = np_()
    kaynak = Path(a.goruntu).resolve()
    img = oku(kaynak)
    H, W = img.shape[:2]
    if a.maske:
        m = oku(a.maske).mean(axis=2) / 255.0
        if m.shape != (H, W):
            m = boyutla((m[..., None].repeat(3, 2) * 255).astype("uint8"), W, H).mean(axis=2) / 255.0
        m = (m > 0.5).astype(np.float64)
    else:
        x, y, bw, bh = (int(float(v)) for v in a.bolge.split(","))
        m = np.zeros((H, W))
        m[max(0, y):y + bh, max(0, x):x + bw] = 1.0
    ys, xs = np.where(m > 0)
    if not len(ys):
        hata("bolge bos")
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    pay = int(max(y1 - y0, x1 - x0) * 0.35) + 16  # baglam payi: model cevreyi gorsun
    cy0, cy1, cx0, cx1 = max(0, y0 - pay), min(H, y1 + pay), max(0, x0 - pay), min(W, x1 + pay)
    kirp = img[cy0:cy1, cx0:cx1]
    ch, cw = kirp.shape[:2]
    olcek = max(1.0, a.hedef / max(ch, cw))
    mw, mh = hizala(cw * olcek), hizala(ch * olcek)
    tmp = Path(tempfile.mkdtemp(prefix="duzelt_"))
    yaz(boyutla(kirp, mw, mh), tmp / "kirp.png")
    if a.komut == "detay":
        talimat = (f"{a.talimat + '. ' if a.talimat else ''}Refine this crop at high resolution: add crisp, realistic fine "
                   "detail and texture, correct small shapes, legible small text if any, natural anatomy if a person is "
                   "visible. Keep the composition, colors, lighting, perspective and every object in the same place.")
    else:
        talimat = (f"{a.talimat}. Change only what is described; keep everything else, the camera angle, lighting, "
                   "perspective and colors exactly the same.")
    ek_refs = [Path(r).resolve() for r in (getattr(a, "ref", None) or []) if r and Path(r).is_file()][:3]
    calistir_motor("edit", talimat, tmp / "yeni.png", mw, mh, a.seed, [tmp / "kirp.png", *ek_refs], a.dry_run)
    if a.dry_run:
        print(f"bolge {x0},{y0},{x1 - x0}x{y1 - y0}; kirpma {cx0},{cy0},{cw}x{ch} -> model {mw}x{mh}")
        return
    yeni = boyutla(oku(tmp / "yeni.png"), cw, ch)
    alfa = yumusat(m, a.yumusak)[cy0:cy1, cx0:cx1][..., None] * (m[cy0:cy1, cx0:cx1][..., None] > 0 if a.sert else 1)
    sonuc = img.copy()
    sonuc[cy0:cy1, cx0:cx1] = lineer_harman(kirp, yeni, alfa).astype("uint8")
    bolge_disi = yumusat(m, a.yumusak) == 0
    degisen = int((sonuc != img).any(axis=2)[bolge_disi].sum())
    out = Path(a.o) if a.o else kaynak.with_name(f"{kaynak.stem}__{'detay' if a.komut == 'detay' else 'duz'}{a.seed}.png")
    yaz(sonuc, out)
    Path(str(out) + ".json").write_text(json.dumps({"kaynak": str(kaynak), "talimat": a.talimat, "bolge": [int(x0), int(y0),
                                        int(x1 - x0), int(y1 - y0)], "seed": a.seed, "motor": gcfg()["edit"]},
                                        ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"duzeltildi: {out}  (bolge disinda degisen piksel: {degisen} [olculdu])")


# ------------------------------------------------------------------ ekran katmani (kose sabitleme)
def homografi(src, dst):
    np = np_()
    A = []
    for (u, v), (x, y) in zip(src, dst):
        A.append([u, v, 1, 0, 0, 0, -x * u, -x * v, -x])
        A.append([0, 0, 0, u, v, 1, -y * u, -y * v, -y])
    _, _, vt = np.linalg.svd(np.array(A, dtype=np.float64))
    Hm = vt[-1].reshape(3, 3)
    return Hm / Hm[2, 2]


def harita(koseler, iw, ih, W, H):
    """Plaka pikselleri -> ekran icerigi koordinatlari (bounding box icinde), alfa maskesi (kenar yumusak)."""
    np = np_()
    q = np.array(koseler, dtype=np.float64).reshape(4, 2)
    Hinv = np.linalg.inv(homografi([(0, 0), (iw, 0), (iw, ih), (0, ih)], q))
    x0, y0 = max(0, int(np.floor(q[:, 0].min()))), max(0, int(np.floor(q[:, 1].min())))
    x1, y1 = min(W, int(np.ceil(q[:, 0].max())) + 1), min(H, int(np.ceil(q[:, 1].max())) + 1)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float64)
    pts = np.stack([xx + 0.5, yy + 0.5, np.ones_like(xx)], axis=-1) @ Hinv.T
    u, v = pts[..., 0] / pts[..., 2], pts[..., 1] / pts[..., 2]
    kenar = np.minimum.reduce([u, iw - u, v, ih - v])  # icerik uzayinda kenara uzaklik
    olcek = max(iw / max(1, x1 - x0), ih / max(1, y1 - y0))
    alfa = np.clip(kenar / max(olcek, 1e-6) + 0.5, 0, 1)
    return (y0, y1, x0, x1), np.clip(u, 0, iw - 1.001), np.clip(v, 0, ih - 1.001), alfa


def ornekle(icerik, u, v):
    np = np_()
    u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
    du, dv = (u - u0)[..., None], (v - v0)[..., None]
    a, b = icerik[v0, u0], icerik[v0, u0 + 1]
    c, d = icerik[v0 + 1, u0], icerik[v0 + 1, u0 + 1]
    return (a * (1 - du) + b * du) * (1 - dv) + (c * (1 - du) + d * du) * dv


def ekran_gorunum(ic, e):
    np = np_()
    ic = ic.astype(np.float64) * float(e.get("parlaklik", 1.0))
    if e.get("tarama", False):
        ic[::2] *= 0.82
    if e.get("renk_sicakligi") == "soguk":
        ic *= np.array([0.92, 0.98, 1.06])
    return np.clip(ic, 0, 255)


def bindir_kare(plaka, ekranlar, icerikler, onbellek):
    np = np_()
    H, W = plaka.shape[:2]
    out = plaka.astype(np.float64)
    for e in ekranlar:
        ic = icerikler.get(e["ad"])
        if ic is None:
            continue
        ih, iw = ic.shape[:2]
        anahtar = (e["ad"], iw, ih)
        if anahtar not in onbellek:
            onbellek[anahtar] = harita(e["koseler"], iw, ih, W, H)
        (y0, y1, x0, x1), u, v, alfa = onbellek[anahtar]
        piksel = ekran_gorunum(ornekle(ic.astype(np.float64), u, v), e)
        al = alfa[..., None] * float(e.get("opaklik", 1.0))
        out[y0:y1, x0:x1] = lineer_harman(out[y0:y1, x0:x1], piksel, al)
    return np.clip(out, 0, 255).astype("uint8")


def ekran_yolu(film):
    return film / "03_previz" / "ekranlar.json"


def video_mu(p):
    return Path(p).suffix.lower() in (".mp4", ".mov", ".mkv", ".webm", ".m4v")


def kare_akisi(yol, w, h, fps):
    np = np_()
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", str(yol), "-vf",
                          f"scale={w}:{h}:flags=lanczos,fps={fps}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = w * h * 3
    try:
        while True:
            b = p.stdout.read(n)
            if len(b) < n:
                break
            yield np.frombuffer(b, dtype=np.uint8).reshape(h, w, 3)
    finally:
        p.kill()


def k_ekran(a):
    film = _ortak.film_yolu(a.film)
    db = json_oku(ekran_yolu(film), {"shots": {}})
    shot = db["shots"].setdefault(a.shot, {"ekranlar": []})
    if a.alt == "tanimla":
        k = [float(x) for x in a.koseler.split(",")]
        if len(k) != 8:
            hata("--koseler 8 sayi: x1,y1,x2,y2,x3,y3,x4,y4 (sol-ust, sag-ust, sag-alt, sol-alt)")
        e = next((x for x in shot["ekranlar"] if x["ad"] == a.ad), None)
        if not e:
            e = {"ad": a.ad}
            shot["ekranlar"].append(e)
        e.update(koseler=k, parlaklik=a.parlaklik, tarama=a.tarama, opaklik=a.opaklik)
        json_yaz(ekran_yolu(film), db)
        print(f"{a.shot}/{a.ad}: koseler kaydedildi. Ipucu: kose koordinatlarini plaka goruntusunu Read ile acip oku "
              "veya Preview/Photoshop'ta imlecle olc.")
        return
    if a.alt == "icerik":
        e = next((x for x in shot["ekranlar"] if x["ad"] == a.ad), None)
        if not e:
            hata(f"once: ekran tanimla --ad {a.ad}")
        if a.uret:
            q = e["koseler"]
            gen = max(abs(q[2] - q[0]), abs(q[4] - q[6]))
            yuk = max(abs(q[7] - q[1]), abs(q[5] - q[3]))
            oran = gen / max(yuk, 1)
            w, h = (1024, hizala(1024 / oran)) if oran >= 1 else (hizala(1024 * oran), 1024)
            out = film / "03_previz" / "ekran" / f"{a.shot}__{a.ad}__s{a.seed}.png"
            calistir_motor("t2i", f"{a.uret}. Full-frame screen content only, no monitor bezel, no room, flat front view.",
                           out, w, h, a.seed, (), a.dry_run)
            e["icerik"] = str(out.relative_to(film))
        else:
            p = Path(a.dosya) if Path(a.dosya).exists() else film / a.dosya
            if not p.exists():
                hata(f"dosya yok: {a.dosya}")
            e["icerik"] = str(p.resolve().relative_to(film)) if str(p.resolve()).startswith(str(film)) else str(p.resolve())
        if not a.dry_run:
            json_yaz(ekran_yolu(film), db)
        print(f"{a.shot}/{a.ad} icerik: {e.get('icerik')}")
        return
    # bindir
    sl = json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    s = next((x for x in sl.get("shots", []) if x["id"] == a.shot), {})
    kaynak = Path(a.kaynak) if a.kaynak else (film / s["keyframe"] if s.get("keyframe") else None)
    if kaynak and not kaynak.is_absolute() and not kaynak.exists():
        kaynak = film / kaynak
    if not kaynak or not kaynak.exists():
        hata("plaka yok: --kaynak <png|mp4> veya shotlist keyframe")
    ekranlar = [e for e in shot["ekranlar"] if e.get("icerik")]
    if not ekranlar:
        hata("icerigi olan ekran yok")

    def yol_(e):
        p = Path(e["icerik"])
        return p if p.is_absolute() else film / p

    if not video_mu(kaynak):
        plaka = oku(kaynak)
        ic = {}
        for e in ekranlar:
            if video_mu(yol_(e)):
                tmp = Path(tempfile.mkdtemp()) / "k.png"
                subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(yol_(e)), "-frames:v", "1", str(tmp)], check=True)
                ic[e["ad"]] = oku(tmp)
            else:
                ic[e["ad"]] = oku(yol_(e))
        out = Path(a.o) if a.o else kaynak.with_name(f"{kaynak.stem}__ekran.png")
        yaz(bindir_kare(plaka, ekranlar, ic, {}), out)
        print(f"bindirildi: {out} ({len(ekranlar)} ekran)")
        return
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "json", str(kaynak)], capture_output=True, text=True)
    st = json.loads(r.stdout)["streams"][0]
    W, H = st["width"], st["height"]
    fps = st["r_frame_rate"]
    akis = {}
    statik = {}
    for e in ekranlar:
        q = e["koseler"]
        iw = hizala(max(abs(q[2] - q[0]), abs(q[4] - q[6])) * 1.5, 2)
        ih = hizala(max(abs(q[7] - q[1]), abs(q[5] - q[3])) * 1.5, 2)
        if video_mu(yol_(e)):
            akis[e["ad"]] = kare_akisi(yol_(e), iw, ih, fps)
        else:
            statik[e["ad"]] = boyutla(oku(yol_(e)), iw, ih)
    out = Path(a.o) if a.o else kaynak.with_name(f"{kaynak.stem}__ekran.mp4")
    giris = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(kaynak), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             stdout=subprocess.PIPE)
    cikis = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", fps,
                              "-i", "-", "-i", str(kaynak), "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "14",
                              "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest", str(out)],
                             stdin=subprocess.PIPE)
    np = np_()
    onb, n = {}, W * H * 3
    sayac = 0
    while True:
        b = giris.stdout.read(n)
        if len(b) < n:
            break
        ic = dict(statik)
        for ad, g in akis.items():
            ic[ad] = next(g, None)
        cikis.stdin.write(bindir_kare(np.frombuffer(b, dtype=np.uint8).reshape(H, W, 3), ekranlar, ic, onb).tobytes())
        sayac += 1
    cikis.stdin.close()
    cikis.wait()
    for g in akis.values():
        g.close()
    print(f"bindirildi: {out} ({sayac} kare, {len(ekranlar)} ekran). Not: kamera sabit varsayildi; hareketli kamerada "
          "koseler kayar (Resolve/Fusion'da planar tracker kullan).")


def k_denetle(a):
    """Keyframe kisi kapisi: yerel goru modeliyle kisi sayar; --kisi verilirse beklenenle karsilastirir."""
    p = Path(a.goruntu)
    if not p.exists():
        hata(f"goruntu yok: {a.goruntu}")
    if getattr(a, "karakter_tur", False):
        try:
            tur = _referans.karakter_turu_gor(p)
            giysi = _referans.karakter_giysili_mi(p)
        except (OSError, ValueError, KeyError) as e:
            hata(f"karakter turu okunamadi (MLX-Serve goru modeli): {e}", 3)
        finally:
            _vlm_bosalt()
        print(json.dumps({"goruntu": str(p), "tur": tur, "giysi": giysi}, ensure_ascii=False) if a.json else
              f"{p.name}: {tur}" + (" (giysili)" if giysi else ""))
        return
    kart = getattr(a, "kart", None)
    if kart:
        film = _ortak.film_yolu(a.film)
        ogeler = _yapi.kart_oku((json_oku(film / "continuity.json", {}).get("objects") or {}).get(kart))
        if not ogeler:
            hata(f"{kart} icin yapi karti yok")
        try:
            r = _referans.nesne_denetle(p, ogeler)
        except (OSError, ValueError, KeyError) as e:
            hata(f"nesne denetlenemedi (MLX-Serve goru modeli): {e}", 3)
        finally:
            _vlm_bosalt()
        sonuc = {"goruntu": str(p), "nesne": kart, **r}
        print(json.dumps(sonuc, ensure_ascii=False) if a.json else
              f"{p.name}: {kart} uyum {r['uyum']} -> {'GECTI' if r['gecti'] else 'KONTROL'}")
        return
    shot_id = getattr(a, "shot", None)
    if shot_id and getattr(a, "film", None):
        film = _ortak.film_yolu(a.film)
        sl = json_oku(film / "03_previz" / "shotlist.json", {}) or {}
        cont = json_oku(film / "continuity.json", {}) or {}
        s = next((x for x in sl.get("shots", []) if isinstance(x, dict) and x.get("id") == shot_id), None)
        brief_p = film / "00_brief" / "brief.md"
        brief_m = brief_p.read_text(encoding="utf-8") if brief_p.is_file() else ""
        if (
            s is not None
            and not (s.get("start_characters") or s.get("characters"))
            and not insan_yasak_mi(brief_m)
            and not bool(s.get("insan_yok"))
            and "no people" not in str(s.get("kacinilacaklar_en") or "").lower()
            and "no people" not in str(cont.get("kacinilacaklar_en") or "").lower()
            and (_plan_bagla.plan_bagsiz_mi(s) or _plan_bagla.planda_kayitsiz_insan_var_mi(s, cont))
        ):
            uyari = f"{shot_id}: kimlik eksik (characters=[] bagsiz plan); sahte kisi-sayisi hatasi verilmedi, once kimlik baglayin."
            sonuc = {
                "goruntu": str(p),
                "shot": shot_id,
                "durum": "kimlik_eksik",
                "gecti": True,
                "beklenen": None,
                "uyari": uyari,
            }
            print(json.dumps(sonuc, ensure_ascii=False) if a.json else f"UYARI: {uyari}")
            return
    try:
        tespit = _referans.kisi_tespit(p)
    except (OSError, ValueError, KeyError) as e:
        hata(f"kisi sayilamadi (MLX-Serve goru modeli): {e}", 3)
    finally:
        _vlm_bosalt()
    kisi, belirsiz, kesik = tespit["kesin"], tespit["belirsiz"], bool(tespit.get("kesik"))
    sonuc = {"goruntu": str(p), "kisi": kisi, "belirsiz": belirsiz, "kisiler": tespit["kisiler"], "beklenen": a.kisi,
             "gecti": not kesik and (a.kisi is None or (kisi == a.kisi and belirsiz == 0)),
             **({"kesik": True} if kesik else {})}
    print(json.dumps(sonuc, ensure_ascii=False) if a.json else
          f"{p.name}: {kisi} kisi" + (f" (+{belirsiz} belirsiz)" if belirsiz else "")
          + (" (yanit kesildi, kalabalik kare)" if kesik else "")
          + ("" if a.kisi is None else f" (beklenen {a.kisi}) -> {'GECTI' if sonuc['gecti'] else 'KONTROL'}"))


_GLB_ATMOSFER_RE = re.compile(
    r"\b(?:"
    r"under\s+silver\s+full\s+moon\s+breaking\s+through\s+heavy\s+storm\s+clouds|"
    r"breaking\s+through\s+heavy\s+storm\s+clouds|"
    r"(?:heavy|dark|thick|swirling|drifting|pitch-black|towering|blinding|storm-lashed)\s+"
    r"(?:storm\s+clouds?|clouds?|sea\s+mist|mist|sea\s+fog|fog|black\s+gunpowder\s+smoke|gunpowder\s+smoke|smoke|storm\s+sky|night\s+sky|ocean\s+waves?|waves?|rain|lightning)|"
    r"silver\s+full\s+moon|full\s+moon|moonlight|"
    r"swirling\s+black\s+gunpowder\s+smoke|gunpowder\s+smoke|smoke|smoky|"
    r"sea\s+mist|sea\s+fog|in\s+thick\s+fog|fog|mist|"
    r"storm\s+clouds?|clouds?|storm\s+sky|night\s+sky|pitch-black\s+sky|"
    r"torrential\s+rain|rain|lightning|flames?|fire|glowing\s+slow-match\s+fuses?|amber\s+pitch\s+torches?|"
    r"at\s+midnight|at\s+night"
    r")\b",
    re.IGNORECASE,
)
_GLB_IC_MEKAN_RE = re.compile(
    r"\b(?:cabin|kamara|deck|guverte|güverte|tavlon|room|hall|corridor|interior|oda|salon|cellar|dungeon|chamber)\b",
    re.IGNORECASE,
)


def _glb_atmosfer_temizle(tarif):
    """3B kaynak gorselinde duman/bulut/sis/ay/dalga gibi kati duvara donusen atmosferik ogeleri ayiklar."""
    t = _GLB_ATMOSFER_RE.sub("", str(tarif or ""))
    t = re.sub(r"\s*,\s*(?:,\s*)+", ", ", t)
    t = re.sub(r"\s{2,}", " ", t).strip(" ,.")
    return t or str(tarif or "").strip().rstrip(".")


_GLB_FON_KOYU = "medium-dark neutral matte grey studio background"
_GLB_FON_ACIK = "light neutral matte grey studio background"
_GLB_ACIK_NESNE_RE = re.compile(
    r"\b(?:glass|white|silver|chrome|porcelain|ivory|ceramic|crystal|marble|cream|pearl)\b",
    re.IGNORECASE,
)


def _gorsel_merkez_parlaklik(yol):
    """Kilitli 2B referans gorselinin orta bolgesinin parlakligini (0..255) olcer; okunamazsa None."""
    p = Path(yol) if yol else None
    if not p or not p.is_file():
        return None
    try:
        import numpy as np
    except ImportError:
        np = None
    arr = None
    try:
        from PIL import Image
        im = Image.open(p)
        if np is not None:
            arr = np.asarray(im.convert("RGBA"), dtype=np.float32)
        else:
            im_l = im.convert("L")
            w, h = im_l.size
            crop = im_l.crop((int(w * 0.30), int(h * 0.30), max(int(w * 0.70), int(w * 0.30) + 1), max(int(h * 0.70), int(h * 0.30) + 1)))
            pix = list(crop.getdata())
            return float(sum(pix) / len(pix)) if pix else None
    except Exception:
        arr = None
    if arr is None and np is not None:
        try:
            import cv2
            img = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
            if img is not None:
                if img.ndim == 2:
                    rgb = np.stack([img, img, img], axis=-1).astype(np.float32)
                    arr = np.dstack([rgb, np.full(img.shape, 255.0, dtype=np.float32)])
                elif img.shape[2] == 4:
                    arr = img[:, :, [2, 1, 0, 3]].astype(np.float32)
                else:
                    rgb = img[:, :, [2, 1, 0]].astype(np.float32)
                    arr = np.dstack([rgb, np.full(img.shape[:2], 255.0, dtype=np.float32)])
        except Exception:
            arr = None
    if arr is None and np is not None:
        try:
            rgb = oku(p).astype(np.float32)
            arr = np.dstack([rgb, np.full(rgb.shape[:2], 255.0, dtype=np.float32)])
        except Exception:
            return None
    if arr is None or arr.size == 0:
        return None
    h, w = arr.shape[:2]
    y0, y1 = int(h * 0.30), max(int(h * 0.70), int(h * 0.30) + 1)
    x0, x1 = int(w * 0.30), max(int(w * 0.70), int(w * 0.30) + 1)
    merkez = arr[y0:y1, x0:x1]
    secili = merkez[merkez[..., 3] > 128]
    if len(secili) == 0:
        secili = merkez.reshape(-1, 4)
    luma = 0.299 * secili[:, 0] + 0.587 * secili[:, 1] + 0.114 * secili[:, 2]
    return float(np.median(luma))


def _glb_zit_fon(tarif="", ref_yolu=None):
    """Nesnenin tarifine veya parlakligina gore zit studyo fonu secer:
    acik/saydam anahtar kelime VEYA orta parlaklik >= 145 -> orta-koyu gri; koyu nesne -> acik gri."""
    if _GLB_ACIK_NESNE_RE.search(str(tarif or "")):
        return _GLB_FON_KOYU
    parlaklik = _gorsel_merkez_parlaklik(ref_yolu) if ref_yolu else None
    if parlaklik is not None and parlaklik >= 145.0:
        return _GLB_FON_KOYU
    return _GLB_FON_ACIK


def _glb_cozunurluk_varsayilan():
    """config.json -> glb.cozunurluk (varsayilan 384)."""
    ayar = _ortak.ayarlar() or {}
    glb_ayar = ayar.get("glb") if isinstance(ayar.get("glb"), dict) else {}
    try:
        n = int(glb_ayar.get("cozunurluk"))
        return n if n > 0 else 384
    except (TypeError, ValueError):
        return 384


def _glb_studyo_istemi(grup, tarif, fon=None):
    """Hunyuan3D-2.1-mlx icin temiz, izole, 1:1 kare studyo kaynak istemi kurar."""
    t = str(tarif or "").strip().rstrip(".")
    fon = fon or _glb_zit_fon(t)
    if grup == "karakter":
        return (
            f"isolated single full-body 3D character asset reference of {t}, "
            "standing neutral A-pose facing slightly three-quarter view, head to toe completely visible and uncropped, "
            f"centered on clean solid plain {fon}, soft even diffuse studio lighting, "
            "crisp realistic costume and material textures, no ground shadow, no pedestal, no fog, no other people, no ground clutter, no text, no watermark"
        )
    if grup == "mekan":
        temiz = _glb_atmosfer_temizle(t)
        if _GLB_IC_MEKAN_RE.search(temiz):
            return (
                f"isolated open-top 3D architectural cutaway set section of {temiz}, "
                "open ceiling and open front cutaway for clear interior camera layout, solid structural geometry only, "
                "completely visible and uncropped, three-quarter elevated view, "
                f"clean solid plain {fon}, soft even diffuse studio lighting, "
                "crisp realistic material detail matching the described era, "
                "no smoke, no fog, no mist, no clouds, no moon, no fire, no sky, no people, no text, no watermark"
            )
        return (
            f"isolated 3D architectural environment set model of {temiz}, "
            "clean solid architectural geometry only, completely visible and uncropped, "
            f"three-quarter elevated view, clean solid plain {fon}, soft even diffuse studio lighting, "
            "crisp realistic architectural and material detail, "
            "no smoke, no fog, no mist, no clouds, no moon, no fire, no sky, no crowd, no text, no watermark"
        )
    return (
        f"{t}, isolated single 3D asset studio product photograph, "
        "centered complete object from base to top, completely visible and uncropped, "
        f"three-quarter 3/4 view, clean solid plain {fon}, soft even diffuse studio lighting, "
        "crisp realistic material and construction detail, "
        "no table, no surface, no pedestal, no ground shadow, no fog, no crowd, no background buildings, no ground clutter, no text, no watermark"
    )


def _glb_studyo_edit_istemi(grup, tarif, fon=None):
    """Onayli 2B referans kartindan (image 1) birebir tasarim koruyarak 3B studyo kaynagi turetir."""
    t = str(tarif or "").strip().rstrip(".")
    fon = fon or _glb_zit_fon(t)
    if grup == "karakter":
        return (
            f"Using the exact character shown in image 1 ({t}), preserve the exact face, anatomy, costume, colors, "
            "proportions, and material details from image 1; render as an isolated single full-body 3D character asset "
            "in standing neutral A-pose facing slightly three-quarter view, head to toe completely visible and uncropped, "
            f"centered on a clean solid plain {fon}, soft even diffuse studio lighting, "
            "no table, no surface, no pedestal, no ground shadow, no fog, no other people, no text, no watermark"
        )
    if grup == "mekan":
        temiz = _glb_atmosfer_temizle(t)
        tur_metin = (
            "an isolated open-top 3D architectural cutaway set section"
            if _GLB_IC_MEKAN_RE.search(temiz)
            else "an isolated 3D architectural environment set model"
        )
        return (
            f"Using the exact place shown in image 1 ({temiz}), preserve the exact architecture, layout, proportions, "
            f"and material details from image 1; render as {tur_metin}, completely visible and uncropped, "
            f"three-quarter elevated view on a clean solid plain {fon}, soft even diffuse studio lighting, "
            "no table, no surface, no pedestal, no ground shadow, no smoke, no fog, no mist, no clouds, no moon, no fire, no sky, no people, no text, no watermark"
        )
    return (
        f"{t}, using the exact object shown in image 1, preserve its exact design, silhouette, proportions, materials, "
        "and construction details from image 1; render as an isolated single 3D asset studio product photograph, "
        "centered complete object from base to top, completely visible and uncropped, clean three-quarter 3/4 view "
        f"on a clean solid plain {fon}, soft even diffuse studio lighting, crisp realistic material and construction detail, "
        "no table, no surface, no pedestal, no ground shadow, no smoke, no fog, no fire, no reflections, no extra objects, no text, no watermark"
    )


def _glb_studyo_kaynak_uret(film, ref_klasor, grup, ad, kayit, cont, ref_path=None):
    """Her nesne/karakter/mekan icin Hunyuan3D'ye uygun 1024x1024 temiz studyo kaynagi uretir.
    Kilitli 2B referans varsa edit ile birebir tasarimi koruyarak turetir; yoksa uyari basip t2i'ye duser."""
    tarif = (
        _ortak.sureklilik_tarifi(kayit)
        or str(kayit.get("tr") or "").strip()
        or ad.replace("_", " ")
    )
    ref_p = Path(ref_path) if ref_path else None
    fon = _glb_zit_fon(tarif, ref_p if (ref_p and ref_p.is_file()) else None)
    neg = negatif_listesi(
        "nesne",
        cont,
        "smoke, gunpowder smoke, fog, mist, steam, clouds, storm clouds, moon, fire, flames, sparks, rain, lightning, "
        "night sky, dark shadows, dark backdrop, table, surface, ground shadow, diorama plinth, thick pedestal, "
        "busy background, crowd, multiple objects, cropped, cut off, split view, collage, text, watermark",
    )
    hedef = film / "01_bible" / "referans" / ref_klasor / f"{ad}__3d_kaynak.png"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    seed = plan_tohumu(film.name, f"glb_{ad}", base=42)
    if ref_p and ref_p.is_file():
        prompt = _glb_studyo_edit_istemi(grup, tarif, fon=fon)
        print(f"{ad}: onayli 2B karttan 3D studyo kaynagi turetiluyor ({ref_p.name})...", flush=True)
        calistir_motor("edit", prompt, hedef, 1024, 1024, seed, [ref_p.resolve()], False, neg)
    else:
        print("UYARI: Onaylı 2B kart yok; tasarım 2D kartla eşleşmeyebilir.", flush=True)
        prompt = _glb_studyo_istemi(grup, tarif, fon=fon)
        print(f"{ad}: 3D icin temiz 1:1 studyo kaynagi uretiliyor ({ref_klasor})...", flush=True)
        calistir_motor("t2i", prompt, hedef, 1024, 1024, seed, (), False, neg)
    if not hedef.is_file():
        hata(f"{ad}: 3D studyo kaynak gorseli olusturulamadi.")
    return hedef


def _mlx_gorsel_bosalt():
    """Hunyuan3D oncesi 48 GB Unified Memory guvenligi icin MLX-Serve gorsel modelini best-effort bosaltir."""
    try:
        import _mlx_istemci
        _mlx_istemci.baska_modelleri_bosalt()
    except Exception:
        pass


def _glb_kilitli_ref_coz(film, kayit, gorsel_arg):
    """--gorsel veya continuity kayit['ref'] uzerinden diskteki kilitli 2B referansi cozer."""
    if gorsel_arg:
        p = Path(gorsel_arg)
        if p.is_file():
            return p
        fp = film / gorsel_arg
        if fp.is_file():
            return fp
    r = _ortak.sureklilik_ref(kayit)
    if r:
        p = Path(r)
        if p.is_file():
            return p
        fp = film / r
        if fp.is_file():
            return fp
    return None


def k_glb(a):
    """Tek bir gorselden yerel Hunyuan3D-2.1-mlx ile evrensel 3D `.glb` modeli uretir ve continuity.json'a baglar."""
    import _glb_kamera
    grup_harita = {
        "nesne": ("objects", "nesne"),
        "karakter": ("characters", "karakter"),
        "mekan": ("locations", "mekan"),
    }
    grup = getattr(a, "grup", "nesne") or "nesne"
    cont_key, ref_klasor = grup_harita.get(grup, ("objects", "nesne"))
    film = _ortak.film_yolu(a.film)
    cont_yol = film / "continuity.json"
    cont = json_oku(cont_yol, {})
    bolum = cont.setdefault(cont_key, {})
    kayit = bolum.get(a.nesne)
    if isinstance(kayit, str):
        kayit = {"description": kayit}
    elif not isinstance(kayit, dict):
        kayit = {}
    ref_path = _glb_kilitli_ref_coz(film, kayit, getattr(a, "gorsel", None))
    # Karakter 3-gorunumlu kart ya da sayfa ise yalniz ilk (onden) gorunumu kirpip edit/Hunyuan3D'ye ver (3 kopya olmasin)
    if ref_path and ref_klasor == "karakter" and _referans.pano_mi(ref_path.name):
        tek = _referans.tek_gorunum(ref_path)
        if tek and Path(tek).is_file():
            ref_path = Path(tek)
    kaynak = _glb_studyo_kaynak_uret(film, ref_klasor, grup, a.nesne, kayit, cont, ref_path=ref_path)
    _mlx_gorsel_bosalt()
    if ref_klasor == "karakter" and _referans.pano_mi(kaynak.name):
        tek = _referans.tek_gorunum(kaynak)
        if tek and Path(tek).is_file():
            kaynak = Path(tek)
    hedef_glb = film / "01_bible" / "referans" / ref_klasor / f"{a.nesne}.glb"
    if hedef_glb.is_file():
        yedek_glb = hedef_glb.with_name(f"{hedef_glb.stem}.glb.bak")
        shutil.copy2(hedef_glb, yedek_glb)
        print(f"Mevcut GLB yedeklendi: {yedek_glb}", flush=True)
    cozunurluk = a.cozunurluk if getattr(a, "cozunurluk", None) is not None else _glb_cozunurluk_varsayilan()
    _glb_kamera.glb_uret(kaynak, hedef_glb, adim=a.adim, cozunurluk=cozunurluk)
    kayit["glb"] = hedef_glb.relative_to(film).as_posix()
    kayit["kaynak_glb"] = "hunyuan3d-2.1"   # lisans raporu bolge kisitini bu izden bilir (_lisans_hunyuan)
    kayit.pop("glb_turetildigi", None)
    bolum[a.nesne] = kayit
    _ortak.json_yaz(cont_yol, cont)
    print(f"3D GLB uretildi ve kilitlendi: {hedef_glb}")
    oniz_dir = film / "01_bible" / "referans" / ref_klasor / f"{a.nesne}__glb_onizleme"
    try:
        kareler = _glb_kamera.glb_acilar_render(
            hedef_glb,
            [{"az": 38, "el": 16, "dist": 2.75}, {"az": 155, "el": 14, "dist": 2.75}, {"az": 265, "el": 16, "dist": 2.75}],
            oniz_dir,
        )
        for idx, yol in kareler.items():
            print(f"glb onizleme {idx}: {yol}")
    except _glb_kamera.GlbHatasi as exc:
        print(f"UYARI: GLB onizleme renderi atlandi ({exc})")


def k_motorlar(a):
    c = gcfg()
    print(f"metinden (t2i): {c['t2i']}\nduzenleme (edit): {c['edit']}  model: {c.get('edit_model')}\n")
    for ad, argv in c["argv"].items():
        print(f"{ad:20} {argv[0]}  {'(PATH)' if shutil.which(argv[0]) else '(yok)'}")
    print("\nDegistirmek icin ~/.config/sinema-studyo/config.json -> \"gorsel\": {\"t2i\": \"mflux-zimage\", \"edit\": "
          "\"mflux-qwen-edit\", \"edit_model\": \"<yerel yol veya HF id>\", \"argv\": {...}}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    referans_komutlari = []
    p = alt.add_parser("karakter"); p.add_argument("film"); p.add_argument("--ad", required=True); p.add_argument("--tarif")
    referans_komutlari.append(p)
    p.add_argument("--kaynak"); p.add_argument("--aday", type=int, default=3); p.add_argument("--seed", type=int, default=42)
    p.add_argument("--negatif", default="", help="ek negatif istem (Ingilizce); sabit listeye eklenir")
    p.add_argument("--dry-run", action="store_true")
    p = alt.add_parser("mekan"); p.add_argument("film"); p.add_argument("--ad", required=True); p.add_argument("--tarif")
    referans_komutlari.append(p)
    p.add_argument("--aday", type=int, default=3); p.add_argument("--seed", type=int, default=42); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--negatif", default="", help="ek negatif istem (Ingilizce); sabit listeye eklenir")
    p = alt.add_parser("isik"); p.add_argument("film"); p.add_argument("--ad", required=True); p.add_argument("--tarif")
    referans_komutlari.append(p)
    p.add_argument("--mekan", help="bu mekanin onayli plakasini ayni kamerayla yeniden isiklandir (edit)")
    p.add_argument("--aday", type=int, default=2); p.add_argument("--seed", type=int, default=42); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--negatif", default="", help="ek negatif istem (Ingilizce); sabit listeye eklenir")
    p = alt.add_parser("nesne"); p.add_argument("film"); p.add_argument("--ad", required=True); p.add_argument("--tarif")
    referans_komutlari.append(p)
    p.add_argument("--kaynak", help="birincil nesne gorseli; sonraki gorunumler bu gorselden image-edit ile uretilir")
    p.add_argument("--aday", type=int, default=2); p.add_argument("--seed", type=int, default=42); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--negatif", default="", help="ek negatif istem (Ingilizce); sabit listeye eklenir")
    p.add_argument("--yol", choices=_referans_yolu.YOLLAR, default="otomatik", help="referans yolu: iskelet | sahne | pano (otomatik: tasitta iskelet)")
    for referans_komutu in referans_komutlari:
        referans_komutu.add_argument("--flux", action="store_true", help="MLX-Serve FLUX gorsel adayi")
    p = alt.add_parser("onayla"); p.add_argument("film"); p.add_argument("--karakter"); p.add_argument("--mekan"); p.add_argument("--nesne"); p.add_argument("--saat")
    p.add_argument("--dosya", required=True)
    p.add_argument("--kaynak", choices=["yonetmen", "otomatik"], default="yonetmen",
                   help="onay kaynagi; varsayilan 'yonetmen', pilot on-kilidi 'otomatik' yazar")
    p.add_argument("--stres", nargs="*", help="kilit oncesi stres testi kareleri: ayni referansla farkli poz/isik (en az 2)")
    p = alt.add_parser("kare-al"); p.add_argument("film"); p.add_argument("--kare", required=True)
    for _k in REF_ALAN:
        p.add_argument(f"--{_k}")
    p = alt.add_parser("foto-ekle"); p.add_argument("film"); p.add_argument("--dosya", required=True)
    for _k in REF_ALAN:
        p.add_argument(f"--{_k}")
    p = alt.add_parser("nesne-plan"); p.add_argument("film"); p.add_argument("--nesne", required=True); p.add_argument("--planlar", default="")
    p = alt.add_parser("revize"); p.add_argument("film"); p.add_argument("--karakter"); p.add_argument("--mekan"); p.add_argument("--nesne"); p.add_argument("--saat")
    p.add_argument("--foto", action="store_true", help="--dosya gercek bir yer/nesne fotografi: sekli referans alip tarife gore yeniden kur")
    p.add_argument("--cerrahi", action="store_true", help="gorseli VLM ile JSON alanlarina ayirip yalniz hedef alani degistir")
    p.add_argument("--dosya", required=True); p.add_argument("--talimat", required=True)
    p.add_argument("--seed", type=int, default=42); p.add_argument("--dry-run", action="store_true")
    p = alt.add_parser("kare"); p.add_argument("film"); p.add_argument("--shot", required=True)
    p.add_argument("--aday", type=int, default=2); p.add_argument("--seed", type=int, default=None)
    p.add_argument("--mod", choices=["foto", "eskiz"], default="foto"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--hangi", choices=["baslangic", "bitis", "ikisi"], help="varsayilan: kartta iki_kare ise ikisi, yoksa baslangic")
    p.add_argument("--zorla", action="store_true", help="bayat prompt veya referans engelini asarak yine de uret")
    p = alt.add_parser("duzelt"); p.add_argument("goruntu"); p.add_argument("--bolge"); p.add_argument("--maske")
    p.add_argument("--ref", action="append", default=[], help="ek sureklilik referans gorseli (en fazla 3)")
    p.add_argument("--talimat", required=True); p.add_argument("-o"); p.add_argument("--yumusak", type=float, default=8)
    p.add_argument("--sert", action="store_true", help="yumusatma yalniz bolge icinde (disari tasmaz)")
    p.add_argument("--seed", type=int, default=42); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--hedef", type=int, default=1024, help="kirpmanin modele gidecegi uzun kenar (px)")
    p = alt.add_parser("detay"); p.add_argument("goruntu"); p.add_argument("--bolge"); p.add_argument("--maske")
    p.add_argument("--talimat", default=""); p.add_argument("-o"); p.add_argument("--yumusak", type=float, default=10)
    p.add_argument("--sert", action="store_true"); p.add_argument("--seed", type=int, default=42)
    p.add_argument("--hedef", type=int, default=1536); p.add_argument("--dry-run", action="store_true")
    p = alt.add_parser("ekran"); p.add_argument("alt", choices=["tanimla", "icerik", "bindir"]); p.add_argument("film")
    p.add_argument("--shot", required=True); p.add_argument("--ad"); p.add_argument("--koseler"); p.add_argument("--dosya")
    p.add_argument("--uret"); p.add_argument("--kaynak"); p.add_argument("-o"); p.add_argument("--seed", type=int, default=42)
    p.add_argument("--parlaklik", type=float, default=1.0); p.add_argument("--tarama", action="store_true")
    p.add_argument("--opaklik", type=float, default=1.0); p.add_argument("--dry-run", action="store_true")
    p = alt.add_parser("denetle"); p.add_argument("goruntu"); p.add_argument("--kisi", type=int)
    p.add_argument("--film"); p.add_argument("--shot", help="plan kimligi: characters=[] bagsiz planda sahte kisi hatasi yerine kimlik eksik uyarisi")
    p.add_argument("--kart", help="nesne kimligi: kareyi continuity.json yapi_karti maddelerine gore denetler")
    p.add_argument("--karakter-tur", action="store_true", help="referans karedeki ozne insan mi hayvan mi yaratik mi (goru modeli)")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("kaynak"); p.add_argument("film"); p.add_argument("--nesne", required=True); p.add_argument("--tarif")
    p.add_argument("--sorgu"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("kaynak-sec"); p.add_argument("film"); p.add_argument("--nesne", required=True); p.add_argument("--dosya", required=True)
    p.add_argument("--kaynak", choices=["yonetmen", "otomatik"], default="yonetmen"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("glb"); p.add_argument("film"); p.add_argument("--nesne", required=True)
    p.add_argument("--grup", choices=["nesne", "karakter", "mekan"], default="nesne", help="Varlik grubu (varsayilan: nesne)")
    p.add_argument("--gorsel", help="3D modelin uretilecegi temiz 2D gorsel (varsayilan: continuity objects.<nesne>.ref)")
    p.add_argument("--adim", type=int, default=30, help="Hunyuan3D-2.1-mlx diffusion adimi (varsayilan 30)")
    p.add_argument("--cozunurluk", type=int, default=None, help="Octree cozunurlugu (varsayilan: config glb.cozunurluk veya 384)")
    p = alt.add_parser("sayfa", help="karakter sayfasi: 4 tam boy + 6 detay paneli, birlesik PNG (10 gorsel cagrisi)")
    p.add_argument("film"); p.add_argument("--ad", required=True)
    p.add_argument("--yol", choices=("otomatik", "flux", "3b"), default="otomatik", help="otomatik: turntable hazirsa 3b")
    p.add_argument("--seed", type=int, default=None, help="varsayilan: 42 + 10 x mevcut sayfa sayisi")
    p.add_argument("--prop", default="", help="tasinan nesne (Ingilizce); yoksa tariften, o da yoksa kostum detayi")
    p.add_argument("--negatif", default=""); p.add_argument("--flux", action="store_true")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("sayfa-panel", help="sayfanin tek panelini yeni surumde duzelt (kaynak sayfa degismez)")
    p.add_argument("film"); p.add_argument("--ad", required=True); p.add_argument("--sayfa", required=True)
    p.add_argument("--panel", required=True); p.add_argument("--talimat", required=True)
    p.add_argument("--bolge", help="x,y,w,h: yalniz bu bolge (bolge disi birebir korunur)")
    p.add_argument("--temel", choices=("panel", "on"), default="panel", help="duzenleme temeli: panelin kendisi ya da onden panel")
    p.add_argument("--seed", type=int, default=None); p.add_argument("--flux", action="store_true")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", action="store_true")
    alt.add_parser("motorlar")
    a = ap.parse_args()
    if getattr(a, "flux", False):
        global _flux_model
        import mlx_medya
        _flux_model = "<FLUX>" if a.dry_run else mlx_medya.flux_model_sec()
    if getattr(a, "flux", False) and a.komut in ("karakter", "mekan", "nesne", "isik"):   # sayfa kendi tohumunu hesaplar
        folder = _ortak.film_yolu(a.film) / "01_bible" / "referans" / a.komut
        seeds = (re.search(r"__s(\d+)\.png$", p.name) for p in folder.glob(f"{a.ad}__*.png"))
        a.seed = max(a.seed - 1, max((int(m[1]) for m in seeds if m), default=-1)) + 1
        if a.komut == "nesne":
            a.yol = "pano"
    if a.komut in ("duzelt", "detay") and not (a.bolge or a.maske):
        hata("--bolge x,y,w,h veya --maske gerekli")
    {"karakter": k_karakter, "mekan": k_mekan, "nesne": k_nesne, "isik": k_isik, "kare-al": k_kare_al, "foto-ekle": k_foto_ekle, "nesne-plan": k_nesne_plan, "onayla": k_onayla, "revize": k_revize, "kare": k_kare, "duzelt": k_duzelt, "detay": k_duzelt, "ekran": k_ekran,
     "denetle": k_denetle, "glb": k_glb, "motorlar": k_motorlar,
     "kaynak": _kaynak_komut.k_kaynak, "kaynak-sec": _kaynak_komut.k_kaynak_sec,
     "sayfa": _karakter_sayfa_komut.k_sayfa, "sayfa-panel": _karakter_sayfa_komut.k_sayfa_panel}[a.komut](a)


if __name__ == "__main__":
    main()
