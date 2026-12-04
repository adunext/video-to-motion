#!/usr/bin/env python3
"""Measure a finished video: size, length, cuts and shot lengths, plus one picture per shot.
Needs ffmpeg and ffprobe on PATH. Cuts are found from picture change only: check them against shots.jpg."""
import argparse, json, math, os, re, subprocess, sys, tempfile


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"{cmd[0]} failed:\n{p.stderr[-800:]}")
    return p


def display_size(stream):
    """Apply a quarter-turn display matrix, matching FFmpeg's thumbnail orientation."""
    width, height = stream["width"], stream["height"]
    # Modern FFprobe exposes a display matrix; some older builds expose rotate as a tag.
    rotations = [data.get("rotation") for data in stream.get("side_data_list", [])]
    rotations.append(stream.get("tags", {}).get("rotate"))
    for value in rotations:
        try:
            rotation = float(value)
        except (TypeError, ValueError):
            continue
        if math.isfinite(rotation):
            if abs(rotation % 180 - 90) <= 1:
                return height, width
            break
    return width, height


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("video")
    ap.add_argument("--out", default="blueprint")
    ap.add_argument("--threshold", type=float, default=0.3, help="picture change that counts as a cut (0-1)")
    ap.add_argument("--min-shot", type=float, default=0.25, help="shortest shot in seconds")
    a = ap.parse_args()
    src = os.path.abspath(a.video)
    if not os.path.isfile(src):
        sys.exit(f"no such file: {a.video}")
    info = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "V:0", "-show_entries",
                           "stream=index,width,height,avg_frame_rate:stream_side_data=rotation:stream_tags=rotate:format=duration", "-of", "json", src]).stdout)
    if not info.get("streams"):
        sys.exit("no video stream (excluding cover art)")
    v, dur = info["streams"][0], float(info["format"]["duration"])
    video_map = f"0:{v['index']}"
    width, height = display_size(v)
    num, den = (int(x) for x in v["avg_frame_rate"].split("/"))
    log = run(["ffmpeg", "-hide_banner", "-nostats", "-i", src, "-map", video_map, "-vf",
               f"scale=320:-2,select='gt(scene,{a.threshold})',showinfo", "-f", "null", "-"]).stderr
    marks = [0.0]
    # Keep each accepted cut's integer PTS for exact frame selection below.
    cut_pts = []
    for pts, timestamp in re.findall(r"\bpts:\s*(-?\d+)\s+pts_time:(\S+)", log):
        t = float(timestamp)
        if t - marks[-1] >= a.min_shot and dur - t >= a.min_shot:
            marks.append(t)
            cut_pts.append(int(pts))
    marks.append(dur)
    shots = []
    for n, (s, e) in enumerate(zip(marks, marks[1:]), 1):
        d = e - s
        shots.append({"n": n, "start": round(s, 3), "end": round(e, 3), "dur": round(d, 3),
                      "pace": "quick" if d < 2 else "hold" if d > 6 else "mid", "role": "", "note": ""})
    os.makedirs(a.out, exist_ok=True)
    # Use only this run's thumbnails; older frames must not enter the contact sheet.
    with tempfile.TemporaryDirectory(prefix=".shots-", dir=a.out) as thumbs:
        # Decode in presentation order. An accurate seek *inside* a held frame
        # can skip it and return the next shot (or no frame on the final shot).
        # Select the first decoded frame and the exact frames that started cuts.
        select = "+".join(["eq(n,0)", *(f"eq(pts,{pts})" for pts in cut_pts)])
        filters = os.path.join(thumbs, "frames.filter")
        with open(filters, "w", encoding="ascii") as f:
            # Fit the post-rotation display aspect before padding a square-pixel JPEG.
            # Round to even dimensions for chroma subsampling (works before reset_sar).
            f.write(f"select='{select}',"
                    "scale=w='max(2,2*round(min(240,320*dar)/2))':"
                    "h='max(2,2*round(min(320,240/dar)/2))',setsar=1,"
                    "pad=240:320:(ow-iw)/2:(oh-ih)/2")
        run(["ffmpeg", "-v", "error", "-y", "-i", src, "-map", video_map,
             "-filter_script:v", filters, "-vsync", "0", "-frames:v", str(len(shots)),
             os.path.join(thumbs, "%04d.jpg")])
        if any(not os.path.isfile(os.path.join(thumbs, f"{s['n']:04d}.jpg")) for s in shots):
            sys.exit("could not extract one thumbnail for each measured shot")
        cols = min(8, len(shots))
        grid = f"tile={cols}x{math.ceil(len(shots) / cols)}:nb_frames={len(shots)}:padding=4"
        run(["ffmpeg", "-v", "error", "-y", "-framerate", "1", "-i", os.path.join(thumbs, "%04d.jpg"),
             "-frames:v", "1", "-vf", grid, os.path.join(thumbs, "sheet.jpg")])
        os.replace(os.path.join(thumbs, "sheet.jpg"), os.path.join(a.out, "shots.jpg"))
    data = {"source": {"file": os.path.basename(src), "duration": round(dur, 3), "width": width, "height": height,
                       "fps": round(num / den, 3) if den else None},
            "shots": shots, "sections": [], "slots": [], "questions": []}
    with open(os.path.join(a.out, "blueprint.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    c = {k: sum(s["pace"] == k for s in shots) for k in ("quick", "mid", "hold")}
    print(f"{len(shots)} shots in {dur:.1f}s · quick {c['quick']} · mid {c['mid']} · hold {c['hold']}")
    print(f"-> {os.path.join(a.out, 'blueprint.json')} and shots.jpg")


if __name__ == "__main__":
    main()
