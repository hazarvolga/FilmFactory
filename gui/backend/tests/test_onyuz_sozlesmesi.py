"""Sözleşme testi: ön yüzün çağırdığı her `/api/...` ucu arka uçta var mı, arka ucun her rotasını ön yüz çağırıyor mu.

Ağ yok, sunucu yok: arka uç kümesi `app.openapi()` ile, ön yüz çağrıları `gui/frontend/src` altındaki
(test olmayan) .ts/.tsx dosyalarının dize ve şablon dizelerinden statik olarak çıkarılır.

Eşleştirme kuralı (segment segment):
- ön yüz düz segmenti = arka uç düz segmentiyle aynı ya da arka uç `{param}` segmenti;
- ön yüz `{p}` (çözülemeyen `${...}`) yalnız arka uç `{param}` segmentiyle eşleşir. Düz bir arka uç
  segmentine denk gelen dinamik son ekler `DINAMIK_ACILIMLAR` tablosunda somut değerlere açılır.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from gui.backend.app import app

ONYUZ_KOK = Path(__file__).resolve().parents[2] / "frontend" / "src"

# Metodu varsayılan olarak GET olan çağıranlar (init içinde `method: '…'` yoksa GET sayılır).
GET_VARSAYILAN = frozenset({"apiFetch", "fetch", "EventSource", "sosyalFetch", "istekJson", "jsonIstek"})

# URL'yi ilk argüman alan ve metodu kendi içinde sabit olan yardımcılar ("dosya:çağıran" -> metot).
YARDIMCI_METOTLARI: dict[str, str] = {
    "api.ts:": "GET",  # mediaUrl(): dönen adres <img>/<video> src olarak okunur
    # hooks/useJob.ts useConfirmedJob().prepare: prova ve başlatma POST
    "components/EndFramePicker.tsx:job.prepare": "POST",
    "components/actions/KeyframeGenerate.tsx:job.prepare": "POST",
    "components/actions/QueueTools.tsx:job.prepare": "POST",
    # components/actions/useBlenderCall.ts run(): her zaman POST
    "components/actions/BlenderSceneButton.tsx:call.run": "POST",
    "components/actions/Blender3DPanel.tsx:setCall.run": "POST",
    "components/actions/Blender3DPanel.tsx:planCall.run": "POST",
    "components/actions/Blender3DPanel.tsx:importCall.run": "POST",
}

# Metodu statik olarak belirlenemeyen çağıranlar ("dosya:çağıran" -> neden): yalnız YOL denetlenir.
# Yeni bir yardımcı eklenirse metodu YARDIMCI_METOTLARI'na ya da gerekçesiyle buraya yazılır.
YOLU_YALNIZ_DENETLENEN: dict[str, str] = {
    "components/actions/KodCanliOnizleme.tsx:src": (
        "`src` sabiti bir fonksiyona argüman olmaz, JSX'te `<iframe src={src}>` olarak verilir; tarayıcı "
        "onu GET ile yükler (`GET shots/{shot_id}/kod-onizleme`). Denetleyici JSX özniteliğini çağrı saymadığı için "
        "metot statik çıkarılamaz, yalnız yol denetlenir."),
}


@dataclass(frozen=True)
class Sarmalayici:
    """Son eki alıp `/api/...` adresini kendisi kuran küçük yardımcı."""

    onek: str  # çözülmüş önek; son ek (ilk argüman dizesi) buna eklenir
    metot: str  # sabit metot, "ARG1" (son ekten sonraki argüman dizesi) ya da "DIS" (saran çağrının metodu)
    ic_dize: str  # yardımcının kendi şablonu: çağrı sayılmaz, açılımları sayılır
    arg_sira: int = 0  # son ek dizesinin argüman sırası


SARMALAYICILAR: dict[tuple[str, str], Sarmalayici] = {
    ("components/cast/CastGallery.tsx", "post"): Sarmalayici(
        "/api/projects/{p}", "POST", "/api/projects/${slug}${path}"),
    ("components/cast/RealismPanel.tsx", "call"): Sarmalayici(
        "/api/projects/{p}/cast/objects/{p}/", "ARG1", "${base}/${path}"),
    ("components/story/LinksTab.tsx", "post"): Sarmalayici(
        "/api/projects/{p}/story", "POST", "${base}${path}"),
    ("components/story/ScenarioTab.tsx", "post"): Sarmalayici(
        "/api/projects/{p}/story", "POST", "${base}${path}"),
    ("lib/akisSayfa.ts", "yol"): Sarmalayici(
        "/api/projects/{p}/", "DIS", "/api/projects/${encodeURIComponent(slug)}/${uc}", arg_sira=1),
}

# Somut değerlere açılan dinamik ifadeler: (dosya, `${…}` içindeki ifade) -> olası somut metinler.
DINAMIK_ACILIMLAR: dict[tuple[str, str], tuple[str, ...]] = {
    ("components/ApprovalPanel.tsx", "isTheme ? 'tema' : 'storyboard'"): ("tema", "storyboard"),
    ("components/BesteciView.tsx", "qs"): ("",),  # sorgu dizesi (?…), yolun parçası değil
    ("components/actions/MasterTools.tsx", "kind"): ("conform", "export"),
    ("components/actions/MusicCueTools.tsx", "kind"): ("tempo", "maket"),
    ("components/cast/CastGallery.tsx", "islem"): ("blender-ac", "blender-al"),
}

# Arka uçta son parametresi `:path` (çok segmentli) olan rotalar; openapi `:path` bilgisini düşürür.
COK_SEGMENTLI_ROTALAR = frozenset({"/api/media/{slug}/{rel_path}", "/api/kod-varlik/{token}/{yol}", "/{full_path}"})

# Ön yüzde çağıranı olmayan arka uç rotaları ("METOT /yol" -> gerekçe).
RENK_SPA = (
    "Renk katmanı (Faz A). Çağıranı codex-gui-spa Renk ekranı (components/color-grade.tsx, color-scopes.tsx, color-delivery.tsx); eski gui/frontend'e bağlanmadı.")

BLENDER_PAKET_SPA = (
    "Blender paketi (Faz B). Çağıranı codex-gui-spa (B8): Storyboard ShotBlenderTools (QA, atmosfer, hava) ve kadro "
    "kartı TurntableAction (components/blender-paket.tsx); eski gui/frontend'e bağlanmadı.")

KARAKTER_SAYFA_SPA = (
    "Karakter sayfası (Faz C). Çağıranı codex-gui-spa (C5): kadro kartı CharacterSheet (components/character-sheet.tsx, "
    "lib/sheet-policy.ts); eski gui/frontend'e bağlanmadı.")

FAZ4_SPA = (
    "Faz 4 ses, kunye ve teslim paketi arka ucu. Arayuz SPA'da ayrica baglanacak; tek kaynak belge "
    "docs/superpowers/faz4-arka-uc-uclari.md. Eski gui/frontend'e baglanmaz.")

KOD_URET_SPA = (
    "Code ile Üret (serbest motion Faz 5). Çağıranı codex-gui-spa Faz 6 (components/kod-uret.tsx, kod-onizleme.tsx, "
    "lib/kod-policy.ts); eski gui/frontend'e bağlanmadı.")

PROMPT_ZENGIN_SPA = (
    "H3 prompt zenginleştirme (sinema.py prompt). Çağıranı codex-gui-spa (plan panelinde zengin prompt kartı); "
    "eski gui/frontend'e bağlanmadı. Pilot aynı adımı kendiliğinden yürütür.")

MASTER_IZLEME_SPA = (
    "Master izleme kaydı. Çağıranı codex-gui-spa (components/pilot-master.tsx MasterDecision ve Master oynatıcısı, "
    "oynatma sonunda); eski gui/frontend'e bağlanmadı.")

MIKS_KATMAN_SPA = (
    "Tek miks katmanı ekle/güncelle/sil (E-02). Çağıranı codex-gui-spa proxy'si (app/api/studio/[...path]/route.ts "
    "PATCH audio/mix-layer); eski gui/frontend'e bağlanmadı.")
SK7_TARIF_DUZELT_SPA = (
    "SK-7 tarif duzeltme (onizle + aday_token ile uygula). Cagirani codex-gui-spa (components/period-warnings.tsx, "
    "lib/period-warnings.ts, app/api/studio/[...path]/route.ts); eski gui/frontend'e baglanmadi.")
KR1_BULUT_KREDI_SPA = (
    "KR-1 bulut kredileri ve harcama defteri (Kurulum karti + %20 esik uyarisi). Cagirani codex-gui-spa "
    "(components/setup-credits.tsx, components/capture-cloud.tsx, app/api/studio/[...path]/route.ts); "
    "eski gui/frontend'e baglanmadi.")
BL1A_BULUT_KIP_SPA = (
    "BL-1a yalniz-bulut kilidi ve dusunme butcesi (Kurulum > Modeller). Cagirani codex-gui-spa "
    "(components/setup-panels.tsx ModelChoices, app/api/studio/[...path]/route.ts); eski gui/frontend'e baglanmadi.")
ARAYUZSUZ_ROTALAR: dict[str, str] = {
    "PUT /api/settings/cloud-mode": BL1A_BULUT_KIP_SPA,
    "GET /api/system/cloud-usage": KR1_BULUT_KREDI_SPA,
    "PUT /api/system/cloud-credits": KR1_BULUT_KREDI_SPA,
    "POST /api/projects/{slug}/continuity/fix": SK7_TARIF_DUZELT_SPA,
    "PATCH /api/projects/{slug}/audio/mix-plan/katman": MIKS_KATMAN_SPA,
    "POST /api/projects/{slug}/master/watched": MASTER_IZLEME_SPA,
    "GET /api/projects/{slug}/audio/levels": FAZ4_SPA,
    "GET /api/projects/{slug}/audio/sfx": FAZ4_SPA,
    "POST /api/projects/{slug}/audio/sfx": FAZ4_SPA,
    "POST /api/projects/{slug}/audio/sfx/oner": FAZ4_SPA,
    "POST /api/projects/{slug}/audio/sfx/{sfx_id}/ekle": FAZ4_SPA,
    "PATCH /api/projects/{slug}/audio/mix-plan/ducking": FAZ4_SPA,
    "PATCH /api/projects/{slug}/audio/mix-plan/dinleme-profili": FAZ4_SPA,
    "POST /api/projects/{slug}/audio/preview": FAZ4_SPA,
    "POST /api/projects/{slug}/audio/lipsync": FAZ4_SPA,
    "GET /api/projects/{slug}/kunye": FAZ4_SPA,
    "PUT /api/projects/{slug}/kunye": FAZ4_SPA,
    "POST /api/projects/{slug}/kunye/render": FAZ4_SPA,
    "GET /api/projects/{slug}/teslim/paket": FAZ4_SPA,
    "POST /api/projects/{slug}/teslim/paket": FAZ4_SPA,
    "GET /api/projects/{slug}/shots/{shot_id}/prompt-zengin": PROMPT_ZENGIN_SPA,
    "POST /api/projects/{slug}/shots/{shot_id}/prompt-zengin": PROMPT_ZENGIN_SPA,
    "PUT /api/projects/{slug}/shots/{shot_id}/prompt-zengin": PROMPT_ZENGIN_SPA,
    "POST /api/projects/{slug}/prompt-zengin/hepsi": PROMPT_ZENGIN_SPA,
    "GET /api/kod/katalog": KOD_URET_SPA,
    "GET /api/projects/{slug}/kod/yonlendir": KOD_URET_SPA,
    "PUT /api/projects/{slug}/shots/{shot_id}/kod-tarif": KOD_URET_SPA,
    "GET /api/projects/{slug}/kod/denetim/{shot_id}": KOD_URET_SPA,
    "POST /api/projects/{slug}/kod/sahne-uret": KOD_URET_SPA,
    "POST /api/projects/{slug}/kod/sablona-don": KOD_URET_SPA,
    "GET /api/projects/{slug}/shots/{shot_id}/kod-onizleme-belge": KOD_URET_SPA,
    "GET /api/kod-varlik/{token}/{yol}": (
        "Token'lı önizleme varlık yolu. Çağıranı sandbox iframe içindeki host belgesi (importmap ve modül "
        "importları); ön yüz kodu doğrudan çağırmaz."),
    "GET /api/projects/{slug}/cast/characters/{ad}/sheets": KARAKTER_SAYFA_SPA,
    "POST /api/projects/{slug}/cast/characters/{ad}/sheet": KARAKTER_SAYFA_SPA,
    "POST /api/projects/{slug}/cast/characters/{ad}/sheet/panel": KARAKTER_SAYFA_SPA,
    "POST /api/projects/{slug}/shots/{shot_id}/blender-qa": BLENDER_PAKET_SPA,
    "POST /api/projects/{slug}/shots/{shot_id}/blender-atmosfer": BLENDER_PAKET_SPA,
    "POST /api/projects/{slug}/shots/{shot_id}/blender-hava": BLENDER_PAKET_SPA,
    "POST /api/projects/{slug}/cast/{group}/{ad}/blender-turntable": BLENDER_PAKET_SPA,
    "GET /api/projects/{slug}/renk": RENK_SPA,
    "PUT /api/projects/{slug}/renk": RENK_SPA,
    "POST /api/projects/{slug}/renk/baslangic": RENK_SPA,
    "POST /api/projects/{slug}/renk/scopes": RENK_SPA,
    "POST /api/projects/{slug}/renk/esle": RENK_SPA,
    "POST /api/projects/{slug}/renk/onizleme": RENK_SPA,
    "POST /api/projects/{slug}/renk/davinci-paket": RENK_SPA,
    "POST /api/projects/{slug}/renk/teslim": RENK_SPA,
    "GET /api/projects/{slug}/kod/motorlar": (
        "Seçmeli kod motorları (cinecode ana; HyperFrames, Remotion). Çağıranı codex-gui-spa Storyboard kod motoru "
        "alanı; eski gui/frontend'e bağlanmadı."),
    "POST /api/projects/{slug}/brief/suggest": (
        "Senaryodan ton ve kurgu önerisi. Çağıranı codex-gui-spa Üretim ekranı (components/production.tsx "
        "`suggest`); eski gui/frontend'e hiç bağlanmadı."),
    "PUT /api/projects/{slug}/storyboard/animatic/music": (
        "Animatik müzik yerleşimi. Çağıranı codex-gui-spa Animatik (components/animatic.tsx müzik kanalı); "
        "eski gui/frontend'e hiç bağlanmadı."),
    "GET /api/kamera/katalog": (
        "Plan ölçeği, açı ve hareket seçenekleri. Çağıranı codex-gui-spa Storyboard plan ayrıntısı; eski gui/frontend'e "
        "bağlanmadı."),
    "GET /api/projects/{slug}/story/sequences": (
        "Uzun metraj sekans listesi (P4). Çağıranları MCP `hikaye_sekans_paketi` ve codex-gui-spa; eski gui/frontend'e "
        "bağlanmadı."),
    "POST /api/projects/{slug}/story/sequences/suggest": (
        "Sekans (perde) önerisi, kuralla (05.12.2026 arka-sokak). Çağıranı codex-gui-spa Hikâye > Sekanslar (bağlanacak); "
        "pilot aynı komutu senaryo onayından önce yürütür. Eski gui/frontend'e bağlanmadı."),
    "POST /api/projects/{slug}/story/bind-characters": (
        "Metinde geçen kayıtlı karakterleri sahnelere bağlama (05.12.2026 arka-sokak). Çağıranı codex-gui-spa Hikâye "
        "(bağlanacak); pilot onaydan önce yürütür. Eski gui/frontend'e bağlanmadı."),
    "POST /api/projects/{slug}/story/senaryo/unapprove": (
        "Senaryo onayını geri alma (DZ-7). Çağıranı codex-gui-spa Hikâye ekranı (components/story-tab.tsx); "
        "eski gui/frontend'e bağlanmadı."),
    "GET /api/projects/{slug}/story/sequences/{seq_id}/shard": (
        "Sekans bağlam paketi (P4). Çağıranı MCP `hikaye_sekans_paketi`; ajanların uzun filmde tüm senaryo yerine "
        "okuduğu salt okunur uç."),
    "GET /api/projects/{slug}/story/durumlar": (
        "Uzak süreklilik denetimi (P4). Çağıranı codex-gui-spa Hikâye ekranı; eski gui/frontend'e bağlanmadı."),
    "GET /api/projects/{slug}/story/completion": (
        "Film tamamlanma denetimi (P4). Çağıranları MCP `film_tamamlanma` ve codex-gui-spa; eski gui/frontend'e "
        "bağlanmadı."),
    "GET /api/projects/{slug}/audio/dialogue": (
        "Diyalog kilidi durumu ve zamanlama (P2). Çağıranı yeni ön yüz codex-gui-spa Ses ekranı; bu depodaki "
        "eski gui/frontend'e bağlanmadı."),
    "POST /api/projects/{slug}/audio/dialogue/lock": (
        "Diyalog sesini kilitler (P2, yönetmen düğmesi). Çağıranı codex-gui-spa Ses ekranı; eski gui/frontend'e "
        "bağlanmadı."),
    "GET /api/projects/{slug}/master/colab-notebook": (
        "Colab 4K defterinin yolunu ve bağlantısını döndüren salt okunur uç; 4K Master ekranı "
        "Colab'a doğrudan bağlantı ve `POST master/colab-reveal` (Finder) kullanır."),
    "GET /api/projects/{slug}/akis": (
        "Eski yönlendirici akışın (8 adım) salt okunur özeti. Tek çağıranları eski Akış sayfası (AkisRehberi) ve "
        "sekme rehber şeridiydi (RehberSeridi); ikisi eski sekmeli görünümle birlikte kaldırıldı (2026-12-01). "
        "Akış tek sayfa `GET akis-sayfa` okur; onay hâlâ `POST akis/onay` ile yazılır. Rota silinmedi, kaldırılması "
        "yönetmen kararına bırakıldı."),
    "GET /api/sosyal/durum": (
        "Sosyal Merkez bağlantı durumunu döndüren salt okunur teşhis ucu; panel `GET /api/sosyal/hesaplar` "
        "ile okur ve bağlantı hatasını o çağrıdan gösterir."),
    "GET /api/kod/sablonlar": (
        "Yerleşik ve proje özel kod şablonlarının manifest kataloğu (salt okunur). "
        "Plan motor denetimi (ShotEngineControls) şablon listesini ön yüz türünden (`KodSablon`) okur, "
        "proje özel şablon seçimi henüz arayüzde yok."),
    "GET /api/projects/{slug}/kod/oneriler": (
        "Story-to-Motion salt okunur önerileri (shotlist'ten uygun planlara `kod` şablonu önerir); "
        "arayüzde öneri paneli henüz yok, planın şablonu `kod_sablon_otomatik` alanıyla gösterilir."),
    "POST /api/jobs/{job_id}/cancel": (
        "Çalışan arka plan işini hemen iptal etme (CS-2b). Çağıranı codex-gui-spa (Çekim, Pano, JobsDialog); "
        "eski gui/frontend'e bağlanmadı."),
    "POST /api/system/mlx/restart": (
        "MLX-Serve uygulamasını yeniden başlatarak tampon belleği boşaltma (CS-2c). Çağıranı codex-gui-spa "
        "(Kurulum, Çekim MlxControls); eski gui/frontend'e bağlanmadı."),
    "GET /{full_path}": "SPA yedeği: derlenmiş ön yüzü (index.html ve statik dosyalar) sunar, API çağrısı değildir.",
}


@dataclass(frozen=True)
class Cagri:
    dosya: str
    satir: int
    ham: str
    yol: str
    metot: str | None  # None: yalnız yol denetlenir


# --- Kaynak tarama -----------------------------------------------------------------------------

@dataclass(frozen=True)
class _Dize:
    bas: int
    son: int
    metin: str  # şablon ifadeleri `${ifade}` biçiminde korunur


def _sablon_sonu(src: str, i: int, dizeler: list[_Dize]) -> int:
    """`i` açılış backtick'inin hemen sonrası; kapanışın sonrasını döndürür, iç dizeleri de toplar."""
    while i < len(src):
        c = src[i]
        if c == "\\":
            i += 2
            continue
        if c == "`":
            return i + 1
        if c == "$" and src.startswith("${", i):
            i = _ifade_sonu(src, i + 2, dizeler)
            continue
        i += 1
    return i


