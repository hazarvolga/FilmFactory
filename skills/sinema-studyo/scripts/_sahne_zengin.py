"""Plan listesi sahnelerinin BOS alanlarini (mekan, saat, karakter, nesne, ses) kayitli kimliklerle zenginlestirir.

Plan listesi yolunda sahne yalniz yonetmenin cumlesini tasir (model yok). Kimlikler kabul edildikten sonra bu modul, sahne metninden
yalniz KAYITLI kimlik kimliklerini secer ve kisa Turkce ses notlari onerir. Kural: yonetmenin cumlesi (olay) ve dolu alanlar asla degismez,
kayitsiz kimlik atilir, onayli senaryoya dokunulmaz, yazmadan once v1 yedegi alinir.
"""
import json
import re
from pathlib import Path

import _bulut_kullanim
import _mlx_istemci
import _ortak
import _prompt_saglayici
import _senaryo
import _sureklilik
import _yorumcu

PARCA = 8                  # buyuk / BYOK modelde tek istekte sahne sayisi
PARCA_KUCUK = 4            # yerel kucuk modelde parca boyutu (8 -> 4)
MAX_TOKEN_SAHNE = 400      # yerel kucuk modelde sahne basi token butcesi (220 -> 400)
MAX_TOKEN_SAHNE_BUYUK = 320
KUCUK_MODEL_ESIK_B = 20.0
_BOYUT_B_RE = re.compile(r"(?:^|[-_/e])(\d+(?:\.\d+)?)b(?:\b|[-_])", re.IGNORECASE)
SES_ALANLARI = ("ortam", "muzik", "efekt")
BOS_SES = {"ortam": "", "muzik": "", "efekt": ""}

SISTEM = """You are a script supervisor. For each scene, choose ONLY from the registered ids given in REGISTERED. Never invent an id.
- mekan: one registered location id, or "" when the scene text does not clearly place it.
- saat: one registered time_of_day id, or "" when not clear.
- karakterler: registered character ids that visibly appear in this scene ([] if none).
- nesneler: registered object ids the scene shows or handles ([] if none).
- ses: short TURKISH phrases grounded in the scene text: ortam (ambience), muzik (music), efekt (sound effects). Use "" when the text gives
  no basis; do not invent events.
Return JSON only. Keep the scene ids exactly as given."""

_SES_SEMA = {"type": "object", "additionalProperties": False, "required": list(SES_ALANLARI),
             "properties": {k: {"type": "string"} for k in SES_ALANLARI}}
SEMA = {
    "type": "object", "additionalProperties": False, "required": ["sahneler"],
    "properties": {"sahneler": {"type": "array", "items": {
        "type": "object", "additionalProperties": False,
        "required": ["id", "mekan", "saat", "karakterler", "nesneler", "ses"],
        "properties": {"id": {"type": "string"}, "mekan": {"type": "string"}, "saat": {"type": "string"},
                       "karakterler": {"type": "array", "items": {"type": "string"}},
                       "nesneler": {"type": "array", "items": {"type": "string"}}, "ses": _SES_SEMA}}}},
}


class ZenginHatasi(Exception):
    def __init__(self, kod, mesaj):
        super().__init__(mesaj)
        self.kod = kod
        self.mesaj = mesaj


class _KesildiHatasi(ZenginHatasi):
    """finish_reason == 'length' icin ic sinyal (parca yariya inip yeniden denenir)."""


def kucuk_model_mi(model=None):
    """BYOK ucu buyuk sayilir; yerel modelde parametre boyutu < 20B (or. gemma-4-e4b, 7b, 14b) ya da belirsizse kucuk."""
    if model is None:
        try:
            if _yorumcu.hikaye_uc() is not None:
                return False
        except _prompt_saglayici.SaglayiciHatasi:
            pass
        model = _yorumcu.hikaye_modeli()
    ad = str(model or "").strip()
    if not ad:
        return True
    if ad == _prompt_saglayici.BYOK_ID:
        return False
    m = _BOYUT_B_RE.search(ad)
    if m:
        return float(m.group(1)) < KUCUK_MODEL_ESIK_B
    return True


