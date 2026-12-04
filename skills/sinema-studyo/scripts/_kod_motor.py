"""Secmeli kod motorlari: cinecode ana motordur; HyperFrames ve Remotion plan ya da proje bazinda secilir.

- cinecode: kod.py'nin kendi capture.mjs hatti (davranis degismez).
- hyperframes: kod.py'nin urettigi 2B HTML sahnesi kok kompozisyona sarilir, `hf-seek` olayi kod.py'nin
  `postMessage({type:'seek', frame})` sozlesmesine kopru kurulur (motorlar/hyperframes, Apache-2.0).
- remotion: yalniz `baslik` ve `jenerik` sablonlari; plan metni props JSON ile verilir (motorlar/remotion).
  Lisans: 4+ calisanli sirketlerde ucretli. `remotion_lisans_kabul` yalniz yonetmenin arayuzden isaretledigi
  alandir; bu modul ve hicbir ajan/pilot onu yazmaz.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

KOD_MOTORLARI = ("cinecode", "hyperframes", "remotion")
VARSAYILAN_MOTOR = "cinecode"
MOTOR_ETIKETLERI = {"cinecode": "cinecode (ana)", "hyperframes": "HyperFrames", "remotion": "Remotion"}
MOTOR_KOK = Path(__file__).resolve().parent.parent / "motorlar"

REMOTION_SABLONLAR = ("baslik", "jenerik")
REMOTION_KOMPOZISYON = {"baslik": "Baslik", "jenerik": "Jenerik"}
HYPERFRAMES_SABLONLAR = ("pafta", "baslik", "veri", "jenerik")   # 3B sablonlar seek mesajini dinlemez
REMOTION_LISANS_NEDENI = "Remotion lisansını yönetmen kabul etmeli (4+ çalışanlı şirketler için ücretli)"
REMOTION_TARAYICI_NEDENI = "Remotion tarayıcısı kurulu değil: motorlar/remotion içinde npx remotion browser ensure"
HEDEF_CRF = "17"                                                 # cinecode capture.mjs ile ayni kalite


def cli_yolu(ad: str) -> Path:
    """Motorun yerel CLI ikilisi: motorlar/<ad>/node_modules/.bin/<ad>."""
    return MOTOR_KOK / ad / "node_modules" / ".bin" / ad


def remotion_tarayici_yolu() -> Path:
    """Remotion'un yerel Chrome Headless Shell klasoru; yoksa ilk render internetten tarayici indirir."""
    return MOTOR_KOK / "remotion" / "node_modules" / ".remotion" / "chrome-headless-shell"


def _gecerli(deger: Any, kaynak: str) -> str | None:
    if deger is None or (isinstance(deger, str) and not deger.strip()):
        return None
    ad = str(deger).strip().lower()
    if ad not in KOD_MOTORLARI:
        raise ValueError(f"gecersiz kod motoru ({kaynak}): {deger!r} (secenekler: {', '.join(KOD_MOTORLARI)})")
    return ad


def motor_sec(shot: dict | None, cli: str | None = None, proje: dict | None = None) -> str:
    """Oncelik: CLI --motor > plandaki kod_motoru > proje (shotlist kokundeki kod_motoru) > cinecode."""
    adaylar = (
        (cli, "--motor"),
        ((shot or {}).get("kod_motoru"), "plan kod_motoru"),
        ((proje or {}).get("kod_motoru"), "proje kod_motoru"),
    )
    for deger, kaynak in adaylar:
        ad = _gecerli(deger, kaynak)
        if ad:
            return ad
    return VARSAYILAN_MOTOR


def _remotion_lisans_kabul(film: Path | str) -> bool:
    yol = Path(film) / "03_previz" / "shotlist.json"
    try:
        sl = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(sl, dict) and sl.get("remotion_lisans_kabul") is True


def motor_hazir(ad: str, film: Path | str | None = None) -> tuple[bool, str]:
    """Motor kullanilabilir mi? (hazir, Turkce neden). Neden hazirsa bos."""
    if ad == "cinecode":
        import kod  # dongusel ice aktarmayi onlemek icin gec yukleme

        if not kod.node_bul():
            return False, "node bulunamadı (Node 22+ gerekir)."
        if not kod.capture_bul():
            return False, "cinecode capture.mjs bulunamadı (CINECODE_CAPTURE ya da ~/.claude/skills/cinecode)."
        return True, ""
    if ad == "hyperframes":
        if not cli_yolu(ad).is_file():
            return False, "HyperFrames kurulu değil (motorlar/hyperframes içinde npm install)."
        return True, ""
    if ad == "remotion":
        if not cli_yolu(ad).is_file():
            return False, "Remotion kurulu değil (motorlar/remotion içinde npm install)."
        if not remotion_tarayici_yolu().exists():
            return False, REMOTION_TARAYICI_NEDENI
        if film is not None and not _remotion_lisans_kabul(film):
            return False, REMOTION_LISANS_NEDENI
        return True, ""
    return False, f"Bilinmeyen kod motoru: {ad}"


def remotion_sablon_destekli(sablon: str | None) -> bool:
    return sablon in REMOTION_SABLONLAR


def hyperframes_sablon_destekli(sablon: str | None) -> bool:
    return sablon in HYPERFRAMES_SABLONLAR


def _sayi(x: float) -> str:
    return f"{x:g}"


