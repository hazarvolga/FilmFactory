"""Night GPU queue (kuyruk.py) routes with confirmation token and DUR clean stop."""

from __future__ import annotations

import asyncio
import re
import sys
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import guards
from ..config import CONFIG_DIR, FILMFACTORY_ROOT, QUEUE_DUR_FILE, SINEMA_PY
from ..guards import (
    check_ram_preflight,
    dry_run_store,
    unload_mlx_and_wait,
    validate_slug,
)
from ..kod_sablon import KOD_MOTORLARI
from ..readers import read_queue
from ..runner import runner
from ..telemetry import collect_telemetry

router = APIRouter(tags=["queue"])

TIME_RE = re.compile(r"^\d{2}:\d{2}$")
SAFE_QUEUE_SUBCOMMANDS = frozenset({"cekim", "bitir", "kod", "besteci"})
_FORBIDDEN_QUEUE_FLAGS = frozenset({"--kalici", "--sil", "--temizle", "--reset", "--force-delete"})
_ALLOWED_QUEUE_FLAGS: dict[str, frozenset[str]] = {
    "cekim": frozenset({"--katman", "--adim", "--sadece", "--oncelik", "--seed", "--secilenler", "--zorla", "--bellek-devri", "--hata-durdur", "--takilma-dk", "--guvenli-mod"}),
    "kod": frozenset({"--plan", "--sablon", "--size", "--fps", "--yazi", "--motor"}),
    "besteci": frozenset({"--cue", "--mod", "--aday", "--yapi", "--seed", "--dosya", "--bas", "--son", "--prompt"}),
    "bitir": frozenset({"-o", "--size", "--engine", "--codec", "--loudnorm", "--preset", "--fps", "--target-lufs"}),
}
_ALLOWED_SUBACTIONS: dict[str, frozenset[str]] = {
    "besteci": frozenset({"tempo", "maket", "uret", "qc", "sec", "birlestir", "duzelt"}),
    "bitir": frozenset({"upscale", "export", "interp", "qc"}),
}


def _films_root() -> Path:
    """Etkin film koku (`guards.FILMLER_DIR`)."""
    return guards.FILMLER_DIR.resolve()


def _validate_queue_path(raw: str, *, require_slug_dir: bool = False) -> None:
    if not raw or "\x00" in raw or "\n" in raw or "\r" in raw:
        raise HTTPException(status_code=400, detail="Kuyruk argumani gecersiz karakter iceriyor.")
    p = Path(raw)
    if ".." in p.parts:
        raise HTTPException(status_code=400, detail=f"Kuyruk yolunda ust dizin gecisi yasaktir: {raw!r}")
    root = _films_root()
    if p.is_absolute():
        resolved = p.resolve()
        if resolved == root or not resolved.is_relative_to(root):
            raise HTTPException(status_code=400, detail=f"Kuyruk yolu proje klasoru disinda: {raw!r}")
        rel = resolved.relative_to(root)
        validate_slug(rel.parts[0])
        return
    if raw.startswith("Filmler/"):
        parts = p.parts
        if len(parts) < 2:
            raise HTTPException(status_code=400, detail=f"Gecersiz film yolu: {raw!r}")
        slug = validate_slug(parts[1])
        resolved = (FILMFACTORY_ROOT / raw).resolve()
        if not resolved.is_relative_to((root / slug).resolve()):
            raise HTTPException(status_code=400, detail=f"Kuyruk yolu proje sinirlari disinda: {raw!r}")
        return
    if require_slug_dir:
        validate_slug(raw)


_YOL_BAYRAKLARI = ("-o", "--dosya")


def _validate_flag_value(flag: str, val: str) -> None:
    """Bayrak degerini denetler: yol bayraklari proje klasorunde kalmali; digerlerinde ust dizin/mutlak yol yok."""
    if not val or "\x00" in val or "\n" in val or "\r" in val:
        raise HTTPException(status_code=400, detail=f"{flag} bayragi gecersiz bir deger iceriyor.")
    if flag in _YOL_BAYRAKLARI:
        if flag == "-o" and not (val.startswith("Filmler/") or Path(val).is_absolute()):
            raise HTTPException(status_code=400, detail="Cikti yolu Filmler/<slug>/ altinda olmalidir.")
        _validate_queue_path(val)
        return
    if ".." in Path(val).parts or val.startswith("/"):
        _validate_queue_path(val)


