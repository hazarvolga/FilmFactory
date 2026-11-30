#!/usr/bin/env python3
"""sinema-studyo Sosyal Merkez koprusu (F8 Faz 1): yalniz TASLAK gonderir, asla yayinlamaz.

Sosyal Merkez ayri bir Tauri masaustu uygulamasidir; MCP stdio ikilisi (`sosyal-merkez-mcp`) satir bazli JSON-RPC 2.0 konusur.
FilmFactory yalniz uc araci cagirir (IZINLI_ARACLAR): get_status, list_accounts, create_draft. publish_post, schedule/publish CLI,
approve_post, reply_to_comment ve gerisi kodda yoktur; izinli olmayan ad process baslamadan reddedilir.

Kurallar: varsayilan dry_run=True; gercek taslak yalniz dry_run=False + onay=True + on kosullar bos iken. Hesap sirlari
FilmFactory'ye hic girmez (list_accounts sirsiz doner, biz yalniz id/platform/ad aliriz).

  sosyal.py hesaplar | durum | taslak <film> --hesap N --kind video|reel|short|post [--govde M] [--planli ISO] [--gercek --onay]
  (ayni komutlar `sinema.py sosyal-merkez ...` ile de calisir)
"""
import argparse
import json
import os
import re
import select
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

VARSAYILAN_IKILI = "/Applications/Sosyal Merkez.app/Contents/MacOS/sosyal-merkez-mcp"
IKILI_ENV = "SOSYAL_MERKEZ_MCP"
AJAN_ADI = "filmfactory"
PROTOKOL_SURUMU = "2025-06-18"
ISTEK_ZAMAN_ASIMI_SN = 15.0
IZINLI_ARACLAR = frozenset({"get_status", "list_accounts", "create_draft"})
KINDLAR = ("post", "video", "reel", "short")
DIKEY_KINDLAR = ("reel", "short")
VIDEO_UZANTILAR = (".mp4", ".mov")
RESIM_UZANTILAR = (".png", ".jpg", ".jpeg")
GOVDE_MAX = 5000
KRITIK_SATIRI = re.compile(r"^\s*(?:[-*]\s*)?(?:KRITIK|KRİTİK|Kritik|kritik)\s*:")


class SosyalMerkezHata(Exception):
    """kod: kurulu_degil | zaman_asimi | protokol | arac_hatasi | izinsiz | gecersiz."""

    def __init__(self, mesaj, kod="protokol"):
        super().__init__(mesaj)
        self.kod = kod


# ---------------------------------------------------------------- MCP stdio istemcisi
def ikili_yolu():
    yol = os.environ.get(IKILI_ENV) or VARSAYILAN_IKILI
    if not (os.path.isfile(yol) and os.access(yol, os.X_OK)):
        raise SosyalMerkezHata(
            "Sosyal Merkez uygulamasi bulunamadi (beklenen: /Applications/Sosyal Merkez.app). Uygulamayi kurun, sonra tekrar deneyin.",
            "kurulu_degil")
    return yol