def _ifade_sonu(src: str, i: int, dizeler: list[_Dize]) -> int:
    """`${` sonrasından eşleşen `}` sonrasına kadar ilerler; içteki dizeleri `dizeler`e ekler."""
    derinlik = 0
    while i < len(src):
        c = src[i]
        if c in "'\"`":
            i = _dize_oku(src, i, dizeler)
            continue
        if c == "{":
            derinlik += 1
        elif c == "}":
            if derinlik == 0:
                return i + 1
            derinlik -= 1
        i += 1
    return i


def _dize_oku(src: str, i: int, dizeler: list[_Dize]) -> int:
    tirnak = src[i]
    if tirnak == "`":
        son = _sablon_sonu(src, i + 1, dizeler)
    else:
        j = i + 1
        while j < len(src) and src[j] != tirnak and src[j] != "\n":
            j += 2 if src[j] == "\\" else 1
        son = j + 1
    dizeler.append(_Dize(i, son, src[i + 1 : son - 1]))
    return son


def dizeleri_bul(src: str) -> list[_Dize]:
    """Yorumları atlayarak tüm dize ve şablon dizelerini (iç içe olanlar dahil) kaynak sırasıyla döndürür."""
    dizeler: list[_Dize] = []
    i = 0
    while i < len(src):
        c = src[i]
        if src.startswith("//", i):
            i = src.find("\n", i)
            i = len(src) if i < 0 else i
            continue
        if src.startswith("/*", i):
            i = src.find("*/", i + 2)
            i = len(src) if i < 0 else i + 2
            continue
        if c in "'\"`":
            i = _dize_oku(src, i, dizeler)
            continue
        i += 1
    return sorted(dizeler, key=lambda d: d.bas)