def butce_sec(model=None):
    """Modele gore (parca_boyutu, sahne_basi_token) doner."""
    if kucuk_model_mi(model):
        return PARCA_KUCUK, MAX_TOKEN_SAHNE
    return PARCA, MAX_TOKEN_SAHNE_BUYUK


def _kayitli(film):
    """{'locations': [(id, tr), ...], ...}: yalniz kimlik ve kisa Turkce etiket modele gider."""
    cont = _ortak.json_oku(Path(film) / "continuity.json", {}) or {}
    cikti = {}
    for grup in ("characters", "locations", "time_of_day", "objects"):
        satirlar = []
        for kid, kayit in (cont.get(grup) or {}).items():
            tr = kayit.get("tr") if isinstance(kayit, dict) else ""
            satirlar.append((kid, str(tr or "")[:80]))
        cikti[grup] = satirlar
    return cikti


def _bekleyen(film):
    return [s for s in _senaryo.yukle(film).get("sahneler") or [] if not s.get("zenginlestirildi")]


def _istem(kayit, parca):
    kimlikler = "\n".join(f"{g}: " + ", ".join(f"{i} ({t})" if t else i for i, t in kayit[g]) for g in ("locations", "time_of_day", "characters", "objects"))
    sahneler = json.dumps([{"id": s["id"], "baslik": s.get("baslik", ""), "olay": s.get("olay") or s.get("ozet", "")} for s in parca], ensure_ascii=False)
    return f"REGISTERED:\n{kimlikler}\n\nSAHNELER:\n{sahneler}"


