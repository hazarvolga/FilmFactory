"""Code ile Uret serbest katman: istem kurucu ve yerel kod modeli (MLX-Serve Qwen3-Coder) cagrisi.

Istem: S1 sahne sozlesmesi + `kod_runtime/API.md` aynen + statik kural listesi (S7) + LOOK=0 kurali,
en fazla 2 genel ve 2 stil ornegi, plan baglami (plan metni, Look DNA'nin yalniz isik alanlari,
continuity kimlikleri, stil paketi, set, sure, tohum) ve onceki turlarin ihlal/elestiri notlari.
Testler gercek modeli cagirmaz: `gonder` enjekte edilir ya da `kayitli_gonder` kayitli yanit okur.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import _kod_runtime
import _kod_tarif
import _ortak

MAX_TOKEN = 6000
SICAKLIK = 0.2
ZAMAN_ASIMI_SN = 300
ORNEK_SAYISI = 2
STIL_ORNEK_SAYISI = 2
YANIT_SEMASI: dict[str, Any] = {
    "type": "object",
    "properties": {
        "modul": {"type": "string"},
        "aciklama": {"type": "string"},
        "kullanilan_parcalar": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["modul", "aciklama", "kullanilan_parcalar"],
    "additionalProperties": False,
}
SEMA_ADI = "kod_sahne_modulu"

SOZLESME = """Sen FilmFactory için Three.js sahne modülü yazan bir kod modelisin. Yalnız tek bir ES modülü yaz.
Sözleşme:
export const duration = 4.0;              // sayı literali, 0.5 ile 60 saniye arası
export async function init(ctx) { ... }   // dünyayı bir kez kur
export function renderAt(t) { ... }       // t saniye; yalnız t ve init durumuna bağlı, kareler arası durum taşıma
İsteğe bağlı: export function bake(ctx) { return Float32Array; }
Rastgele her şey ctx.rand() ya da ctx.prng(ad) ile, gürültü ctx.gurultu ile gelir. Kamera ctx.kameraHost doğruysa
modül kamerayı hareket ettirmez. Bloom ve alan derinliği yalnız ctx.post üzerinden kullanılır.
Renk tonu, grade, LUT, grain, film efekti, sepya, doygunluk ya da ton eşleme ayarı yok (LOOK=0): renk ayrı katmanda
verilir, sen ışığı tarif edersin. Yanıtı {"modul", "aciklama", "kullanilan_parcalar"} JSON nesnesi olarak ver."""

KURALLAR: tuple[tuple[str, str], ...] = (
    ("math_random", "Math.random yasak; ctx.rand() ya da ctx.prng(ad) kullan."),
    ("date_now", "Date.now, argümansız new Date() ya da Date(), Intl.DateTimeFormat ve Temporal yasak; zaman yalnız "
                 "renderAt(t) argümanından gelir."),
    ("kripto", "crypto yasak; rastgelelik yalnız ctx.rand() ya da ctx.prng(ad) ile."),
    ("performance_now", "performance.now yasak."),
    ("ag_erisimi", "fetch, XMLHttpRequest, WebSocket, EventSource, sendBeacon, importScripts yasak."),
    ("dis_import", "http, https, data, blob adresinden ya da dinamik import() ile modül yükleme yasak."),
    ("import_disi", "Yalnız izinli importlar: three, three/webgpu, three/tsl, izinli three/addons dosyaları, ff/*."),
    ("zamanlayici", "setTimeout, setInterval, requestAnimationFrame, requestIdleCallback, setAnimationLoop, Clock yasak."),
    ("eval", "eval, Function ve new Function yasak."),
    ("dom_disi", "document.cookie, localStorage, sessionStorage, indexedDB, window.parent, top, opener, postMessage yasak."),
    ("look0", "Grade, LUT, grain, film, sepya, ton eşleme ve renk uzayı ataması yasak; bloom ve DOF yalnız ctx.post."),
    ("sozlesme", "duration, init ve renderAt dışa aktarılmalı; duration 0.5 ile 60 arası sayı literali."),
    ("boyut", "Modül en fazla 65536 bayt."),
    ("kacis", "constructor zinciri, globalThis/window/self üzerinde hesaplanmış anahtar ya da desen, Image, Worker, "
              "SharedWorker, location, Reflect, Proxy, with ve URL ile yükleyici (TextureLoader, FileLoader, "
              "loader.load) yasak; varlık yalnız ctx.varlik.glb ile."),
)
_KOD_BLOGU_RE = re.compile(r"```(?:js|javascript|mjs)?[ \t]*\n(.*?)```", re.S)

Gonder = Callable[[dict[str, Any]], dict[str, Any]]


def _film_adi(film: Path) -> str:
    try:
        sl = json.loads((Path(film) / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
        return str(sl.get("film") or Path(film).name)
    except (OSError, ValueError):
        return Path(film).name


def _stil_bilgisi(stil: str | None) -> dict[str, Any] | None:
    if not stil:
        return None
    kok = _kod_runtime.runtime_kok() / "stiller" / str(stil)
    paket: Any = None
    try:
        paket = json.loads((kok / "paket.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        paket = None
    istem_yol = kok / "istem.md"
    istem = istem_yol.read_text(encoding="utf-8") if istem_yol.is_file() else ""
    return {"id": str(stil), "paket": paket, "istem": istem}


def _continuity(film: Path, shot: dict[str, Any]) -> dict[str, Any]:
    import _kod_sahne3d
    kimlikler = sorted(_kod_sahne3d.plan_varlik_adlari(shot))
    glb = [str(v["ad"]) for v in _kod_sahne3d.glb_varliklari_bul(film, shot)]
    return {"kimlikler": kimlikler, "glb": glb}


def baglam_topla(film: Path, shot: dict[str, Any]) -> dict[str, Any]:
    """Istem icin plan baglami; Look DNA'dan yalniz isik alanlari gelir (LOOK=0)."""
    import kod
    set_id = shot.get("kod_set")
    return {
        "plan_metni": kod.plan_metni(shot, _film_adi(film)),
        "look_isik": _kod_runtime.look_isik(film),
        "continuity": _continuity(film, shot),
        "stil": _stil_bilgisi(shot.get("kod_stil")),
        "set": _kod_tarif.set_oku(film, set_id) if set_id else None,
        "sure_s": max(0.5, float(shot.get("duration_s") or 4.0)),
        "seed": _kod_runtime.plan_seed(shot),
        "kamera_host": bool(set_id),
    }


