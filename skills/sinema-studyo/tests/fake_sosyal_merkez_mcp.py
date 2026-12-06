#!/usr/bin/env python3
"""Sahte Sosyal Merkez MCP sunucusu (JSON-RPC 2.0, satir bazli stdio). GERCEK uygulama testlerde ASLA calistirilmaz.
Ortam: FAKE_LOG (cagri gunlugu dosyasi), FAKE_PID (surec kimligi dosyasi), FAKE_MODE (normal | hang | arac_hata | bos)."""
import json
import os
import sys
import time

LOG, PID, MODE = os.environ.get("FAKE_LOG"), os.environ.get("FAKE_PID"), os.environ.get("FAKE_MODE", "normal")
if PID:
    _pid_tmp = f"{PID}.{os.getpid()}.tmp"
    with open(_pid_tmp, "w", encoding="utf-8") as _f:
        _f.write(str(os.getpid()))
    os.replace(_pid_tmp, PID)


def yanit(i, sonuc):
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": i, "result": sonuc}) + "\n")
    sys.stdout.flush()


for satir in sys.stdin:
    try:
        m = json.loads(satir)
    except ValueError:
        continue
    yontem, i, p = m.get("method"), m.get("id"), m.get("params") or {}
    if LOG:
        open(LOG, "a").write(json.dumps({"yontem": yontem, "ad": p.get("name"), "args": p.get("arguments"),
                                         "ajan": os.environ.get("SOSYAL_MERKEZ_AGENT")}) + "\n")
    if i is None:
        continue
    if yontem == "initialize":
        yanit(i, {"protocolVersion": "2025-06-18", "capabilities": {}, "serverInfo": {"name": "sosyal-merkez", "version": "9.9.9"}})
    elif yontem == "tools/list":
        yanit(i, {"tools": []})
    elif yontem == "tools/call":
        if MODE == "hang":
            time.sleep(60)
            continue
        ad, a = p["name"], p.get("arguments") or {}
        if MODE == "arac_hata":
            yanit(i, {"content": [{"type": "text", "text": "not_found: account:7"}], "isError": True})
            continue
        if ad == "list_accounts":
            veri = [{"id": 3, "platform": "youtube", "display_name": "Kanal", "status": "connected"}]
        elif ad == "get_status":
            veri = {"queue_depth": 0}
        elif ad == "create_draft":
            veri = {"dry_run": True, **a} if a.get("dry_run") else {"id": 41, "status": "draft", "actor": "mcp", **a}
        else:
            veri = {"yanlis": ad}
        yanit(i, {"content": [{"type": "text", "text": json.dumps(veri)}], "isError": False})
