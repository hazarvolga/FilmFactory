"""Bridge between the GUI and the sinema-studyo approval record (<film>/onaylar.json).

The skill owns the record: every read and write goes through `sinema.py onay`, so the GUI and
the command line can never disagree about what the director approved. Films started before
sinema-studyo 2.4.0 (`zorunlu` false) keep the old GUI-only tick store and are never blocked.
Only the hard gates (`_kapi_kademe.SERT_KAPILAR`) close the flow; other missing or stale approvals are
warnings, and the on-screen approval note is optional.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import HTTPException

from . import brief_draft  # noqa: F401  (puts the skill scripts on sys.path)
from .editors import update_shot_gate
from .guards import film_arg, get_project_dir
from .runner import runner

import _kapi_kademe  # skill module (on sys.path via brief_draft; editors imports it)  # isort: skip

GATE_KEYS = ("bakis_yonu", "anatomi", "fizik")
SHOOT_GATES = ("keyframe kontrol",)


def skill_error(out: str, err: str) -> str:
    lines = [ln.strip() for ln in (err.strip() or out.strip() or "onay komutu basarisiz").splitlines() if ln.strip()]
    hata = next((ln for ln in reversed(lines) if ln.startswith("HATA:")), None)
    text = hata or (lines[-1] if lines else "onay komutu basarisiz")
    return text.removeprefix("HATA: ").strip()


async def _onay(args: list[str]) -> tuple[int, str, str]:
    return await runner.run_capture("onay", args, timeout=20.0)


def _approval_sources(slug: str) -> dict[str, Any]:
    """Reads `kaynak` (yonetmen|otomatik) per approval record from onaylar.json (backward compatible)."""
    path = get_project_dir(slug) / "onaylar.json"
    if not path.exists():
        return {}
    try:
        onaylar = json.loads(path.read_text(encoding="utf-8")).get("onaylar") or {}
    except (OSError, ValueError):
        return {}
    out: dict[str, Any] = {}
    sb = onaylar.get("storyboard")
    if isinstance(sb, dict):
        out["storyboard"] = sb.get("kaynak") or "yonetmen"
    pl = onaylar.get("picture_lock")
    if isinstance(pl, dict):
        out["picture_lock"] = pl.get("kaynak") or "yonetmen"
    for group in ("tema", "keyframe", "niyet"):
        bag = onaylar.get(group)
        if isinstance(bag, dict):
            out[group] = {
                k: (v.get("kaynak") or "yonetmen")
                for k, v in bag.items()
                if isinstance(v, dict)
            }
    return out


async def read_approvals(slug: str) -> dict[str, Any]:
    """Gate state from `onay liste --json`, plus the gates that actually block this film."""
    code, out, err = await _onay(["liste", film_arg(slug), "--json"])
    if code != 0:
        raise HTTPException(status_code=502, detail=f"Onay durumu okunamadi: {skill_error(out, err)}")
    try:
        data = json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise HTTPException(status_code=502, detail="Onay durumu cozumlenemedi.") from exc
    gates = [{"ad": "brief", "sorun": data.get("brief", ""), "kademe": _kapi_kademe.kademe("brief")}, *data.get("kapilar", [])]
    open_issues = [g for g in gates if g["sorun"]]
    closed = [g for g in open_issues if g.get("kademe", _kapi_kademe.kademe(g["ad"])) == "sert"] if data.get("zorunlu") else []
    return {
        **data,
        "kapilar": gates,
        "closed_gates": closed,
        "warnings": [g for g in open_issues if g not in closed],
        "kaynak": _approval_sources(slug),
    }


def closed_for(approvals: dict[str, Any], names: tuple[str, ...]) -> list[dict[str, str]]:
    return [g for g in approvals["closed_gates"] if g["ad"] in names]


def _draft_ticks(slug: str) -> dict[str, Any]:
    path = get_project_dir(slug) / "03_previz" / ".gui_gates.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def apply_to_storyboard(slug: str, storyboard: dict[str, Any], approvals: dict[str, Any]) -> dict[str, Any]:
    """Adds approval_status and gates_kaynak per shot; unrecorded or automatic pre-records never pass as director-approved."""
    draft = _draft_ticks(slug) if approvals.get("zorunlu") else {}
    kf_sources = (approvals.get("kaynak") or {}).get("keyframe") or {}
    shots = []
    for shot in storyboard.get("shots", []):
        sid = shot["id"]
        status = approvals.get("keyframe", {}).get(sid)
        gates = dict(shot["gates"])
        recorded = bool(shot.get("gates_kayitli"))
        kaynak = shot.get("gates_kaynak")
        if approvals.get("zorunlu"):
            saved = draft.get(sid, {})
            recorded = status in ("ok", "bayat") or (status == "eksik" and recorded)
            if status in ("ok", "bayat"):
                kaynak = kf_sources.get(sid) or kaynak or "yonetmen"
            else:
                kaynak = None
            yonetmen_ok = (status == "ok") and (kaynak != "otomatik")
            gates = {
                k: yonetmen_ok or (status == "eksik" and recorded and bool(saved.get(k)))
                for k in GATE_KEYS
            }
        else:
            if not recorded:
                gates = {k: False for k in GATE_KEYS}
                kaynak = None
            elif kaynak == "otomatik":
                gates = {k: False for k in GATE_KEYS}
        shots.append({
            **shot,
            "gates": gates,
            "gates_kayitli": recorded,
            "gates_kaynak": kaynak,
            "approval_status": status,
        })
    return {**storyboard, "shots": shots, "approvals": approvals}


async def set_keyframe_gate(slug: str, shot_id: str, gates: dict[str, bool], note: str | None = None) -> None:
    """Saves the ticks; on a gated film three ticks record the approval, anything less revokes it.
    The record carries only the director's own optional note (never a fixed text); kaynak stays 'yonetmen'."""
    update_shot_gate(slug, shot_id, gates=gates)
    approvals = await read_approvals(slug)
    if not approvals.get("zorunlu"):
        return
    ticks = _draft_ticks(slug).get(shot_id, {})
    recorded = approvals.get("keyframe", {}).get(shot_id) in ("ok", "bayat")
    if all(ticks.get(k) for k in GATE_KEYS):
        args = ["ver", film_arg(slug), "--kapi", "keyframe", "--shot", shot_id,
                "--bakis", "ok", "--anatomi", "ok", "--fizik", "ok"]
        soz = (note or "").strip()
        if soz:
            args.append(f"--not={soz}")  # "=": "-" ile baslayan soz secenek sanilmaz
        code, out, err = await _onay(args)
        if code != 0:
            raise HTTPException(status_code=409, detail=skill_error(out, err))
    elif recorded:
        # Taslak once yazildi; kayitli onay kalirsa okuma yine kayda gore (tam isaretli) gosterir.
        code, out, err = await _onay(["geri-al", film_arg(slug), "--kapi", "keyframe", "--shot", shot_id])
        if code != 0:
            raise HTTPException(status_code=409, detail=skill_error(out, err))


