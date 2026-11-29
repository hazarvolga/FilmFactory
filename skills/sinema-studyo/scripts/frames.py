#!/usr/bin/env python3
"""Frame tools for review and continuity (ffmpeg/ffprobe only).

  frames.py sheet   <video> [-o sheet.png] [--cols 6 --rows 3 --width 1600]   contact sheet (evenly spaced frames)
  frames.py extract <video> --at last|first|<seconds> -o out.png [--size 640x384]
                    exact frame grab; 'last' counts frames (never guesses) -> handoff image for the next i2v shot
  frames.py seam    <clipA> <clipB> [-o seam.png] [--n 4]                    last n frames of A next to first n of B
  frames.py count   <video>                                                  frames, fps, duration, audio yes/no
  frames.py split   <video> -o <dir> [--threshold 27 --min 0.5]              cut an external clip at its scene cuts
                    (PySceneDetect) into <dir>/parca_NN.mp4 + parcalar.json; prints the segment list as JSON

Look at the PNGs yourself (image viewing) and describe what you see: faces, hands, wardrobe, props,
screen direction, light. The engine's quality gate never checks motion or continuity.
"""
import argparse, json, os, subprocess, sys, tempfile

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("ffmpeg error: " + r.stderr[-800:])
    return r.stdout

def probe(path):
    out = run(["ffprobe", "-v", "error", "-count_frames", "-show_entries",
               "stream=codec_type,nb_read_frames,r_frame_rate,width,height:format=duration", "-of", "json", path])
    j = json.loads(out)
    v = next((s for s in j["streams"] if s["codec_type"] == "video"), None)
    if not v:
        sys.exit("no video stream")
    num, den = v["r_frame_rate"].split("/")
    return {"frames": int(v.get("nb_read_frames", 0)), "fps": round(int(num) / int(den), 3), "width": v["width"],
            "height": v["height"], "duration": float(j["format"].get("duration", 0)),
            "audio": any(s["codec_type"] == "audio" for s in j["streams"])}

def grab(path, index, out, size=None):
    vf = f"select=eq(n\\,{index})"
    if size:
        w, h = size.split("x")
        vf += f",scale={w}:{h}:flags=lanczos"
    run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vf", vf, "-fps_mode", "passthrough", "-frames:v", "1", out])
    if not os.path.exists(out):
        sys.exit("frame not written")

def cmd_sheet(a):
    p = probe(a.video)
    n = a.cols * a.rows
    idx = [round(i * (p["frames"] - 1) / (n - 1)) for i in range(n)] if p["frames"] > n else list(range(p["frames"]))
    sel = "+".join(f"eq(n\\,{i})" for i in idx)
    tw = a.width // a.cols
    out = a.o or os.path.splitext(a.video)[0] + "_sheet.png"
    vf = (f"select='{sel}',scale={tw}:-2,drawtext=text='%{{pts\\:hms}}':x=4:y=4:fontsize=14:fontcolor=white:box=1:boxcolor=black@0.6,"
          f"tile={a.cols}x{a.rows}:padding=4:color=black")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-vf", vf, "-fps_mode", "passthrough", "-frames:v", "1", out], capture_output=True, text=True)
    if r.returncode:  # drawtext may be missing a font on some builds: retry without labels
        vf = f"select='{sel}',scale={tw}:-2,tile={a.cols}x{a.rows}:padding=4:color=black"
        run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-vf", vf, "-fps_mode", "passthrough", "-frames:v", "1", out])
    print(json.dumps({"sheet": out, "frames_shown": idx, **p}))

def cmd_extract(a):
    p = probe(a.video)
    if a.at == "last":
        i = p["frames"] - 1
    elif a.at == "first":
        i = 0
    else:
        i = min(p["frames"] - 1, round(float(a.at) * p["fps"]))
    grab(a.video, i, a.o, a.size)
    print(json.dumps({"frame_index": i, "of": p["frames"], "out": a.o}))

def cmd_seam(a):
    pa = probe(a.a)
    probe(a.b)  # ikinci klibin okunabildigini dogrular
    tmp = tempfile.mkdtemp()
    files = []
    for k in range(a.n):
        f = os.path.join(tmp, f"a{k}.png"); grab(a.a, pa["frames"] - a.n + k, f, "320x192"); files.append(f)
    for k in range(a.n):
        f = os.path.join(tmp, f"b{k}.png"); grab(a.b, k, f, "320x192"); files.append(f)
    out = a.o or "seam.png"
    inputs = sum((["-i", f] for f in files), [])
    run(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex",
         "".join(f"[{i}]" for i in range(len(files))) + f"hstack=inputs={len(files)}", out])
    print(json.dumps({"seam": out, "a_last_frames": a.n, "b_first_frames": a.n}))

def cmd_split(a):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import _sahne_bol
    if not _sahne_bol.tespit_hazir():
        sys.exit("scenedetect is not installed (uv pip install scenedetect)")
    try:
        parcalar = _sahne_bol.bol(a.video, a.o, esik=a.threshold, min_sure=a.min)
    except (ValueError, RuntimeError, OSError) as e:
        sys.exit(f"split failed: {e}")
    print(json.dumps({"klasor": a.o, "parcalar": parcalar}, ensure_ascii=False))

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("sheet"); p.add_argument("video"); p.add_argument("-o")
    p.add_argument("--cols", type=int, default=6); p.add_argument("--rows", type=int, default=3); p.add_argument("--width", type=int, default=1600)
    p = sp.add_parser("extract"); p.add_argument("video"); p.add_argument("--at", default="last"); p.add_argument("-o", required=True); p.add_argument("--size")
    p = sp.add_parser("seam"); p.add_argument("a"); p.add_argument("b"); p.add_argument("-o"); p.add_argument("--n", type=int, default=4)
    p = sp.add_parser("count"); p.add_argument("video")
    p = sp.add_parser("split"); p.add_argument("video"); p.add_argument("-o", required=True)
    p.add_argument("--threshold", type=float, default=27.0); p.add_argument("--min", type=float, default=0.5)
    a = ap.parse_args()
    if a.cmd == "count":
        print(json.dumps(probe(a.video))); return
    {"sheet": cmd_sheet, "extract": cmd_extract, "seam": cmd_seam, "split": cmd_split}[a.cmd](a)

if __name__ == "__main__":
    main()