def _validate_kod_motor(sub: str, args: list[str]) -> None:
    """`kod --motor` degeri yalniz KOD_MOTORLARI beyaz listesinden olabilir."""
    if sub != "kod":
        return
    for i, a in enumerate(args):
        flag, esit, deger = a.partition("=")
        if flag != "--motor":
            continue
        if not esit:
            deger = args[i + 1] if i + 1 < len(args) else ""
        if deger not in KOD_MOTORLARI:
            raise HTTPException(status_code=400, detail=f"Gecersiz kod motoru: {deger!r} ({', '.join(KOD_MOTORLARI)}).")


def _validate_queue_command(komut: list[str]) -> list[str]:
    if not komut:
        raise HTTPException(status_code=400, detail="Kuyruk komutu bos olamaz.")
    sub = str(komut[0]).strip()
    if sub not in SAFE_QUEUE_SUBCOMMANDS:
        raise HTTPException(
            status_code=400,
            detail=f"Kuyruga yalniz guvenli alt komutlar ({', '.join(sorted(SAFE_QUEUE_SUBCOMMANDS))}) eklenebilir: {sub!r}",
        )
    cleaned = [sub]
    allowed_flags = _ALLOWED_QUEUE_FLAGS[sub]
    args = [str(a) for a in komut[1:]]

    for a in args:
        if not a or "\x00" in a or "\n" in a or "\r" in a:
            raise HTTPException(status_code=400, detail="Kuyruk argumani bos veya gecersiz karakter iceriyor.")
        if a in _FORBIDDEN_QUEUE_FLAGS:
            raise HTTPException(status_code=400, detail=f"Kuyrukta yasakli bayrak: {a!r}")
        if a.startswith("-"):
            flag_name, esit, deger = a.partition("=")
            if flag_name not in allowed_flags:
                raise HTTPException(status_code=400, detail=f"'{sub}' komutu icin izin verilmeyen bayrak: {flag_name!r}")
            # `--dosya=/etc/x` ve `-o=/tmp/x` bitisik bicimi de ayri argumanla ayni yol denetiminden gecer.
            if esit:
                _validate_flag_value(flag_name, deger)
        else:
            if ".." in Path(a).parts or a.startswith("/"):
                _validate_queue_path(a)
        cleaned.append(a)

    if sub in ("cekim", "kod"):
        if len(args) < 1 or args[0].startswith("-"):
            raise HTTPException(status_code=400, detail=f"'{sub}' komutu gecerli bir film yolu/kodu gerektirir.")
        _validate_queue_path(args[0], require_slug_dir=True)
    elif sub in _ALLOWED_SUBACTIONS:
        if len(args) < 2 or args[0] not in _ALLOWED_SUBACTIONS[sub]:
            raise HTTPException(status_code=400, detail=f"'{sub}' icin gecersiz alt islem.")
        if sub == "besteci":
            _validate_queue_path(args[1], require_slug_dir=True)
        else:
            _validate_queue_path(args[1], require_slug_dir=False)
            if not (args[1].startswith("Filmler/") or Path(args[1]).is_absolute()):
                raise HTTPException(status_code=400, detail=f"'{sub}' dosya yolu Filmler/<slug>/ altinda olmalidir.")

    _validate_kod_motor(sub, args)

    # Validate path-valued flag arguments (e.g. -o, --dosya)
    for i, a in enumerate(args):
        if a in _YOL_BAYRAKLARI:
            if i + 1 >= len(args):
                raise HTTPException(status_code=400, detail=f"{a} bayragi bir yol degeri gerektirir.")
            _validate_flag_value(a, args[i + 1])

    return cleaned


