"""Brief ve anlatim metninden film-ozel capture_lock / grade_lock onerisi (saf, modelsiz, yan etkisiz).

Amac: karanlik sinematik, chiaroscuro, gece, sis, mum/fener isigi gibi goruntu dili tasiyan brief'lerde
varsayilan sablon 'realistic natural light' / 'neutral natural color, soft contrast' metni yerine
brief'e uygun kilit onerisi uretmek.

KRITIK KURAL: Yalniz oneri uretir; hicbir dosyaya yazmaz ve yonetmenin zaten kaydettigi ozel (sablon disi)
capture_lock / grade_lock degerini ASLA ezmez.
"""
from __future__ import annotations

import re
from typing import Any

_SABLON_ISARETLERI = (
    "shot on a large-format digital cinema camera, 35mm lens feel",
    "realistic natural light",
    "neutral natural color, soft contrast, no stylized color grade",
    "neutral colour, soft contrast",
)

_KAMERA_KURALLARI = (
    (
        "anamorfik_21_9",
        re.compile(r"\b(?:21\s*:\s*9|anamorfik|anamorphic|cinemascope|sinema\s*21\s*:\s*9)\b", re.IGNORECASE),
        "large-format 21:9 anamorphic cinema lens feel, shallow focus falloff",
        "geniş 21:9 anamorfik sinema lensi hissi, sığ alan derinliği",
    ),
    (
        "deniz_el_kamerasi",
        re.compile(r"\b(?:kalyon|gemi|dalga|f[iı]rt[iı]na|denizde|open\s+sea|maritime)\b", re.IGNORECASE),
        "weighted cinema camera with subtle maritime swell, controlled motion blur, no whip pan",
        "deniz salınımını hisseden ağır sinema kamerası, kontrollü hareket bulanıklığı",
    ),
)

_ISIK_KURALLARI = (
    (
        "chiaroscuro",
        re.compile(
            r"\b(?:chiaroscuro|caravaggio|karavaj|rembrandt|d[uü][sş][uü]k\s+anahtar|low[- ]?key|"
            r"sert\s+g[oö]lge|karanl[iı]k\s+sinematik|dark\s+cinematic)\b",
            re.IGNORECASE,
        ),
        "low-key chiaroscuro lighting with deep dramatic shadows and directional sculpted key light",
        "düşük anahtar chiaroscuro ışık, derin gölgeler ve yönlü ana ışık",
        "low-key chiaroscuro contrast, deep velvet shadows, controlled highlight roll-off, clean grading headroom",
        "düşük anahtar chiaroscuro kontrast, derin gölgeler, ayrı renk katmanına temiz dinamik aralık",
    ),
    (
        "mum_fener",
        re.compile(
            r"\b(?:mum|fener|gaz\s+lamba\w*|me[sş]ale|alev|kor\s+gibi|candle\w*|lantern|oil\s+lamp|firelight|torch)\b",
            re.IGNORECASE,
        ),
        "motivated warm practical candlelight and oil-lamp pools with rapid natural shadow falloff",
        "mum ve gaz lambası gibi gerçek kaynaklı sıcak ışık, gölgeye hızlı düşüş",
        "warm amber practical highlights balanced against deep dark shadows",
        "sıcak kehribar kaynak vurguları ve koyu gölge dengesi",
    ),
    (
        "gece_dolunay",
        re.compile(
            r"\b(?:gece|karanl[iı]k|zifiri|dolunay|ay\s+[iı][sş][iı][gğ][iı]|alacakaranl[iı]k|night|midnight|moonlight)\b",
            re.IGNORECASE,
        ),
        "nocturnal low-light exposure with cool silver moonlight rim and preserved shadow detail",
        "gece çekimi, gümüş ay ışığı konturu ve korunan gölge dokusu",
        "cool silver-slate night midtones and deep shadow separation",
        "soğuk gümüş-arduvaz gece orta tonları ve derin gölge ayrımı",
    ),
    (
        "sis_duman",
        re.compile(r"\b(?:sis(?:li|e|ten|in)?|duman(?:l[iı])?|pus(?:lu)?|fog|mist|haze|smoke)\b", re.IGNORECASE),
        "atmospheric mist and haze catching directional light beams with soft depth separation",
        "yönlü ışık huzmelerini tutan sis ve pus derinliği",
        "muted atmospheric haze with restrained saturation",
        "ölçülü doygunlukta sisli atmosfer derinliği",
    ),
    (
        "firtina_simsek",
        re.compile(r"\b(?:f[iı]rt[iı]na|[sş]im[sş]ek|ya[gğ]mur|[iı]slak|storm|lightning|rain)\b", re.IGNORECASE),
        "weathered storm lighting with wet specular reflections and crisp cold contrast",
        "fırtına ışığı, ıslak yüzey yansımaları ve serin kontrast",
        "restrained cool slate storm tones, crisp wet highlights",
        "serin arduvaz fırtına tonları ve ıslak parlaklık ayrımı",
    ),
    (
        "altin_saat",
        re.compile(r"\b(?:alt[iı]n\s+saat|g[uü]n\s+bat[iı]m[iı]|s[iı]cak\s+[iı][sş][iı]k|golden\s+hour|sunset)\b", re.IGNORECASE),
        "low-angle directional golden-hour natural sunlight with warm specular edge",
        "düşük açılı gün batımı doğal ışığı ve sıcak kenar parıltısı",
        "warm golden highlight bias with natural skin tones and soft shadow roll-off",
        "sıcak altın vurgular ve doğal ten tonu geçişi",
    ),
    (
        "neon_siber",
        re.compile(r"\b(?:neon|siber|cyberpunk|floresan)\b", re.IGNORECASE),
        "practical nocturnal neon and fluorescent reflections on wet surfaces with sharp dark shadows",
        "ıslak yüzeylerde pratik neon yansımaları ve keskin gece gölgeleri",
        "high-contrast dark shadow floor with selective practical color accents",
        "yüksek kontrastlı koyu gölge tabanı ve seçici renk vurguları",
    ),
)


