from gui.backend.tests.test_kuyruk_baslatma_denetim import _dry, bos_kuyruk  # noqa: F401


# --- C-07 -------------------------------------------------------------------------------------------------------

def test_basarisiz_dry_run_belirtec_vermez(monkeypatch, bos_kuyruk):
    res = _dry(monkeypatch, code=2)
    assert res["ok"] is False
    assert res["confirm_token"] is None