class _Oturum:
    """Tek kullanimlik MCP oturumu; cikista surec her kosulda sonlandirilir."""

    def __init__(self, zaman_asimi=ISTEK_ZAMAN_ASIMI_SN):
        self.zaman_asimi = zaman_asimi
        self.proc = None
        self.tampon = b""
        self.sonraki_id = 0
        self.surum = None

    def __enter__(self):
        yol = ikili_yolu()
        env = {**os.environ, "SOSYAL_MERKEZ_AGENT": AJAN_ADI}
        try:
            self.proc = subprocess.Popen([yol], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        except OSError as e:
            raise SosyalMerkezHata(f"Sosyal Merkez baslatilamadi: {e}", "kurulu_degil") from e
        try:
            bilgi = self._istek("initialize", {"protocolVersion": PROTOKOL_SURUMU, "capabilities": {},
                                               "clientInfo": {"name": "filmfactory", "version": "1"}})
            self.surum = ((bilgi or {}).get("serverInfo") or {}).get("version")
            self._gonder({"jsonrpc": "2.0", "method": "notifications/initialized"})
        except BaseException:
            self._temizle()
            raise
        return self

    def __exit__(self, *_a):
        self._temizle()
        return False

    def _temizle(self):
        p, self.proc = self.proc, None
        if p is None:
            return
        for akis in (p.stdin, p.stdout):
            try:
                if akis:
                    akis.close()
            except OSError:
                pass
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait(timeout=2)

    def _gonder(self, mesaj):
        try:
            self.proc.stdin.write((json.dumps(mesaj, ensure_ascii=False) + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except (OSError, ValueError) as e:
            raise SosyalMerkezHata(f"Sosyal Merkez'e yazilamadi: {e}", "protokol") from e

    def _satir(self, bitis):
        fd = self.proc.stdout.fileno()
        while b"\n" not in self.tampon:
            kalan = bitis - time.monotonic()
            if kalan <= 0:
                raise SosyalMerkezHata("Sosyal Merkez zaman asimina ugradi (yanit gelmedi).", "zaman_asimi")
            hazir, _, _ = select.select([fd], [], [], kalan)
            if not hazir:
                continue
            parca = os.read(fd, 65536)
            if not parca:
                raise SosyalMerkezHata("Sosyal Merkez beklenmedik sekilde kapandi.", "protokol")
            self.tampon += parca
        satir, _, self.tampon = self.tampon.partition(b"\n")
        return satir.decode("utf-8", "replace").strip()

    def _istek(self, yontem, params):
        self.sonraki_id += 1
        kimlik = self.sonraki_id
        self._gonder({"jsonrpc": "2.0", "id": kimlik, "method": yontem, "params": params})
        bitis = time.monotonic() + self.zaman_asimi
        while True:
            satir = self._satir(bitis)
            if not satir:
                continue
            try:
                yanit = json.loads(satir)
            except ValueError:
                continue                                  # log gurultusu
            if not isinstance(yanit, dict) or yanit.get("id") != kimlik:
                continue                                  # bildirim ya da baska yanit
            if yanit.get("error"):
                raise SosyalMerkezHata(f"Sosyal Merkez hatasi: {(yanit['error'] or {}).get('message', yanit['error'])}", "arac_hatasi")
            return yanit.get("result")

    def arac(self, ad, args):
        if ad not in IZINLI_ARACLAR:                      # surec baslamadan once de kontrol edilir (_cagir), burada ikinci kilit
            raise SosyalMerkezHata(f"'{ad}' araci FilmFactory icin yasak (yalniz {', '.join(sorted(IZINLI_ARACLAR))}).", "izinsiz")
        sonuc = self._istek("tools/call", {"name": ad, "arguments": args}) or {}
        metin = "".join(c.get("text", "") for c in (sonuc.get("content") or []) if isinstance(c, dict))
        if sonuc.get("isError"):
            raise SosyalMerkezHata(f"Sosyal Merkez araci '{ad}' hata verdi: {metin[:400]}", "arac_hatasi")
        try:
            return json.loads(metin) if metin else None
        except ValueError:
            return metin


def _cagir(ad, args, zaman_asimi=ISTEK_ZAMAN_ASIMI_SN):
    """Izinli arac cagrisi: allowlist surec baslamadan once uygulanir."""
    if ad not in IZINLI_ARACLAR:
        raise SosyalMerkezHata(f"'{ad}' araci FilmFactory icin yasak (yalniz {', '.join(sorted(IZINLI_ARACLAR))}).", "izinsiz")
    with _Oturum(zaman_asimi) as o:
        return o.arac(ad, args)


# ---------------------------------------------------------------- acik API: hesap ve durum
def hesaplar(film=None):
    """[{id, platform, ad}] (sirsiz). `film` yalniz imza uyumu icindir."""
    ham = _cagir("list_accounts", {})
    if isinstance(ham, dict):
        ham = ham.get("accounts") or ham.get("hesaplar") or []
    cikti = []
    for h in ham if isinstance(ham, list) else []:
        if isinstance(h, dict) and h.get("id") is not None:
            cikti.append({"id": h["id"], "platform": str(h.get("platform") or ""),
                          "ad": str(h.get("display_name") or h.get("ad") or h.get("name") or h.get("handle") or "")})
    return cikti


def durum():
    """{kurulu, surum?, hata?}; hicbir kosulda istisna atmaz."""
    try:
        with _Oturum() as o:
            surum = o.surum
            try:
                o.arac("get_status", {})
            except SosyalMerkezHata as e:
                return {"kurulu": True, "surum": surum, "hata": str(e)}
            return {"kurulu": True, "surum": surum}
    except SosyalMerkezHata as e:
        return {"kurulu": False, "hata": str(e)}


# ---------------------------------------------------------------- film yardimcilari
def _film(film):
    return Path(film).expanduser().resolve()


def _json(yol):
    try:
        v = json.loads(Path(yol).read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def _icinde(film, yol):
    try:
        return Path(yol).resolve().is_relative_to(_film(film))
    except (OSError, ValueError):
        return False


def _dosyalar(klasor, uzantilar, film):
    if not klasor.is_dir():
        return []
    ad = [p for p in klasor.rglob("*") if p.is_file() and p.suffix.lower() in uzantilar and _icinde(film, p)]
    return sorted(ad, key=lambda p: (p.stat().st_mtime, p.name))


def master_bul(film):
    """08_teslim/masters altindaki en yeni mp4/mov (yoksa None)."""
    m = _dosyalar(_film(film) / "08_teslim" / "masters", VIDEO_UZANTILAR, film)
    return m[-1] if m else None


def dikey_kesim_bul(film):
    """08_teslim/sosyal altindaki en yeni mp4/mov kesim (yoksa None)."""
    m = _dosyalar(_film(film) / "08_teslim" / "sosyal", VIDEO_UZANTILAR, film)
    return m[-1] if m else None


def _boyut(yol):
    """(genislik, yukseklik) ya da None (ffprobe yok/okunamadi)."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "json", str(yol)], capture_output=True, text=True, timeout=20)
        s = json.loads(r.stdout)["streams"][0]
        return int(s["width"]), int(s["height"])
    except (OSError, ValueError, KeyError, IndexError, subprocess.TimeoutExpired):
        return None


def onerilen_kind(film):
    return "reel" if dikey_kesim_bul(film) else "video"


def medya_sec(film, kind):
    """Kind icin gonderilecek medya: dikey kindlar 08_teslim/sosyal kesimi, digerleri master."""
    return dikey_kesim_bul(film) if kind in DIKEY_KINDLAR else master_bul(film)


def _medya_coz(film, medya_yolu):
    """Goreli ya da mutlak yolu film klasoru icinde cozer; disari cikarsa SosyalMerkezHata('gecersiz')."""
    if not medya_yolu or "\x00" in str(medya_yolu):
        raise SosyalMerkezHata("Medya yolu bos ya da gecersiz.", "gecersiz")
    p = Path(medya_yolu)
    aday = (p if p.is_absolute() else _film(film) / p).resolve()
    if not aday.is_relative_to(_film(film)):
        raise SosyalMerkezHata("Medya yolu film klasorunun disina cikamaz.", "gecersiz")
    return aday


def on_kosullar(film, kind=None, medya_yolu=None):
    """Turkce engel listesi (bos = hazir). kind/medya_yolu verilirse onlar da denetlenir."""
    from _dramaturji_yuvasi import _ai_seffaflik

    film = _film(film)
    engel = []
    if master_bul(film) is None:
        engel.append("08_teslim/masters altinda mp4/mov master video yok; once master uretin.")
    rapor = film / "08_teslim" / "LICENSE_REPORT.md"
    if not rapor.is_file():
        engel.append("08_teslim/LICENSE_REPORT.md yok; once `sinema.py lisans` raporunu uretin.")
    else:
        try:
            satirlar = rapor.read_text(encoding="utf-8").splitlines()
        except OSError:
            satirlar = []
        if any(KRITIK_SATIRI.match(s) for s in satirlar):
            engel.append("Lisans raporunda KRITIK engel var; cozulmeden sosyal tasliga gonderilemez.")
    for msg in _ai_seffaflik(_json(film / "02_senaryo" / "senaryo.json")):
        engel.append(f"AI/telif seffaflik beyani eksik ({msg.split(':', 1)[0]}): yonetmen senaryo ayarlarinda beyan etmeli.")
    if kind is not None and kind not in KINDLAR:
        engel.append(f"Gecersiz tur '{kind}' (gecerli: {', '.join(KINDLAR)}).")
    if medya_yolu is not None:
        engel += _medya_engelleri(film, kind, medya_yolu)
    return engel


def _medya_engelleri(film, kind, medya_yolu):
    try:
        p = _medya_coz(film, medya_yolu)
    except SosyalMerkezHata as e:
        return [str(e)]
    if not p.is_file():
        return [f"Medya dosyasi yok: {medya_yolu}"]
    uz = p.suffix.lower()
    if kind == "post":
        gecerli = VIDEO_UZANTILAR + RESIM_UZANTILAR
    else:
        gecerli = VIDEO_UZANTILAR
    if uz not in gecerli:
        return [f"'{kind}' icin {'/'.join(gecerli)} medya gerekir (verilen: {uz or 'uzantisiz'})."]
    if kind in DIKEY_KINDLAR:
        b = _boyut(p)
        if b is None:
            return ["Dikey medya dogrulanamadi (ffprobe okuyamadi); reel/short icin 9:16 kesim gerekir."]
        if b[1] <= b[0]:
            return [f"'{kind}' icin dikey (9:16) medya gerekir; verilen {b[0]}x{b[1]}. `sinema.py sosyal kisa` ile dikey kesim uretin."]
    return []


# ---------------------------------------------------------------- varsayilan govde
def _baslik(film):
    for dosya, onek in (("00_brief/brief.md", "# Brief:"), ("STATE.md", "# STATE:")):
        try:
            ilk = (_film(film) / dosya).read_text(encoding="utf-8").splitlines()[0]
        except (OSError, IndexError):
            continue
        if ilk.startswith(onek) and ilk[len(onek):].strip() and "{{" not in ilk:
            return ilk[len(onek):].strip()
    return _film(film).name


def _logline(film):
    import _brief_temel
    amac = (_brief_temel.brief_alan(film, "amac") or "").strip()
    if amac and amac.lower() not in ("test",):
        return amac.splitlines()[0][:200]
    try:
        for s in (_film(film) / "02_senaryo" / "sinopsis.md").read_text(encoding="utf-8").splitlines():
            s = s.strip()
            if s and not s.startswith("#"):
                return (s.split(". ")[0].rstrip(".") + ".")[:200]
    except OSError:
        pass
    return ""


def varsayilan_govde(film):
    ai = _json(_film(film) / "02_senaryo" / "senaryo.json").get("dramaturji_ayar")
    satirlar = [_baslik(film)]
    log = _logline(film)
    if log:
        satirlar.append(log)
    if isinstance(ai, dict) and ai.get("ai_kullanimi") is True:
        satirlar.append("Bu film yapay zeka destegiyle uretilmistir.")
    return "\n\n".join(satirlar)


# ---------------------------------------------------------------- taslak
def _zaman_dogrula(planli_zaman):
    if planli_zaman in (None, ""):
        return None
    try:
        datetime.fromisoformat(str(planli_zaman).replace("Z", "+00:00"))
    except ValueError as e:
        raise SosyalMerkezHata(f"Planli zaman ISO bicimde olmali (orn. 2026-12-01T18:00:00+03:00): {planli_zaman}", "gecersiz") from e
    return str(planli_zaman)


def taslak(film, hesap_id, kind, govde, medya_yolu, planli_zaman=None, dry_run=True, onay=False):
    """Sosyal Merkez'e TASLAK yazar (asla yayinlamaz). dry_run=True: uygulama onizlemesi, hicbir sey yazilmaz.
    Gercek taslak (dry_run=False) onay=True ve bos on_kosullar ister; aksi SosyalMerkezHata('gecersiz'/'izinsiz')."""
    if isinstance(hesap_id, bool) or not isinstance(hesap_id, int):
        raise SosyalMerkezHata("hesap_id tam sayi olmali.", "gecersiz")
    if kind not in KINDLAR:
        raise SosyalMerkezHata(f"Gecersiz tur '{kind}' (gecerli: {', '.join(KINDLAR)}).", "gecersiz")
    govde = str(govde or "").strip()
    if not govde or len(govde) > GOVDE_MAX:
        raise SosyalMerkezHata(f"Govde bos olamaz ve en fazla {GOVDE_MAX} karakter olmalidir.", "gecersiz")
    medya = _medya_coz(film, medya_yolu)
    zaman = _zaman_dogrula(planli_zaman)
    if not dry_run:
        if onay is not True:
            raise SosyalMerkezHata("Gercek taslak icin yonetmenin acik onayi (onay=True) gerekir.", "izinsiz")
        engel = on_kosullar(film, kind, str(medya))
        if engel:
            raise SosyalMerkezHata("On kosullar saglanmadi: " + " | ".join(engel), "gecersiz")
    args = {"account_id": hesap_id, "kind": kind, "body": govde, "media_paths": [str(medya)], "dry_run": bool(dry_run)}
    if zaman:
        args["scheduled_at"] = zaman
    return _cagir("create_draft", args)


# ---------------------------------------------------------------- CLI
def _cikti(veri):
    print(json.dumps(veri, ensure_ascii=False, indent=1))


def cli(argv):
    import _ortak
    ap = argparse.ArgumentParser(prog="sinema.py sosyal", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    alt.add_parser("hesaplar")
    alt.add_parser("durum")
    p = alt.add_parser("taslak")
    p.add_argument("film")
    p.add_argument("--hesap", type=int, required=True)
    p.add_argument("--kind", choices=KINDLAR, default=None)
    p.add_argument("--govde")
    p.add_argument("--medya")
    p.add_argument("--planli")
    p.add_argument("--gercek", action="store_true", help="dry-run yerine gercek taslak (--onay ile birlikte)")
    p.add_argument("--onay", action="store_true", help="yonetmenin acik onayi (yalniz --gercek ile anlamli)")
    a = ap.parse_args(argv)
    try:
        if a.komut == "hesaplar":
            _cikti({"hesaplar": hesaplar()})
        elif a.komut == "durum":
            _cikti(durum())
        else:
            film = _ortak.film_yolu(a.film)
            kind = a.kind or onerilen_kind(film)
            medya = a.medya or (str(medya_sec(film, kind)) if medya_sec(film, kind) else None)
            if medya is None:
                _ortak.hata("Gonderilecek medya bulunamadi (08_teslim/masters ya da 08_teslim/sosyal bos).", 2)
            engel = on_kosullar(film, kind, medya)
            if engel:
                _cikti({"on_kosullar": engel})
                sys.exit(2)
            if a.gercek and not a.onay:
                _ortak.hata("Gercek taslak icin --gercek ile birlikte --onay (yonetmen onayi) gerekir; hicbir sey gonderilmedi.", 2)
            sonuc = taslak(film, a.hesap, kind, a.govde or varsayilan_govde(film), medya, a.planli,
                           dry_run=not a.gercek, onay=a.onay)
            _cikti({"ok": True, "dry_run": not a.gercek, ("taslak" if a.gercek else "plan"): sonuc})
    except SosyalMerkezHata as e:
        print(f"HATA: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    cli(sys.argv[1:])
