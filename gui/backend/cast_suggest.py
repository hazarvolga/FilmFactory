"""'AI ile Oner': bir sureklilik kartinin KENDISINE ozel en cok 3 tarif onerisi. Cekirdek skill'dedir (`_kart_oner.py`),
boylece GUI, "Brief'ten oner" ve otomatik pilot ayni kaniti ve ayni eleme kurallarini kullanir. Bu dosya yeniden disa aktarir."""

from __future__ import annotations  # noqa: I001  (skill import must follow brief_draft's sys.path setup)

from .brief_draft import _yorumcu  # noqa: F401  (puts the skill scripts on sys.path)

from _kart_oner import baglam_topla, kullanici_mesaji, oner, oner_sonuc, tek_oneri  # noqa: F401
