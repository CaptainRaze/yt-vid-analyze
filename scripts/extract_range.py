#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pillow>=10.0.0",
# ]
# ///
"""
Extract a dense or TRUE native frame-by-frame zoom window from any video file
and assemble labeled contact sheet(s) for surgical inspection of hooks, cuts,
transitions, captions, or ending loops.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps  # type: ignore

    HAS_PIL = True
except ImportError:
    HAS_PIL = False

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def parse_ts(val: str) -> float:
    val = val.strip()
    if ":" not in val:
        return float(val)
    parts = val.split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    raise ValueError(f"Invalid timestamp: {val}")


def fmt_ms(sec: float) -> str:
    mins = int(sec // 60)
    rem = sec % 60
    return f"{mins:02d}:{rem:06.3f}"


def load_font(size: int) -> Any:
    for p in FONT_CANDIDATES:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def probe_fps_dims(video: Path) -> tuple[float, int, int]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe not found on PATH.")
    proc = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,avg_frame_rate,r_frame_rate",
            "-of",
            "json",
            str(video),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        check=True,
    )
    st = (json.loads(proc.stdout).get("streams") or [{}])[0]
    w, h = int(st.get("width") or 1280), int(st.get("height") or 720)
    raw = st.get("avg_frame_rate") or st.get("r_frame_rate") or "30/1"
    try:
        n, d = raw.split("/")
        fps = float(n) / float(d) if float(d) else 30.0
    except Exception:
        fps = 30.0
    return fps, w, h


def main() -> int:
    parser = argparse.ArgumentParser(description="Zoom into a video timestamp range frame-by-frame.")
    parser.add_argument("video", help="Path to local video file (e.g. source.mp4).")
    parser.add_argument("--start", required=True, help="Start time (seconds or MM:SS or MM:SS.sss).")
    parser.add_argument("--end", required=True, help="End time (seconds or MM:SS or MM:SS.sss).")
    parser.add_argument("--fps", type=float, default=6.0, help="Frames per second to extract (ignored if --every-frame).")
    parser.add_argument("--every-frame", action="store_true", help="Extract every native video frame in the range.")
    parser.add_argument("--max-frames", type=int, default=60, help="Safety cap on extracted frames (default: 60).")
    parser.add_argument("--output", "-o", default=None, help="Output folder (default: <video_dir>/zoom_<start>_<end>).")
    parser.add_argument("--cols", type=int, default=None, help="Columns per contact sheet.")
    parser.add_argument("--rows", type=int, default=None, help="Rows per contact sheet.")
    args = parser.parse_args()

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        print("ERROR: ffmpeg not found on PATH.", file=sys.stderr)
        return 1

    video = Path(args.video).resolve()
    if not video.exists():
        print(f"ERROR: Video not found: {video}", file=sys.stderr)
        return 1

    t0 = max(0.0, parse_ts(args.start))
    t1 = parse_ts(args.end)
    if t1 <= t0:
        print("ERROR: --end must be greater than --start.", file=sys.stderr)
        return 1
    dur = t1 - t0

    native_fps, w, h = probe_fps_dims(video)
    is_vertical = h >= w
    eff_fps = native_fps if args.every_frame else max(0.1, min(args.fps, native_fps))
    est_frames = max(1, int(math.ceil(dur * eff_fps)))
    if est_frames > args.max_frames:
        print(f"Note: Range produces ~{est_frames} frames; capping to {args.max_frames} frames.")

    tag = f"zoom_{re.sub(r'[^0-9]+', '_', fmt_ms(t0))}_to_{re.sub(r'[^0-9]+', '_', fmt_ms(t1))}"
    out_dir = Path(args.output).resolve() if args.output else (video.parent / tag)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    vf_parts = []
    if not args.every_frame:
        vf_parts.append(f"fps={eff_fps:.4f}")
    vf_parts.append("scale='if(gte(iw,ih),min(960,iw),-2)':'if(gte(iw,ih),-2,min(960,ih))'")

    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{t0:.3f}",
        "-to",
        f"{t1:.3f}",
        "-i",
        str(video),
        "-vf",
        ",".join(vf_parts),
        "-frames:v",
        str(args.max_frames),
        "-q:v",
        "2",
        "-y",
        str(out_dir / "z_%04d.jpg"),
    ]
    subprocess.run(cmd, check=True)

    frame_files = sorted(out_dir.glob("z_*.jpg"))
    if not frame_files:
        print("ERROR: No frames were extracted in that range.", file=sys.stderr)
        return 1

    records = []
    for idx, fp in enumerate(frame_files):
        ts = t0 + (idx / eff_fps)
        records.append({"frame": idx + 1, "time_sec": round(ts, 3), "time_str": fmt_ms(ts), "file": fp.name})

    (out_dir / "zoom_index.json").write_text(
        json.dumps(
            {
                "video": str(video),
                "start_sec": round(t0, 3),
                "end_sec": round(t1, 3),
                "every_frame": args.every_frame,
                "effective_fps": round(eff_fps, 3),
                "native_fps": round(native_fps, 3),
                "frames": records,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    if not HAS_PIL:
        print(f"DONE (no Pillow sheets): {len(frame_files)} frames extracted to {out_dir}")
        return 0

    cols = args.cols or (5 if is_vertical else 4)
    rows = args.rows or (3 if is_vertical else 4)
    tile_w, tile_h = (280, 498) if is_vertical else (400, 225)
    per_sheet = cols * rows
    pad = 12
    bar_h = 30
    hdr_h = 54

    font_title = load_font(19)
    font_sub = load_font(13)
    font_lbl = load_font(13)

    total_sheets = math.ceil(len(records) / per_sheet)
    sheet_paths = []
    for s_idx in range(total_sheets):
        chunk = records[s_idx * per_sheet : (s_idx + 1) * per_sheet]
        actual_rows = math.ceil(len(chunk) / cols)
        cw = pad + cols * (tile_w + pad)
        ch = hdr_h + pad + actual_rows * (tile_h + bar_h + pad)
        canvas = Image.new("RGB", (cw, ch), (16, 18, 22))
        draw = ImageDraw.Draw(canvas)

        draw.rectangle([0, 0, cw, hdr_h], fill=(22, 25, 32))
        mode = f"EVERY NATIVE FRAME ({native_fps:.2f} fps)" if args.every_frame else f"{eff_fps:.2f} fps ZOOM"
        draw.text((pad, 8), f"MICRO-FRAME ZOOM  |  {fmt_ms(t0)} -> {fmt_ms(t1)}  |  {mode}", fill=(244, 246, 250), font=font_title)
        draw.text((pad, 32), f"Sheet {s_idx + 1}/{total_sheets}  |  Frames Z{chunk[0]['frame']:02d}-Z{chunk[-1]['frame']:02d}  |  {video.name}", fill=(165, 175, 192), font=font_sub)

        for pos, rec in enumerate(chunk):
            r, c = pos // cols, pos % cols
            x0 = pad + c * (tile_w + pad)
            y0 = hdr_h + pad + r * (tile_h + bar_h + pad)
            draw.rectangle([x0, y0, x0 + tile_w, y0 + bar_h], fill=(32, 36, 44))
            draw.rectangle([x0, y0, x0 + 5, y0 + bar_h], fill=(240, 145, 30))
            draw.text((x0 + 11, y0 + 7), f"Z{rec['frame']:02d}  {rec['time_str']}", fill=(244, 246, 250), font=font_lbl)
            with Image.open(out_dir / rec["file"]) as im:
                fitted = ImageOps.contain(im.convert("RGB"), (tile_w, tile_h))
                canvas.paste(fitted, (x0 + (tile_w - fitted.width) // 2, y0 + bar_h + (tile_h - fitted.height) // 2))

        sp = out_dir / f"sheet_zoom_{s_idx + 1:02d}.jpg"
        canvas.save(sp, quality=90, optimize=True)
        sheet_paths.append(sp)

    print(f"DONE: {len(frame_files)} frames extracted ({mode if total_sheets else eff_fps}) -> {len(sheet_paths)} zoom sheet(s) in {out_dir}")
    for sp in sheet_paths:
        print(f"  {sp}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
