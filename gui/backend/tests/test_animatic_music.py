import asyncio
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from gui.backend.routes import storyboard


def test_music_position_from_disk_and_export_args(tmp_path, monkeypatch):
    asyncio.run(check_music_position(tmp_path, monkeypatch))


async def check_music_position(tmp_path, monkeypatch):
    monkeypatch.setattr(storyboard, "get_project_dir", lambda slug: tmp_path)
    monkeypatch.setattr(storyboard, "film_arg", lambda slug: str(tmp_path))
    wav = tmp_path / "06_ses" / "maket.wav"
    wav.parent.mkdir()
    wav.write_bytes(b"test audio fixture")
    monkeypatch.setattr(storyboard, "resolve_project_path", lambda slug, path, **kwargs: tmp_path / path)
    body = storyboard.AnimaticMusicRequest(muzik_rel_path="06_ses/maket.wav", baslangic_s=1.375)
    saved = await storyboard.put_animatic_music("deneme", body)
    assert storyboard._animatik_yerlesim("deneme") == saved["animatik_muzik"]
    assert saved["animatik_muzik"]["baslangic_s"] == 1.375

    calls = []

    async def start_job(command, args, **kwargs):
        calls.append(args)
        return SimpleNamespace(job_id="test")

    monkeypatch.setattr(storyboard.runner, "start_job", start_job)
    await storyboard.build_storyboard_animatic("deneme", storyboard.AnimaticRequest(
        muzik_rel_path="06_ses/maket.wav", muzik_baslangic_s=1.375,
    ))
    assert calls[0][-4:] == ["--muzik", str(wav), "--muzik-baslangic", "1.375"]
    await storyboard.build_storyboard_animatic("deneme", storyboard.AnimaticRequest(muzik_rel_path="06_ses/maket.wav"))
    assert "--muzik-baslangic" not in calls[1]

    with pytest.raises(HTTPException) as invalid:
        await storyboard.put_animatic_music("deneme", storyboard.AnimaticMusicRequest(muzik_rel_path="06_ses/missing"))
    assert invalid.value.status_code == 422
    assert storyboard._animatik_yerlesim("deneme") == saved["animatik_muzik"]
    await storyboard.put_animatic_music("deneme", storyboard.AnimaticMusicRequest())
    assert storyboard._animatik_yerlesim("deneme") is None