EKRAN_ONAY_NOTU = "Ekrandan onaylandı"


def ekran_notu(note: str | None) -> str:
    """Ekrandaki tiklama yonetmenin onayidir; soz yazmadiysa kayda varsayilan not girer (CLI ve MCP yolu not ister)."""
    return (note or "").strip() or EKRAN_ONAY_NOTU


async def approve(slug: str, gate: str, note: str, tema: str | None = None) -> dict[str, Any]:
    """Records the director's approval given from the screen; an empty note becomes the default screen note."""
    args = ["ver", film_arg(slug), "--kapi", gate, f"--not={ekran_notu(note)}"]  # "=": "-" ile baslayan soz secenek sanilmaz
    if gate == "tema":
        args += ["--tema", tema or "A"]
    code, out, err = await _onay(args)
    if code != 0:
        raise HTTPException(status_code=409, detail=skill_error(out, err))
    return await read_approvals(slug)


async def remove_record(slug: str, gate: str) -> None:
    """Only the `onay geri-al` step (no re-read): no record is a 409. Returning means the record is gone."""
    code, out, err = await _onay(["geri-al", film_arg(slug), "--kapi", gate])
    if code != 0:
        raise HTTPException(status_code=409, detail=skill_error(out, err))


async def revoke(slug: str, gate: str) -> dict[str, Any]:
    """Removes the director's storyboard or picture-lock record (`onay geri-al`) and returns the new gate state."""
    await remove_record(slug, gate)
    return await read_approvals(slug)
