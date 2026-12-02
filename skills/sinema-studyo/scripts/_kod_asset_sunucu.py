"""Gecici yerel loopback HTTP asset sunucusu (127.0.0.1:ephemeral).

`sahne3d` HTML sahnelerinde buyuk `.glb` dosyalarini 280 MB base64 gommek yerine
yalnizca acikca kaydedilmis (whitelist) yollari rastgele token altinda salt-okunur sunar.
"""

from __future__ import annotations

import http.server
import secrets
import socketserver
import threading
from pathlib import Path


class _ThreadedHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class YerelAssetSunucu:
    """Context manager olarak calisan salt-okunur 127.0.0.1 asset sunucusu."""

    def __init__(self) -> None:
        self._token = secrets.token_urlsafe(16)
        self._dosyalar: dict[str, Path] = {}
        self._srv: _ThreadedHTTPServer | None = None
        self._thread: threading.Thread | None = None

    @property
    def port(self) -> int:
        if self._srv is None:
            raise RuntimeError("YerelAssetSunucu henuz baslatilmadi")
        return int(self._srv.server_address[1])

    def kaydet(self, yol: Path | str) -> str:
        """Yalniz bu dosya yolunu beyaz listeye ekler ve loopback URL'ini dondurur."""
        p = Path(yol).resolve()
        if not p.is_file():
            raise FileNotFoundError(f"Asset dosyasi yok: {p}")
        anahtar = f"{len(self._dosyalar)}_{p.name}"
        self._dosyalar[anahtar] = p
        return f"http://127.0.0.1:{self.port}/{self._token}/{anahtar}"

    def baslat(self) -> YerelAssetSunucu:
        token = self._token
        dosyalar = self._dosyalar

        class _Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return

            def do_GET(self) -> None:  # noqa: N802
                parcalar = [p for p in self.path.split("?", 1)[0].split("/") if p]
                if len(parcalar) != 2 or parcalar[0] != token or parcalar[1] not in dosyalar:
                    self.send_response(404)
                    self.end_headers()
                    return
                hedef = dosyalar[parcalar[1]]
                try:
                    veri = hedef.read_bytes()
                except OSError:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "model/gltf-binary" if hedef.suffix.lower() == ".glb" else "application/octet-stream")
                self.send_header("Content-Length", str(len(veri)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(veri)

        self._srv = _ThreadedHTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)
        self._thread.start()
        return self

    def kapat(self) -> None:
        if self._srv is not None:
            self._srv.shutdown()
            self._srv.server_close()
            self._srv = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def __enter__(self) -> YerelAssetSunucu:
        return self.baslat()

    def __exit__(self, *_exc: object) -> None:
        self.kapat()