# --- Çağrı çıkarma -----------------------------------------------------------------------------

_SABIT_RE = re.compile(r"(?:const|let)\s+(\w+)\s*=\s*$")
_IFADE_RE = re.compile(r"\$\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}")
_METOT_RE = re.compile(r"method:\s*['\"](\w+)['\"]")
_ARG1_RE = re.compile(r"^\s*,\s*['\"](\w+)['\"]")
_CAGIRAN_RE = re.compile(r"((?:new\s+)?[\w.]+)\s*(?:<[^()]*>)?\s*$")


def _sabitler(src: str, dizeler: list[_Dize]) -> dict[str, _Dize]:
    """`const ad = '<dize>'` biçimindeki dosya içi sabitler (ad -> dize)."""
    sabit: dict[str, _Dize] = {}
    for d in dizeler:
        m = _SABIT_RE.search(src[max(0, d.bas - 60) : d.bas])
        if m and src[d.son : d.son + 1] in (";", "\n", ""):
            sabit.setdefault(m.group(1), d)
    return sabit


def _saran_cagri(src: str, bas: int, son: int) -> tuple[str, str, int, int]:
    """[bas, son) aralığını saran çağrı: (ad, aralıktan kapanışa metin, ad başlangıcı, argüman sırası)."""
    j, derinlik = bas, 0
    while j > 0:
        j -= 1
        if src[j] in ")]}":
            derinlik += 1
        elif src[j] in "([{":
            if derinlik == 0:
                break
            derinlik -= 1
    cagiran, ad_bas = "", j
    if src[j : j + 1] == "(":
        pencere = src[max(0, j - 240) : j]
        m = _CAGIRAN_RE.search(pencere)
        if m:
            cagiran = m.group(1).removeprefix("new ").strip()
            ad_bas = j - len(pencere) + m.start(1)
    arg_sira = _ust_virgul_sayisi(src[j + 1 : bas])
    if src[j : j + 1] != "(":
        return "", "", ad_bas, arg_sira  # çağrı argümanı değil (atama, dönüş, dizi…)
    i, derinlik = son, 0
    while i < len(src):
        if src[i] in "([{":
            derinlik += 1
        elif src[i] in ")]}":
            derinlik -= 1
            if derinlik < 0:
                break
        i += 1
    return cagiran, src[son:i], ad_bas, arg_sira