_HF_KOPRU = """<script>
(() => {
  // HyperFrames hf-seek (saniye) -> kod.py seek mesaji (kare). Kare cizilene kadar yakalama bekler.
  const FPS = __FPS__;
  window.addEventListener('hf-seek', (e) => {
    const frame = Math.max(0, Math.round(Number((e.detail && e.detail.time) || 0) * FPS));
    const bitti = Promise.resolve(window.READY).then(() => new Promise((coz) => {
      const dinle = (m) => {
        if (m && m.data && m.data.type === 'seek' && m.data.frame === frame) {
          window.removeEventListener('message', dinle);
          coz();
        }
      };
      window.addEventListener('message', dinle);
      window.postMessage({ type: 'seek', frame: frame }, '*');
    }));
    if (e.detail && typeof e.detail.waitUntil === 'function') e.detail.waitUntil(bitti);
  });
})();
</script>"""


def sarmala_hyperframes(html: str, w: int, h: int, fps: int, sure: float, kimlik: str = "kod") -> str:
    """kod.py HTML'ini HyperFrames kok kompozisyonuna sarar ve hf-seek koprusunu ekler."""
    bas = html.find("<body")
    son = html.rfind("</body>")
    if bas < 0 or son < 0:
        raise ValueError("HyperFrames sarmalama icin HTML'de <body> bulunamadi")
    bas_son = html.index(">", bas) + 1
    kok = (
        f'<div id="hf-kok" data-composition-id="{kimlik}" data-start="0" '
        f'data-width="{int(w)}" data-height="{int(h)}" data-duration="{_sayi(float(sure))}" '
        f'data-fps="{int(fps)}" style="width:{int(w)}px;height:{int(h)}px;position:relative;overflow:hidden">'
    )
    kopru = _HF_KOPRU.replace("__FPS__", str(int(fps)))
    return html[:bas_son] + "\n" + kok + html[bas_son:son] + "</div>\n" + kopru + "\n" + html[son:]


def remotion_props(shot: dict, film_ad: str, sablon: str, w: int, h: int, fps: int, cont: dict | None = None) -> dict:
    """Remotion kompozisyonu icin props: plan metni, renkler ve kare bilgisi (kod.py ile ayni kaynaklar)."""
    import kod

    metin = kod.plan_metni(shot, film_ad)
    renk = kod.renkleri_cikar(shot, cont)
    sure = max(0.5, float(shot.get("duration_s") or 4.0))
    return {
        **metin,
        "sablon": sablon,
        "width": int(w),
        "height": int(h),
        "fps": int(fps),
        "frames": max(1, round(sure * fps)),
        "colors": {k: renk[k] for k in ("bg", "accent", "fg", "muted")},
    }


def komut_uret(
    motor: str,
    *,
    cikti: Path,
    html_yol: Path | None = None,
    fps: int = 24,
    sablon: str | None = None,
    props_yol: Path | None = None,
) -> tuple[list[str], Path]:
    """Secmeli motor icin (komut, calisma klasoru). cinecode komutu kod.py icinde kurulur."""
    if motor == "hyperframes":
        if html_yol is None:
            raise ValueError("hyperframes icin html_yol gerekli")
        proje = Path(html_yol).parent
        komut = [
            str(cli_yolu("hyperframes")), "render", str(proje),
            "-c", Path(html_yol).name, "-o", str(cikti),
            "--fps", str(int(fps)), "--format", "mp4", "--crf", HEDEF_CRF, "--quiet",
        ]
        return komut, proje
    if motor == "remotion":
        if not remotion_sablon_destekli(sablon):
            raise ValueError(f"Remotion yalnız baslik ve jenerik şablonlarını destekler: {sablon!r}")
        if props_yol is None:
            raise ValueError("remotion icin props_yol gerekli")
        kok = MOTOR_KOK / "remotion"
        komut = [
            str(cli_yolu("remotion")), "render", str(kok / "src" / "index.ts"),
            REMOTION_KOMPOZISYON[str(sablon)], str(cikti),
            f"--props={props_yol}", "--codec=h264", f"--crf={HEDEF_CRF}",
        ]
        return komut, kok
    raise ValueError(f"komut_uret yalniz secmeli motorlar icindir (hyperframes, remotion): {motor!r}")


def motor_listesi(film: Path | str | None = None) -> list[dict[str, Any]]:
    """Arayuz icin motor listesi: ad, etiket, hazir, neden, varsayilan, lisans_gerekli."""
    sonuc = []
    for ad in KOD_MOTORLARI:
        hazir, neden = motor_hazir(ad, film)
        sonuc.append({
            "ad": ad,
            "etiket": MOTOR_ETIKETLERI[ad],
            "hazir": hazir,
            "neden": neden,
            "varsayilan": ad == VARSAYILAN_MOTOR,
            "lisans_gerekli": ad == "remotion",
        })
    return sonuc


def doctor_satirlari() -> list[dict[str, Any]]:
    """doctor.py icin OPSIYONEL satirlar: secmeli motor CLI'lari kurulu mu."""
    satirlar = []
    for ad, etiket, ne in (
        ("hyperframes", "HyperFrames CLI", "secmeli kod motoru (HTML kompozisyon, Apache-2.0)"),
        ("remotion", "Remotion CLI", "secmeli kod motoru (baslik/jenerik; 4+ calisanli sirkette ucretli lisans)"),
    ):
        yol = cli_yolu(ad)
        var = yol.is_file()
        detay = str(yol) if var else f"yok (cd {MOTOR_KOK / ad} && npm install)"
        if var and ad == "remotion" and not remotion_tarayici_yolu().exists():
            var = False
            detay = (f"{yol}; Chrome Headless Shell yok: ilk render'da internetten tarayıcı indirir "
                     f"(cd {MOTOR_KOK / ad} && npx remotion browser ensure)")
        satirlar.append({"seviye": "OPSIYONEL", "ad": etiket, "ok": var, "detay": detay, "ne_icin": ne})
    return satirlar