def _api_md() -> str:
    yol = _kod_runtime.runtime_kok() / "API.md"
    return yol.read_text(encoding="utf-8") if yol.is_file() else "(API.md bulunamadı)"


def _ornekler(klasor: Path, sayi: int) -> list[tuple[str, str]]:
    if not klasor.is_dir():
        return []
    return [(p.name, p.read_text(encoding="utf-8")) for p in sorted(klasor.glob("*.mjs"))[:sayi]]


def _sistem_metni(baglam: dict[str, Any]) -> str:
    kurallar = "\n".join(f"- {kural}: {aciklama}" for kural, aciklama in KURALLAR)
    stil = baglam.get("stil") or {}
    orn = _ornekler(_kod_runtime.runtime_kok() / "ornekler", ORNEK_SAYISI)
    if stil.get("id"):
        orn += _ornekler(_kod_runtime.runtime_kok() / "stiller" / stil["id"] / "ornekler", STIL_ORNEK_SAYISI)
    ornek_metni = "\n\n".join(f"Örnek modül ({ad}):\n```js\n{kaynak.rstrip()}\n```" for ad, kaynak in orn)
    stil_metni = f"\nStil paketi ({stil['id']}):\n{stil.get('istem', '').strip()}" if stil.get("id") else ""
    return (f"{SOZLESME}\n\nÇalışma zamanı API belgesi:\n{_api_md().rstrip()}\n\n"
            f"Denetim kuralları (ihlal eden modül render edilmez):\n{kurallar}{stil_metni}\n\n{ornek_metni}").rstrip()


def _tur_notu(tur: dict[str, Any]) -> str:
    satirlar = [f"Tur {tur.get('tur')}: {tur.get('durum')}"]
    for i in tur.get("ihlaller") or []:
        yer = f" (satır {i.get('satir')})" if i.get("satir") else ""
        kare = f" (kare {i.get('kare')})" if i.get("kare") is not None else ""
        satirlar.append(f"- {i.get('kural')}{yer}{kare}: {i.get('mesaj', '')}")
    elestiri = tur.get("elestiri") or {}
    vlm = elestiri.get("vlm") or {}
    for n in vlm.get("notlar") or []:
        satirlar.append(f"- eleştiri: {n}")
    if elestiri.get("benzerlik") is not None:
        satirlar.append(f"- hedef kareye benzerlik: {elestiri['benzerlik']:.2f}")
    return "\n".join(satirlar)