def _ust_virgul_sayisi(metin: str) -> int:
    """Parantez/dize içinde olmayan virgüller: dizenin çağrıdaki argüman sırası."""
    sayi, derinlik = 0, 0
    for c in re.sub(r"'[^']*'|\"[^\"]*\"|`[^`]*`", "''", metin):
        if c in "([{":
            derinlik += 1
        elif c in ")]}":
            derinlik -= 1
        elif c == "," and derinlik == 0:
            sayi += 1
    return sayi


def _coz(metin: str, sabit: dict[str, _Dize], dosya: str, derinlik: int = 0) -> list[str]:
    """`${…}` ifadelerini çözer: açılım tablosu -> somut metinler, sabit adı -> değeri, kalan -> `{p}`."""
    m = _IFADE_RE.search(metin)
    if not m:
        return [metin]
    ifade = m.group(1).strip()
    if (dosya, ifade) in DINAMIK_ACILIMLAR:
        secenekler: Iterable[str] = DINAMIK_ACILIMLAR[(dosya, ifade)]
    elif ifade in sabit and derinlik < 5:
        secenekler = _coz(sabit[ifade].metin, sabit, dosya, derinlik + 1)
    else:
        secenekler = ["{p}"]
    once, sonra = metin[: m.start()], metin[m.end() :]
    return [r for s in secenekler for r in _coz(once + s + sonra, sabit, dosya, derinlik)]