def sablon_kilit_mi(deger: Any) -> bool:
    """Deger bossa ya da varsayilan sablon metniyse True; yonetmenin ozel kilidiyse False."""
    s = str(deger or "").strip().lower()
    if not s:
        return True
    return any(isaret in s for isaret in _SABLON_ISARETLERI)


def _birlestir(parcalar: list[str], limit: int = 3) -> str:
    secili = []
    for p in parcalar:
        temiz = p.strip().rstrip(".")
        if temiz and temiz not in secili:
            secili.append(temiz)
            if len(secili) >= limit:
                break
    return ", ".join(secili)


def kilit_oner(
    brief_md: str,
    anlatim: str = "",
    *,
    mevcut_continuity: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Brief + anlatimdaki isik/renk dilinden capture_lock ve grade_lock onerisi uretir (dosya yazmaz).
    mevcut_continuity icinde yonetmenin ozel (sablon disi) kilidi varsa onu korur ve `korunan` listesinde bildirir."""
    mevcut = mevcut_continuity if isinstance(mevcut_continuity, dict) else {}
    korunan: list[str] = []
    for alan in ("capture_lock", "grade_lock"):
        if not sablon_kilit_mi(mevcut.get(alan)):
            korunan.append(alan)

    kaynak = f"{brief_md or ''}\n{anlatim or ''}".strip()
    ipucular: list[str] = []
    cap_en: list[str] = []
    cap_tr: list[str] = []
    grd_en: list[str] = []
    grd_tr: list[str] = []

    for ad, desen, en_c, tr_c, en_g, tr_g in _ISIK_KURALLARI:
        if desen.search(kaynak):
            ipucular.append(ad)
            cap_en.append(en_c)
            cap_tr.append(tr_c)
            grd_en.append(en_g)
            grd_tr.append(tr_g)

    if ipucular:
        for ad, desen, en_k, tr_k in _KAMERA_KURALLARI:
            if desen.search(kaynak):
                ipucular.append(ad)
                cap_en.insert(0, en_k)
                cap_tr.insert(0, tr_k)
                break
        if not any(k in ipucular for k, *_ in _KAMERA_KURALLARI):
            cap_en.insert(0, "large-format digital cinema camera, 35mm lens feel, natural motion blur")
            cap_tr.insert(0, "geniş format 35mm sinema kamerası hissi, doğal hareket bulanıklığı")

    onerilen_cap = _birlestir(cap_en, limit=3)
    onerilen_grd = _birlestir(grd_en, limit=3)
    onerilen_cap_tr = _birlestir(cap_tr, limit=3)
    onerilen_grd_tr = _birlestir(grd_tr, limit=3)

    if onerilen_grd and "clean" not in onerilen_grd.lower() and "neutral" not in onerilen_grd.lower():
        onerilen_grd = f"{onerilen_grd}, clean neutral source headroom for separate color pass"

    sonuc_cap = str(mevcut.get("capture_lock")).strip() if "capture_lock" in korunan else onerilen_cap
    sonuc_grd = str(mevcut.get("grade_lock")).strip() if "grade_lock" in korunan else onerilen_grd

    kurallar_tr = mevcut.get("kurallar_tr") if isinstance(mevcut.get("kurallar_tr"), dict) else {}
    sonuc_cap_tr = (
        str(kurallar_tr.get("capture_lock") or "").strip() or sonuc_cap
        if "capture_lock" in korunan
        else onerilen_cap_tr
    )
    sonuc_grd_tr = (
        str(kurallar_tr.get("grade_lock") or "").strip() or sonuc_grd
        if "grade_lock" in korunan
        else onerilen_grd_tr
    )

    return {
        "capture_lock": sonuc_cap,
        "grade_lock": sonuc_grd,
        "capture_lock_tr": sonuc_cap_tr,
        "grade_lock_tr": sonuc_grd_tr,
        "ipucular": ipucular,
        "korunan": korunan,
    }


def taslaga_uygula(
    taslak: dict[str, Any],
    brief_md: str,
    anlatim: str = "",
    *,
    mevcut_continuity: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Continuity draft ciktisina brief temelli kilit onerisini uygular; yonetmenin kayitli kilidini ASLA ezmez."""
    if not isinstance(taslak, dict):
        return taslak
    oneri = dict(taslak.get("oneri") or {})
    kilit = kilit_oner(brief_md, anlatim, mevcut_continuity=mevcut_continuity)
    kurallar_tr = dict(oneri.get("kurallar_tr") or {}) if isinstance(oneri.get("kurallar_tr"), dict) else {}

    for alan in ("capture_lock", "grade_lock"):
        if alan in kilit["korunan"]:
            # Yonetmenin zaten kaydettigi kilitli deger korunur, asla ezilmez.
            oneri[alan] = kilit[alan]
            if kilit[f"{alan}_tr"]:
                kurallar_tr[alan] = kilit[f"{alan}_tr"]
        elif kilit[alan] and sablon_kilit_mi(oneri.get(alan)):
            oneri[alan] = kilit[alan]
            if kilit[f"{alan}_tr"] and not str(kurallar_tr.get(alan) or "").strip():
                kurallar_tr[alan] = kilit[f"{alan}_tr"]

    if kurallar_tr:
        oneri["kurallar_tr"] = kurallar_tr
    return {**taslak, "oneri": oneri}
