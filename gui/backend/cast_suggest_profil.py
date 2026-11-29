"""'AI ile Oner' sekme profilleri: cekirdek skill'dedir (`_kart_profil.py`), boylece GUI, "Brief'ten oner" ve otomatik
pilot ayni alan semasini ve ayni birlestirmeyi kullanir. Bu dosya yalniz yeniden disa aktarir."""

from __future__ import annotations  # noqa: I001  (skill import must follow brief_draft's sys.path setup)

from .brief_draft import _yorumcu  # noqa: F401  (puts the skill scripts on sys.path)

from _kart_profil import ORTAK, PROFILLER, TURKCE_HARF, Profil, derle, profil, sema, sistem  # noqa: F401