def _normal_yol(yol: str) -> str:
    yol = yol.split("?", 1)[0].split("#", 1)[0]
    return yol.rstrip("/") or "/"


def _metot(dosya: str, cagiran: str, aralik: str) -> str | None:
    mm = _METOT_RE.search(aralik)
    if mm:
        return mm.group(1).upper()
    if cagiran in GET_VARSAYILAN:
        return "GET"
    return YARDIMCI_METOTLARI.get(f"{dosya}:{cagiran}")


def _sabit_kullanimlari(dosya: str, src: str, dizeler: list[_Dize], sabit: dict[str, _Dize]) -> list[Cagri]:
    """`const url = '/api/…'` sabitleri: her `cagiran(url …)` kullanımı bir çağrıdır.

    Sabit hiçbir çağrıda argüman olmuyor ve başka bir dizenin tabanı da değilse metodu bilinmeyen
    (yalnız yol denetlenen) tek bir çağrı sayılır; böylece sessizce kaybolmaz.
    """
    araliklar = [(d.bas, d.son) for d in dizeler]
    cagrilar: list[Cagri] = []
    for ad, d in sabit.items():
        yollar = [y for y in _coz(d.metin, sabit, dosya) if y.startswith("/api/")]
        if not yollar:
            continue
        satir = src.count("\n", 0, d.bas) + 1
        bulunan: list[Cagri] = []
        for m in re.finditer(rf"(?<![\w.$]){re.escape(ad)}(?![\w])", src):
            if m.start() < d.son or any(b <= m.start() < e for b, e in araliklar):
                continue
            cagiran, aralik, _, sira = _saran_cagri(src, m.start(), m.end())
            if not cagiran or sira != 0:
                continue
            metot = _metot(dosya, cagiran, aralik)
            k_satir = src.count("\n", 0, m.start()) + 1
            bulunan.extend(Cagri(dosya, k_satir, d.metin, _normal_yol(y), metot) for y in yollar)
        taban = any(f"${{{ad}}}" in x.metin for x in dizeler if x is not d)
        if not bulunan and not taban:
            bulunan = [Cagri(dosya, satir, d.metin, _normal_yol(y), None) for y in yollar]
        cagrilar.extend(bulunan)
    return cagrilar


