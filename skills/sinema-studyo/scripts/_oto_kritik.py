"""Pilotun gerceklik kritik nesne adimlari (kaynak bulma, kaynaktan referans, nesne denetimi); bkz. _kaynak.py, _yapi.py.

`calis(adim_id, komut, args) -> (rc, out, err)` oto.py'nin calistirici kapanisidir (yurutulen komutlar rapora yazilir).
Kaynak bulunamamasi ya da agin gitmesi pilotu DURDURMAZ: nesne sifirdan uretim yoluna duser ve uyari cikar.
"""
import json
from pathlib import Path

import _kaynak
import _ortak
import _yapi


def _cont(film):
    return _ortak.json_oku(Path(film) / "continuity.json", {}) or {}


def kaynak_arama_acik():
    """Pilotun Commons'ta kaynak aramasi (ag) yalniz ayarda `kaynak_arama: true` ise yapilir; varsayilan cevrimdisi."""
    return bool(_ortak.ayarlar().get("kaynak_arama"))


def kritik_nesneler(film):
    return {nid: k for nid, k in (_cont(film).get("objects") or {}).items() if isinstance(k, dict) and k.get("kritik") is True}


def kaynak_durumu(film):
    """(kritik, kaynakli, kaynaksiz_isaretli, bekleyen) nesne kimlikleri."""
    kritik = kritik_nesneler(film)
    secili = [n for n, v in kritik.items() if v.get("kaynak_secili")]
    yok = [n for n, v in kritik.items() if not v.get("kaynak_secili") and v.get("kaynak_yok")]
    bekleyen = [n for n in kritik if n not in secili and n not in yok] if kaynak_arama_acik() else []     # arama kapaliyken bekleyen yok
    return list(kritik), secili, yok, bekleyen


def _json(out):
    try:
        j = json.loads(out)
        return j if isinstance(j, dict) else {}
    except ValueError:
        return {}


def kaynaklar_yurut(film, calis, uyarilar):
    """Kaynagi olmayan her kritik nesne icin: ara + puanla; yeterli aday varsa otomatik sec (+ yapi karti)."""
    f = str(film)
    for nid in kaynak_durumu(film)[3]:
        rc, out, err = calis("kaynaklar", "gorsel", ["kaynak", f, "--nesne", nid, "--json"])
        if rc != 0:
            neden = (err or out or "").strip()[-160:]
            _kaynak.yok_isaretle(film, nid, f"ag veya model erisilemedi: {neden}")
            uyarilar.append(f"{nid}: gercek kaynak aranamadi ({neden}); aramayi yeniden deneyin ya da fotograf ekleyin.")
            continue
        j = _json(out)
        iyi = j.get("en_iyi")
        if not iyi:
            if j.get("adaylar"):
                en_yuksek = max(a.get("puan", 0) for a in j["adaylar"])
                _kaynak.yok_isaretle(film, nid, f"otomatik secilemedi (en iyi puan {en_yuksek}/10); galeriden secebilirsiniz")
                uyarilar.append(f"{nid}: kaynak otomatik secilemedi (en iyi aday {en_yuksek}/10); galeriden secin ya da fotograf ekleyin.")
            else:
                _kaynak.yok_isaretle(film, nid, "uygun aday bulunamadi")
                uyarilar.append(f"{nid}: kaynak bulunamadi (uygun lisansli aday yok); sifirdan uretilecek, gerekirse fotograf ekleyin.")
            continue
        rc, out, err = calis("kaynaklar", "gorsel", ["kaynak-sec", f, "--nesne", nid, "--dosya", iyi, "--kaynak", "otomatik", "--json"])
        if rc != 0:
            uyarilar.append(f"{nid}: kaynak secilemedi ({(err or out or '').strip()[-120:]})")
        elif _json(out).get("uyari"):
            uyarilar.append(f"{nid}: {_json(out)['uyari']}")
    return None


def referans_argv(film, nid):
    """Kaynakli kritik nesne icin `gorsel revize --foto` argumanlari (sifirdan cizim yok); kaynak yoksa None (eski yol)."""
    k = kritik_nesneler(film).get(nid)
    if not k or not k.get("kaynak_secili"):
        return None
    kart = _yapi.kart_metni(_yapi.kart_oku(k))
    talimat = _ortak.sureklilik_tarifi(k) + (f". Structure: {kart}" if kart else "")
    return ["revize", str(film), "--nesne", nid, "--dosya", k["kaynak_secili"], "--talimat", talimat, "--foto"]


def denetlenecek_nesneler(film, shot):
    """Planin props'undan kritik ve yapi kartli nesneler (kart yoksa denetlenecek bir sey yok)."""
    kritik = kritik_nesneler(film)
    return [p for p in shot.get("props") or [] if p in kritik and _yapi.kart_oku(kritik[p])]


def nesne_denetle(film, kare, nid, calis):
    """(gecti | None, sonuc | None): None = goru modeli denetleyemedi (kapi uygulanmaz)."""
    rc, out, _ = calis("keyframes", "gorsel", ["denetle", kare, "--film", str(film), "--kart", nid, "--json"])
    j = _json(out) if rc == 0 else {}
    return (bool(j.get("gecti")), j) if "gecti" in j else (None, None)
