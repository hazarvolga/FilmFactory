"""Lyria 3.5 ile muzik adayi uretimi (besteci uret -> mlx_medya.muzik_uret). Cover/repaint/extract desteklenmez."""
from __future__ import annotations

import json
from pathlib import Path

import _google_medya


def istem(prompt: str, sure, bpm, keyscale, meter, lyrics) -> str:
    parca = [prompt.strip(), f"Duration about {int(sure)} seconds."]
    if bpm:
        parca.append(f"Tempo {int(bpm)} BPM.")
    if keyscale:
        parca.append(f"Key {keyscale}.")
    if meter:
        parca.append(f"Time signature {meter}.")
    parca.append(f"Lyrics: {lyrics}" if lyrics and str(lyrics).strip() else "Instrumental only, no vocals.")
    return " ".join(parca)


def uret(hedef, secim: str, prompt: str, sure, bpm, keyscale, meter, lyrics, film: str = "") -> str:
    govde = {"contents": [{"parts": [{"text": istem(prompt, sure, bpm, keyscale, meter, lyrics)}]}],
             "generationConfig": {"responseModalities": ["AUDIO", "TEXT"], "responseFormat": {"audio": {"mimeType": "AUDIO_WAV"}}}}
    ham = _google_medya.ses_cagrisi(secim, govde, "muzik", film)
    Path(hedef).parent.mkdir(parents=True, exist_ok=True)
    Path(hedef).write_bytes(_google_medya.wav_yap(ham, 48000, 2))
    Path(str(hedef) + ".json").write_text(json.dumps({"model": secim, "prompt": prompt, "sure": sure, "bpm": bpm,
                                                       "keyscale": keyscale, "timesignature": meter}, ensure_ascii=False, indent=1),
                                          encoding="utf-8")
    return str(hedef)