def kaynaktan_cagrilar(dosya: str, src: str) -> list[Cagri]:
    """Bir kaynak metindeki `/api/` çağrılarını çıkarır (sabit tanımları ve yardımcı şablonları çağrı sayılmaz)."""
    dizeler = dizeleri_bul(src)
    sabit = _sabitler(src, dizeler)
    taban = {id(d) for d in sabit.values()}
    sarmalayici = {ad: s for (f, ad), s in SARMALAYICILAR.items() if f == dosya}
    ic_dizeler = {s.ic_dize for s in sarmalayici.values()}
    cagrilar: list[Cagri] = []
    for d in dizeler:
        if id(d) in taban or d.metin in ic_dizeler:
            continue
        cagiran, aralik, ad_bas, sira = _saran_cagri(src, d.bas, d.son)
        sar = sarmalayici.get(cagiran)
        sar = sar if sar is not None and sar.arg_sira == sira else None
        if sar is not None:
            yollar = [sar.onek + y for y in _coz(d.metin, sabit, dosya)]
            if sar.metot == "ARG1":
                m1 = _ARG1_RE.search(aralik)
                metot = m1.group(1).upper() if m1 else None
            elif sar.metot == "DIS":
                dis, dis_aralik, _, _ = _saran_cagri(src, ad_bas, d.son + len(aralik) + 1)
                metot = _metot(dosya, dis, dis_aralik)
            else:
                metot = sar.metot
        else:
            yollar = [y for y in _coz(d.metin, sabit, dosya) if y.startswith("/api/")]
            metot = _metot(dosya, cagiran, aralik) if yollar else None
        satir = src.count("\n", 0, d.bas) + 1
        cagrilar.extend(Cagri(dosya, satir, d.metin, _normal_yol(y), metot) for y in yollar)
    return sorted([*cagrilar, *_sabit_kullanimlari(dosya, src, dizeler, sabit)], key=lambda c: c.satir)


def onyuz_dosyalari(kok: Path = ONYUZ_KOK) -> Iterator[Path]:
    for p in sorted(kok.rglob("*.ts*")):
        if p.suffix in (".ts", ".tsx") and ".test." not in p.name and "test" not in p.relative_to(kok).parts[:-1]:
            yield p


@cache
def onyuz_cagrilari() -> tuple[Cagri, ...]:
    return tuple(
        c
        for p in onyuz_dosyalari()
        for c in kaynaktan_cagrilar(p.relative_to(ONYUZ_KOK).as_posix(), p.read_text(encoding="utf-8"))
    )


# --- Karşılaştırma -----------------------------------------------------------------------------

@cache
def arka_uc_rotalari() -> dict[str, frozenset[str]]:
    """`app.openapi()` yolları -> metotlar (iç içe router'lar dahil; docs/openapi uçları şemada yok)."""
    return {
        yol: frozenset(m.upper() for m in metotlar if m in {"get", "post", "put", "patch", "delete"})
        for yol, metotlar in app.openapi()["paths"].items()
    }