def _cagir(parca, kayit, gonder, token_sahne=None, model=None):
    hedef_model = model or _yorumcu.hikaye_modeli()
    sahne_butce = MAX_TOKEN_SAHNE if token_sahne is None else int(token_sahne)
    govde = {"model": hedef_model, "temperature": 0, "max_tokens": sahne_butce * len(parca) + 200,
             "messages": [{"role": "system", "content": SISTEM}, {"role": "user", "content": _istem(kayit, parca)}],
             "response_format": {"type": "json_schema", "json_schema": {"name": "sahne_zenginlestirme", "strict": True, "schema": SEMA}}}
    gonder = gonder or _yorumcu.hikaye_sohbet
    try:
        yanit = gonder(govde)
        secim = yanit["choices"][0]
        if secim.get("finish_reason") == "length":
            raise _KesildiHatasi(502, "Dil modelinin yaniti kesildi; sahne sayisini azaltip tekrar deneyin.")
        return json.loads(secim["message"]["content"])["sahneler"]
    except ZenginHatasi:
        raise
    except _prompt_saglayici.SaglayiciHatasi as exc:
        raise ZenginHatasi(422 if exc.kod == 2 else exc.kod, exc.mesaj) from None
    except (_mlx_istemci.MlxHatasi, _yorumcu.YorumHatasi) as exc:
        raise ZenginHatasi(503, getattr(exc, "mesaj", None) or str(exc)) from exc
    except OSError as exc:
        raise ZenginHatasi(503, "Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise ZenginHatasi(502, "Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc


def _parca_cagir(parca, kayit, gonder, token_sahne, model):
    """Kesilme algilanirsa (finish_reason == 'length') parca yariya inip yeniden dener; tek sahnede 502."""
    try:
        return _cagir(parca, kayit, gonder, token_sahne=token_sahne, model=model)
    except _KesildiHatasi:
        if len(parca) <= 1:
            raise
        orta = len(parca) // 2
        return (
            _parca_cagir(parca[:orta], kayit, gonder, token_sahne, model)
            + _parca_cagir(parca[orta:], kayit, gonder, token_sahne, model)
        )


def _temizle(ham, kayit, uyarilar):
    # Kimlik karsilastirmasi aksan ve buyuk/kucuk harf farkina dayanikli (suleyman_reis ~ Süleyman_Reis); bos isaretler ("[]", "-") yok sayilir.
    izinli = {g: {_sureklilik.temiz_id(i): i for i, _ in kayit[g]} for g in kayit}

    def sec(deger, grup, sahne_id):
        norm = _sureklilik.temiz_id(deger) if isinstance(deger, str) else ""
        if not norm or norm in {"none", "null", "n_a", "yok"}:
            return ""
        if norm not in izinli[grup]:
            uyarilar.append(f"{sahne_id}: kayitli olmayan {deger} atildi")
            return ""
        return izinli[grup][norm]

    def liste(degerler, grup, sahne_id):
        return list(dict.fromkeys(x for x in (sec(d, grup, sahne_id) for d in degerler or []) if x))

    sahne_id = str(ham.get("id") or "")
    ses = ham.get("ses") if isinstance(ham.get("ses"), dict) else {}
    return {"mekan": sec(ham.get("mekan"), "locations", sahne_id), "saat": sec(ham.get("saat"), "time_of_day", sahne_id),
            "karakterler": liste(ham.get("karakterler"), "characters", sahne_id), "nesneler": liste(ham.get("nesneler"), "objects", sahne_id),
            "ses": {k: str(ses.get(k) or "").strip() for k in SES_ALANLARI}}


def oner(film, gonder=None):
    """{sahneler: {sahne_id: {...}}, uyarilar: [...]}; hicbir dosya yazmaz. Kimlik yoksa 422."""
    film = Path(film)
    with _bulut_kullanim.film_baglami(film):
        kayit = _kayitli(film)
        if not any(kayit.values()):
            raise ZenginHatasi(422, "Önce Görsel dünya > Kadro ve mekânlar bölümünde kimlikleri kabul edin; ayrıntı kayıtlı kimliklerle yazılır.")
        bekleyen = _bekleyen(film)
        model = _yorumcu.hikaye_modeli()
        parca_boyutu, token_sahne = butce_sec(None)
        sonuc, uyarilar = {}, []
        for i in range(0, len(bekleyen), parca_boyutu):
            parca = bekleyen[i:i + parca_boyutu]
            gecerli = {s["id"] for s in parca}
            for ham in _parca_cagir(parca, kayit, gonder, token_sahne, model):
                if ham.get("id") in gecerli:
                    sonuc[ham["id"]] = _temizle(ham, kayit, uyarilar)
        return {"sahneler": sonuc, "uyarilar": uyarilar}


def uygula(film, oneri):
    """Onerinin yalniz BOS alanlarini sahnelere yazar, `zenginlestirildi` isaretler, v1 yedegi alir. Onayli senaryoda 409."""
    film = Path(film)
    hikaye = _ortak.json_oku(film / "02_senaryo" / "hikaye.json", {}) or {}
    if (hikaye.get("senaryo") or {}).get("onay"):
        raise ZenginHatasi(409, "Senaryo onayli; ayrinti yazmak onayi gecersiz kilar. Once onayi geri alin.")
    veri = _senaryo.yukle(film)
    yeni, guncellenen = [], []
    for s in veri.get("sahneler") or []:
        o = oneri.get(s.get("id"))
        if not o:
            yeni.append(s)
            continue
        guncel = {k: o[k] for k in ("mekan", "saat") if o.get(k) and not s.get(k)}
        for k in ("karakterler", "nesneler"):
            if o.get(k) and not s.get(k):
                guncel[k] = list(o[k])
        ses = {**BOS_SES, **(s.get("ses") or {})}
        for k in SES_ALANLARI:
            if (o.get("ses") or {}).get(k) and not ses[k]:
                ses[k] = o["ses"][k]
        if ses != {**BOS_SES, **(s.get("ses") or {})}:
            guncel["ses"] = ses
        yeni.append({**s, **guncel, "zenginlestirildi": True})
        guncellenen.append(s["id"])
    if guncellenen:
        _senaryo.kaydet(film, {**veri, "sahneler": yeni}, yedek_v1=True)
    return {"guncellenen": guncellenen}