def _komut_filmi(komut: list[Any]) -> str | None:
    """Kuyruk komutunun ait oldugu film kodu (cekim/kod: 1. arguman, besteci/bitir: 2. arguman); okunamazsa None."""
    if not isinstance(komut, list) or len(komut) < 2:
        return None
    sub, args = str(komut[0]), [str(a) for a in komut[1:]]
    if sub in ("cekim", "kod"):
        hedef = args[0]
    elif sub in ("besteci", "bitir") and len(args) > 1:
        hedef = args[1]
    else:
        return None
    yol = Path(hedef)
    if yol.is_absolute():
        try:
            return yol.resolve().relative_to(_films_root()).parts[0]
        except (ValueError, IndexError):
            return None
    if hedef.startswith("Filmler/"):
        return yol.parts[1] if len(yol.parts) > 1 else None
    return yol.parts[0] if sub != "bitir" and yol.parts else None


def _kuyruk_gorunumu() -> dict[str, Any]:
    """Kuyruk okumasi + her satira `film` ve filmi diskte yoksa `sahipsiz` (L-01). Kayit dosyasina yazilmaz."""
    q = read_queue()
    root = _films_root()
    items = []
    for item in q.get("items", []):
        film = _komut_filmi(item.get("komut"))
        items.append({**item, "film": film, "sahipsiz": bool(film) and not (root / film).is_dir()})
    return {**q, "items": items}


def _sahipsiz_bekleyenler(q: dict[str, Any]) -> list[dict[str, Any]]:
    return [i for i in q["items"] if i.get("durum") == "bekliyor" and i.get("sahipsiz")]


def _sahipsiz_iletisi(sahipsiz: list[dict[str, Any]]) -> str:
    ozet = ", ".join(f"#{i.get('id')} {i.get('film')}" for i in sahipsiz)
    return (f"Kuyrukta filmi olmayan {len(sahipsiz)} bekleyen iş var ({ozet}). "
            "Kuyruk bu işlerle başlatılmaz; önce bu işleri kuyruktan silin.")


def _yerel_komut(komut: Any) -> bool:
    return bool(komut) and isinstance(komut, list) and str(komut[0]) in ("cekim", "motor")


def _yalniz_bulut_kapisi(q: dict[str, Any]) -> None:
    """`bulut_kip=zorunlu` iken yerel H3 `cekim` isi bekleyen kuyruk, belirtec/MLX/DUR/durum degisikligi oncesi 409 ile reddedilir."""
    if not any(_yerel_komut(i.get("komut")) and i.get("durum") == "bekliyor" for i in q.get("items", [])):
        return
    _yerel_h3_engeli()


def _yerel_h3_engeli() -> None:
    if str(SINEMA_PY.parent) not in sys.path:
        sys.path.insert(0, str(SINEMA_PY.parent))
    import _bulut_kip

    try:
        _bulut_kip.yerel_yol_engelle("yerel H3 çekimi (kuyruk)")
    except _bulut_kip.YerelYolEngellendi as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


class QueueAddRequest(BaseModel):
    ad: str
    tahmin_dk: float = 30.0
    komut: list[str]


class QueueStartRequest(BaseModel):
    bitis: str | None = None
    hata_durdur: bool = False
    dry_run: bool = True
    confirm_token: str | None = None


@router.get("/queue")
async def get_queue() -> dict[str, Any]:
    return _kuyruk_gorunumu()


@router.post("/queue/items")
async def add_queue_item(body: QueueAddRequest) -> dict[str, Any]:
    clean_komut = _validate_queue_command(body.komut)
    if _yerel_komut(clean_komut):
        _yerel_h3_engeli()  # zorunlu kipte yerel H3 isi kuyruga hic girmez
    film = _komut_filmi(clean_komut)
    if film:
        guards.get_project_dir(film)
    argv = [
        "ekle",
        "--tahmin",
        str(max(1, round(body.tahmin_dk))),
        "--ad",
        body.ad.strip() or clean_komut[0],
        "--",
        *clean_komut,
    ]
    code, out, err = await runner.run_capture("kuyruk", argv, timeout=15.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "output": out.strip(), "queue": _kuyruk_gorunumu()}