def _segment_uyar(onyuz: str, arka: str) -> bool:
    arka_param = arka.startswith("{") and arka.endswith("}")
    if onyuz == "{p}":
        return arka_param
    return "{p}" not in onyuz and (arka_param or onyuz == arka)


def yol_uyar(onyuz: str, arka: str) -> bool:
    o, a = onyuz.strip("/").split("/"), arka.strip("/").split("/")
    if arka in COK_SEGMENTLI_ROTALAR and len(o) >= len(a):
        o = o[: len(a) - 1] + ["{p}"]  # son :path parametresi kalan tüm segmentleri yutar
    return len(o) == len(a) and all(_segment_uyar(x, y) for x, y in zip(o, a, strict=True))


SPA_YEDEGI = "/{full_path}"


def _duz_segment_sayisi(yol: str) -> int:
    return sum(1 for s in yol.strip("/").split("/") if not (s.startswith("{") and s.endswith("}")))


def en_ozel(yollar: Iterable[str]) -> list[str]:
    """En çok düz segmenti olan rotalar (eşitlikte hepsi): bir çağrı yalnız bunlara sayılır.

    Böylece `/api/x/durum` çağrısı kardeş `/api/x/{ad}` rotasını da "çağrılmış" göstermez.
    """
    liste = list(yollar)
    if not liste:
        return []
    enfazla = max(_duz_segment_sayisi(y) for y in liste)
    return [y for y in liste if _duz_segment_sayisi(y) == enfazla]


def yol_yalniz_denetlenen(c: Cagri) -> bool:
    return any(c.dosya == k.split(":", 1)[0] for k in YOLU_YALNIZ_DENETLENEN)


def denetle(cagrilar: Iterable[Cagri], rotalar: dict[str, frozenset[str]]) -> tuple[list[str], set[str]]:
    """(hatalar, çağrılan "METOT /yol" kümesi).

    Hata: eşleşen rota yok, metot uyumsuz ya da metodu belirsiz (YOLU_YALNIZ_DENETLENEN'de değilse).
    Çağrı yalnız en özel eşleşen rotaya (bkz. `en_ozel`) sayılır.
    """
    hatalar: list[str] = []
    cagrilan: set[str] = set()
    for c in cagrilar:
        adaylar = [y for y in rotalar if y != SPA_YEDEGI and yol_uyar(c.yol, y)]
        yer = f"{c.dosya}:{c.satir} {c.metot or '?'} {c.yol}"
        if not adaylar:
            hatalar.append(f"arka uçta rota yok: {yer}")
            continue
        if c.metot is None:
            if yol_yalniz_denetlenen(c):
                cagrilan.update(f"{m} {y}" for y in en_ozel(adaylar) for m in rotalar[y])
            else:
                hatalar.append(f"metodu belirsiz: {yer} (YARDIMCI_METOTLARI ya da YOLU_YALNIZ_DENETLENEN'e ekleyin)")
            continue
        uyan = [y for y in adaylar if c.metot in rotalar[y]]
        if not uyan:
            hatalar.append(f"metot uyumsuz: {yer} (arka uç: {', '.join(f'{sorted(rotalar[y])} {y}' for y in adaylar)})")
        cagrilan.update(f"{c.metot} {y}" for y in en_ozel(uyan))
    return hatalar, cagrilan


# --- Testler -----------------------------------------------------------------------------------

def test_her_onyuz_cagrisinin_arka_ucta_rotasi_ve_metodu_var() -> None:
    hatalar, _ = denetle(onyuz_cagrilari(), arka_uc_rotalari())
    assert not hatalar, "\n".join(hatalar)


def test_her_arka_uc_rotasinin_onyuzde_cagirani_var_ya_da_izinli() -> None:
    rotalar = arka_uc_rotalari()
    _, cagrilan = denetle(onyuz_cagrilari(), rotalar)
    tum = {f"{m} {y}" for y, ms in rotalar.items() for m in ms}
    arayuzsuz = sorted(tum - cagrilan - set(ARAYUZSUZ_ROTALAR))
    assert not arayuzsuz, "Arayüzü olmayan yeni rota (ARAYUZSUZ_ROTALAR'a gerekçeyle ekleyin ya da arayüz bağlayın):\n" + "\n".join(arayuzsuz)
    bayat = sorted(set(ARAYUZSUZ_ROTALAR) - (tum - cagrilan))
    assert not bayat, "ARAYUZSUZ_ROTALAR içinde artık çağrılan ya da var olmayan rota:\n" + "\n".join(bayat)


def test_metodu_belirsiz_cagrilar_belgelenmis() -> None:
    belirsiz = sorted({f"{c.dosya}:{c.satir} {c.yol}" for c in onyuz_cagrilari()
                       if c.metot is None and not yol_yalniz_denetlenen(c)})
    assert not belirsiz, "Metodu belirlenemeyen çağrı: YARDIMCI_METOTLARI ya da YOLU_YALNIZ_DENETLENEN'e ekleyin:\n" + "\n".join(belirsiz)