def istem_kur(baglam: dict[str, Any], onceki: list[dict[str, Any]] | None = None,
              duzeltme: str | None = None) -> list[dict[str, str]]:
    """Sistem + baglam + (varsa) onceki turlarin notlari ve yonetmenin duzeltme metni."""
    mesajlar = [
        {"role": "system", "content": _sistem_metni(baglam)},
        {"role": "user", "content": "Sahne bağlamı (JSON):\n" + json.dumps(baglam, ensure_ascii=False, indent=1)},
    ]
    notlar = [_tur_notu(t) for t in onceki or []]
    if duzeltme and duzeltme.strip():
        notlar.append("Yönetmenin düzeltme isteği: " + duzeltme.strip())
    if notlar:
        mesajlar.append({"role": "user", "content": "Önceki denemelerin notları; bunları düzelterek modülün "
                                                    "tamamını yeniden yaz:\n" + "\n\n".join(notlar)})
    return mesajlar


def _kod_modeli(model: str | None) -> str:
    return model or _ortak.ayarlar().get("kod_modeli") or _ortak.VARSAYILAN["kod_modeli"]


def _varsayilan_gonder(govde: dict[str, Any]) -> dict[str, Any]:
    import _yorumcu
    return _yorumcu._post("/v1/chat/completions", govde, timeout=ZAMAN_ASIMI_SN)


def _yanit_coz(icerik: str) -> dict[str, Any]:
    try:
        veri = json.loads(icerik)
    except ValueError:
        veri = None
    if isinstance(veri, dict) and "modul" in veri:
        if not isinstance(veri.get("modul"), str) or not veri["modul"].strip():
            raise ValueError("Kod modeli yanıtında modül metni yok.")
        parcalar = veri.get("kullanilan_parcalar")
        return {"modul": veri["modul"], "aciklama": str(veri.get("aciklama") or ""),
                "kullanilan_parcalar": [str(p) for p in parcalar] if isinstance(parcalar, list) else []}
    m = _KOD_BLOGU_RE.search(icerik or "")
    if m and m.group(1).strip():
        return {"modul": m.group(1), "aciklama": "", "kullanilan_parcalar": []}
    raise ValueError("Kod modeli yanıtı okunamadı: JSON ya da kod bloğu yok.")


def modul_iste(mesajlar: list[dict[str, str]], gonder: Gonder | None = None, model: str | None = None) -> dict[str, Any]:
    """Kod modelinden sahne modulu ister (json_schema); JSON bozuksa ilk ```js blogu kullanilir."""
    govde = {
        "model": _kod_modeli(model), "messages": mesajlar, "temperature": SICAKLIK, "max_tokens": MAX_TOKEN,
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": SEMA_ADI, "strict": True, "schema": YANIT_SEMASI}},
    }
    yanit = (gonder or _varsayilan_gonder)(govde)
    try:
        icerik = yanit["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as e:
        raise ValueError("Kod modeli yanıt kabuğu bozuk.") from e
    return _yanit_coz(str(icerik or ""))


class KayitliGonderici:
    """Kayitli yanit okuyucu: her cagrida siradaki `<n>.yanit.json`'u dondurur; ag kullanmaz."""

    def __init__(self, dizin: Path) -> None:
        self.dizin = Path(dizin)
        self.gonderilenler: list[dict[str, Any]] = []

    def __call__(self, govde: dict[str, Any]) -> dict[str, Any]:
        self.gonderilenler.append(govde)
        yol = self.dizin / f"{len(self.gonderilenler)}.yanit.json"
        if not yol.is_file():
            raise FileNotFoundError(f"Kayıtlı yanıt kalmadı: {yol}")
        return json.loads(yol.read_text(encoding="utf-8"))


def kayitli_gonder(dizin: Path) -> KayitliGonderici:
    return KayitliGonderici(dizin)


def model_bosalt(model: str | None = None) -> None:
    """Kod modelini bellekten bosaltir (48 GB guvenligi)."""
    import _yorumcu
    _yorumcu.bosalt(_kod_modeli(model))