@router.delete("/queue/items/{item_id}")
async def delete_queue_item(item_id: int) -> dict[str, Any]:
    q = read_queue()
    item = next((i for i in q["items"] if i.get("id") == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail=f"Kuyruk ogesi bulunamadi: #{item_id}")
    if item.get("durum") == "calisiyor":
        raise HTTPException(status_code=409, detail="Calisan kuyruk ogesi silinemez; once DUR ile durdurun.")
    code, out, err = await runner.run_capture("kuyruk", ["sil", "--id", str(item_id)], timeout=15.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "queue": _kuyruk_gorunumu()}


@router.post("/queue/clean")
async def clean_queue() -> dict[str, Any]:
    code, out, err = await runner.run_capture("kuyruk", ["temizle"], timeout=15.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "queue": _kuyruk_gorunumu()}


@router.post("/queue/start")
async def start_queue(body: QueueStartRequest) -> dict[str, Any]:
    argv = ["calistir"]
    if body.bitis and body.bitis.strip():
        if not TIME_RE.match(body.bitis.strip()):
            raise HTTPException(status_code=400, detail="bitis saati HH:MM biciminde olmalidir.")
        argv.extend(["--bitis", body.bitis.strip()])
    if body.hata_durdur:
        argv.append("--hata-durdur")

    _yalniz_bulut_kapisi(_kuyruk_gorunumu())
    sahipsiz = _sahipsiz_bekleyenler(_kuyruk_gorunumu())
    if body.dry_run:
        code, out, err = await runner.run_capture("kuyruk", [*argv, "--dry-run"], timeout=20.0)
        telemetry = await collect_telemetry()
        _yalniz_bulut_kapisi(_kuyruk_gorunumu())  # kuru calistirma/RAM sirasinda kip degistiyse belirtec verme
        ok = code == 0 and not sahipsiz
        token = dry_run_store.issue(["kuyruk", *argv]) if ok else None  # basarisiz on kontrol onaylanamaz
        return {
            "dry_run": True,
            "ok": ok,
            "stdout": out,
            "stderr": "\n".join(filter(None, [_sahipsiz_iletisi(sahipsiz) if sahipsiz else "", err])),
            "ram_preflight": telemetry["ram"],
            "confirm_token": token,
            "sahipsiz": sahipsiz,
        }
    if sahipsiz:
        raise HTTPException(status_code=409, detail=_sahipsiz_iletisi(sahipsiz))

    dry_run_store.verify(body.confirm_token, ["kuyruk", *argv])

    dur_vardi: dict[str, Any] = {"v": False, "icerik": ""}

    def _dur_geri_yukle(kod: int) -> None:
        """Son kip denetiminden sonra kip degisip cocuk kapida reddettiyse silinen DUR kaydi geri konur."""
        if kod != 0 and dur_vardi["v"]:
            QUEUE_DUR_FILE.parent.mkdir(parents=True, exist_ok=True)
            QUEUE_DUR_FILE.write_text(dur_vardi["icerik"], encoding="utf-8")

    async def _pre_start() -> None:
        _yalniz_bulut_kapisi(_kuyruk_gorunumu())  # RAM beklerken eklenen H3 isi: DUR/belirtec/MLX'e dokunmadan once yeniden denetle
        await asyncio.to_thread(unload_mlx_and_wait)
        telemetry = await collect_telemetry()
        check_ram_preflight(telemetry)
        _yalniz_bulut_kapisi(_kuyruk_gorunumu())  # RAM beklemesinden sonra, DUR silinmeden hemen once son denetim
        if QUEUE_DUR_FILE.exists():
            dur_vardi["v"] = True
            dur_vardi["icerik"] = QUEUE_DUR_FILE.read_text(encoding="utf-8", errors="replace")
            QUEUE_DUR_FILE.unlink(missing_ok=True)

    job = await runner.start_job(
        "kuyruk",
        argv,
        label="Gece GPU Kuyrugu",
        is_gpu=True,
        pre_start=_pre_start,
        on_finish=_dur_geri_yukle,
        wait_timeout_s=20.0,
    )
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir (RAM/GPU reddi yeniden denenebilir)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/queue/stop")
async def stop_queue() -> dict[str, Any]:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    QUEUE_DUR_FILE.write_text("GUI gece kuyrugu DUR istegi\n", encoding="utf-8")
    return {"ok": True, "dur_path": str(QUEUE_DUR_FILE)}