def test_tablolar_bayat_degil() -> None:
    """Açılım ve yardımcı tabloları gerçekten kullanılan ifadeleri anlatır (kod değişince tablo da güncellenir)."""
    kaynaklar = {p.relative_to(ONYUZ_KOK).as_posix(): p.read_text(encoding="utf-8") for p in onyuz_dosyalari()}
    for dosya, ifade in DINAMIK_ACILIMLAR:
        assert f"${{{ifade}}}" in kaynaklar.get(dosya, ""), f"açılım bayat: {dosya} ${{{ifade}}}"
    for (dosya, ad), sar in SARMALAYICILAR.items():
        assert sar.ic_dize in kaynaklar.get(dosya, ""), f"yardımcı şablonu bayat: {dosya} {ad}"
        assert any(c.dosya == dosya and c.yol.startswith(sar.onek.rstrip("/")) and c.ham != sar.ic_dize
                   for c in onyuz_cagrilari()), f"yardımcı çağrısı bulunamadı: {dosya} {ad}"
    for anahtar in YARDIMCI_METOTLARI:
        dosya, cagiran = anahtar.split(":", 1)
        assert dosya in kaynaklar and (not cagiran or f"{cagiran}(" in kaynaklar[dosya]), f"yardımcı bayat: {anahtar}"
    rotalar = arka_uc_rotalari()
    assert COK_SEGMENTLI_ROTALAR <= set(rotalar)


def test_denetleyici_olmayan_ucu_ve_metot_uyumsuzlugunu_yakalar() -> None:
    """Denetleyicinin boş geçmediğinin kanıtı: sahte kaynak metindeki hatalı çağrılar raporlanır."""
    sahte = (
        "export async function f(slug: string) {\n"
        "  await apiFetch('/api/olmayan-uc');\n"
        "  await apiFetch(`/api/projects/${slug}/akis-sayfa`, { method: 'DELETE' });\n"
        "  await apiFetch(`/api/projects/${slug}/akis-sayfa`);\n"
        "}\n"
    )
    cagrilar = kaynaktan_cagrilar("sahte.ts", sahte)
    assert [(c.yol, c.metot) for c in cagrilar] == [
        ("/api/olmayan-uc", "GET"),
        ("/api/projects/{p}/akis-sayfa", "DELETE"),
        ("/api/projects/{p}/akis-sayfa", "GET"),
    ]
    hatalar, cagrilan = denetle(cagrilar, arka_uc_rotalari())
    assert len(hatalar) == 2
    assert hatalar[0].startswith("arka uçta rota yok: sahte.ts:2 GET /api/olmayan-uc")
    assert hatalar[1].startswith("metot uyumsuz: sahte.ts:3 DELETE /api/projects/{p}/akis-sayfa")
    assert cagrilan == {"GET /api/projects/{slug}/akis-sayfa"}


def test_dinamik_segment_duz_rota_segmentine_uymaz() -> None:
    """Çözülemeyen `${…}` düz bir arka uç segmentini (ör. `conform`) sessizce karşılamaz."""
    assert not yol_uyar("/api/projects/{p}/master/{p}", "/api/projects/{slug}/master/conform")
    assert yol_uyar("/api/projects/amat/master/conform", "/api/projects/{slug}/master/conform")
    assert yol_uyar("/api/media/{p}/a/b/c.png", "/api/media/{slug}/{rel_path}")


def test_tarama_bos_gecmez() -> None:
    """Taban sınırlar: kök taşınır ya da çıkarıcı bozulursa test sessizce yeşil kalmaz."""
    assert ONYUZ_KOK.is_dir(), ONYUZ_KOK
    cagrilar = onyuz_cagrilari()
    assert len(cagrilar) >= 200, len(cagrilar)
    assert len({c.dosya for c in cagrilar}) >= 60, len({c.dosya for c in cagrilar})
    assert len(arka_uc_rotalari()) >= 150, len(arka_uc_rotalari())


def test_cagri_yalniz_en_ozel_rotaya_sayilir() -> None:
    rotalar = {
        "/api/x/{slug}/durum": frozenset({"GET"}),
        "/api/x/{slug}/{ad}": frozenset({"GET"}),
        "/api/x/{slug}/kayit": frozenset({"GET", "POST"}),
        "/api/y/{slug}/{ad}": frozenset({"GET"}),
    }
    cagrilar = [
        Cagri("a.ts", 1, "", "/api/x/f/durum", "GET"),
        Cagri("a.ts", 2, "", "/api/x/f/kayit", "POST"),
        Cagri("a.ts", 3, "", "/api/y/f/herhangi", "GET"),
    ]
    hatalar, cagrilan = denetle(cagrilar, rotalar)
    assert hatalar == []
    assert cagrilan == {"GET /api/x/{slug}/durum", "POST /api/x/{slug}/kayit", "GET /api/y/{slug}/{ad}"}
    assert en_ozel(["/a/{b}/c", "/a/{b}/{c}", "/a/x/c"]) == ["/a/x/c"]
    assert en_ozel(["/a/{b}/c", "/a/b/{c}"]) == ["/a/{b}/c", "/a/b/{c}"]
    assert en_ozel([]) == []


def test_metodu_belirsiz_cagri_tum_metotlara_sayilmaz() -> None:
    rotalar = {"/api/z/{slug}": frozenset({"GET", "DELETE"})}
    hatalar, cagrilan = denetle([Cagri("belgesiz.ts", 4, "", "/api/z/f", None)], rotalar)
    assert len(hatalar) == 1 and hatalar[0].startswith("metodu belirsiz: belgesiz.ts:4 ? /api/z/f")
    assert cagrilan == set()

