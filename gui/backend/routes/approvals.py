"""Director approval routes: gate status, storyboard approval, theme approval."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from ..approvals import approve, read_approvals
from ..guards import validate_slug

router = APIRouter(tags=["approvals"])


class StoryboardApprovalRequest(BaseModel):
    note: str = ""


class ThemeApprovalRequest(BaseModel):
    tema: str = "A"
    note: str = ""


@router.get("/projects/{slug}/approvals")
async def get_approvals(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    return await read_approvals(slug)


@router.post("/projects/{slug}/approvals/storyboard")
async def approve_storyboard(slug: str, body: StoryboardApprovalRequest) -> dict[str, Any]:
    validate_slug(slug)
    return await approve(slug, "storyboard", body.note)


@router.post("/projects/{slug}/approvals/tema")
async def approve_theme(slug: str, body: ThemeApprovalRequest) -> dict[str, Any]:
    validate_slug(slug)
    return await approve(slug, "tema", body.note, tema=body.tema)
