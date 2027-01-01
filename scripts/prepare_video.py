#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "yt-dlp>=2025.1.15",
#   "pillow>=10.0.0",
# ]
# ///
"""
Prepare any YouTube video, YouTube Short, or local video file for
frame-by-frame multimodal analysis by AI coding agents (Claude Code, Codex,
Antigravity).

Produces a compact, high-signal analysis bundle:
  - metadata.json       Video info, dimensions, engagement ratios
  - transcript.json     Clean timestamped transcript segments
  - transcript.txt      Readable timestamped transcript
  - pacing.json         Scene cuts, ASL, CPM, silence gaps, LUFS/peak, frame map
  - frames/f*.jpg       Individual sampled full-res frames for close-up checks
  - sheets/sheet_*.jpg  Labeled timestamped contact sheets (hook -> end)
  - sheets/hook_loop_strip.jpg  (Shorts) Side-by-side End -> Start loop check
  - timeline.md         Pre-aligned multimodal beat sheet for the AI agent
"""

from __future__ import annotations

import argparse
import concurrent.futures
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

# Ensure UTF-8 stdout/stderr on Windows terminals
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

REASON_PRIORITY = {
    "first": 5,
    "hook": 4,
    "outro": 3,
    "cut": 2,
    "beat": 1,
}

REASON_COLORS = {
    "first": (225, 45, 95),     # Magenta/red: Frame 0 / scroll-stop
    "hook": (240, 145, 30),     # Amber: Hook zone
    "cut": (45, 165, 225),      # Cyan: Hard scene cut
    "beat": (110, 120, 138),    # Slate: Periodic heartbeat
    "outro": (40, 185, 120),    # Emerald: Ending / CTA / loop
}

FONT_CANDIDATES_BOLD = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\calibrib.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]

FONT_CANDIDATES_REG = [
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/Library/Fonts/Arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


@dataclass
class FrameSpec:
    index: int
    time_sec: float
    time_str: str
    reason: str
    scene_score: float | None = None
    frame_file: str = ""
    sheet_file: str = ""
    cell_pos: str = ""


@dataclass
class TranscriptSeg:
    start: float
    end: float
    text: str


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def is_url(target: str) -> bool:
    return target.startswith("http://") or target.startswith("https://")


def is_shorts_url(url: str) -> bool:
    return "/shorts/" in url.lower()


def extract_slug(target: str) -> str:
    if is_url(target):
        parsed = urlparse(target)
        if "/shorts/" in parsed.path:
            vid = parsed.path.split("/shorts/")[1].split("/")[0]
            return sanitize_name(vid)
        if parsed.netloc.endswith("youtu.be"):
            vid = parsed.path.strip("/").split("/")[0]
            return sanitize_name(vid)
        qs = parse_qs(parsed.query)
        if "v" in qs and qs["v"]:
            return sanitize_name(qs["v"][0])
        return sanitize_name(Path(parsed.path).stem or "youtube_video")
    return sanitize_name(Path(target).stem)


def sanitize_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name.strip()).strip("_.-")
    return cleaned[:64] or "video"


def fmt_time(sec: float, with_ms: bool = True) -> str:
    sec = max(0.0, sec)
    hours = int(sec // 3600)
    mins = int((sec % 3600) // 60)
    rem = sec % 60
    if hours > 0:
        return f"{hours:02d}:{mins:02d}:{rem:05.2f}" if with_ms else f"{hours:02d}:{mins:02d}:{int(rem):02d}"
    return f"{mins:02d}:{rem:05.2f}" if with_ms else f"{mins:02d}:{int(rem):02d}"


def fmt_fname_time(sec: float) -> str:
    mins = int(sec // 60)
    s = int(sec % 60)
    cs = int(round((sec - math.floor(sec)) * 100))
    if cs == 100:
        s += 1
        cs = 0
    return f"{mins:02d}m{s:02d}s{cs:02d}"


def require_binary(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise RuntimeError(
            f"Required binary '{name}' not found on PATH. Install FFmpeg "
            "(Windows: `winget install Gyan.FFmpeg`, macOS: `brew install ffmpeg`, "
            "Linux: `sudo apt install ffmpeg`)."
        )
    return path


def run_cmd(cmd: list[str], capture: bool = True, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def load_font(size: int, bold: bool = True) -> Any:
    if not HAS_PIL:
        return None
    candidates = FONT_CANDIDATES_BOLD if bold else FONT_CANDIDATES_REG
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Ingest: Download YouTube or copy/reference local video
# ---------------------------------------------------------------------------


def download_youtube(
    url: str,
    out_dir: Path,
    max_height: int,
    cookies_from_browser: str | None,
) -> tuple[Path, dict[str, Any], list[Path]]:
    """Download video, metadata JSON, and subtitles using yt-dlp API or CLI."""
    out_dir.mkdir(parents=True, exist_ok=True)
    video_template = str(out_dir / "source.%(ext)s")
    sub_dir = out_dir / "subs"
    sub_dir.mkdir(parents=True, exist_ok=True)
    sub_template = str(sub_dir / "sub.%(ext)s")

    fmt_selector = (
        f"bestvideo[height<={max_height}][vcodec^=avc1]+bestaudio[acodec^=mp4a]/"
        f"bestvideo[height<={max_height}][ext=mp4]+bestaudio[ext=m4a]/"
        f"bestvideo[height<={max_height}]+bestaudio/"
        f"best[height<={max_height}]/best"
    )

    try:
        import yt_dlp  # type: ignore

        ydl_opts: dict[str, Any] = {
            "format": fmt_selector,
            "merge_output_format": "mp4",
            "outtmpl": {
                "default": video_template,
                "subtitle": sub_template,
            },
            "writesubtitles": True,
            "writeautomaticsub": True,
            "subtitleslangs": ["en", "en-US", "en-GB", "en-orig", "en.*", "hi"],
            "subtitlesformat": "json3/vtt/best",
            "noplaylist": True,
            "quiet": True,
            "no_warnings": True,
            "ignoreerrors": False,
        }
        if cookies_from_browser:
            ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)

        print(f"[1/6] Fetching metadata & downloading video (<= {max_height}p)...")
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                raise RuntimeError("yt-dlp returned empty video info.")
    except ImportError:
        yt_bin = shutil.which("yt-dlp")
        if not yt_bin:
            raise RuntimeError(
                "Neither Python package `yt_dlp` nor CLI `yt-dlp` is available. "
                "Run this script with `uv run prepare_video.py ...` or install `yt-dlp`."
            )
        print(f"[1/6] Fetching metadata & downloading via yt-dlp CLI (<= {max_height}p)...")
        meta_cmd = [yt_bin, "--no-playlist", "--dump-json", url]
        if cookies_from_browser:
            meta_cmd.extend(["--cookies-from-browser", cookies_from_browser])
        meta_proc = run_cmd(meta_cmd, check=True)
        info = json.loads(meta_proc.stdout)

        dl_cmd = [
            yt_bin,
            "--no-playlist",
            "-f",
            fmt_selector,
            "--merge-output-format",
            "mp4",
            "--write-subs",
            "--write-auto-subs",
            "--sub-langs",
            "en,en-US,en-GB,en-orig,en.*",
            "--sub-format",
            "json3/vtt/best",
            "-o",
            video_template,
            "-o",
            f"subtitle:{sub_template}",
            url,
        ]
        if cookies_from_browser:
            dl_cmd.extend(["--cookies-from-browser", cookies_from_browser])
        run_cmd(dl_cmd, capture=False, check=True)

    # Locate downloaded video
    video_path = out_dir / "source.mp4"
    if not video_path.exists():
        matches = sorted(
            p for p in out_dir.glob("source.*")
            if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov", ".m4v"}
        )
        if not matches:
            raise RuntimeError(f"Video download finished but no source video found in {out_dir}")
        video_path = matches[0]

    # Collect subtitle files (prefer json3 over vtt, manual over auto)
    sub_files = sorted(
        p for p in sub_dir.glob("*") if p.suffix.lower() in {".json3", ".vtt", ".srt"}
    )
    if not sub_files:
        # Also check out_dir root in case older yt-dlp ignored subtitle outtmpl
        sub_files = sorted(
            p for p in out_dir.glob("source.*") if p.suffix.lower() in {".json3", ".vtt", ".srt"}
        )

    # Extract concise clean metadata
    views = info.get("view_count")
    likes = info.get("like_count")
    comments = info.get("comment_count")
    yt_meta = {
        "source_type": "youtube",
        "url": url,
        "id": info.get("id"),
        "title": info.get("title"),
        "channel": info.get("channel") or info.get("uploader"),
        "channel_id": info.get("channel_id"),
        "channel_followers": info.get("channel_follower_count"),
        "upload_date": info.get("upload_date"),
        "duration_meta_sec": info.get("duration"),
        "view_count": views,
        "like_count": likes,
        "comment_count": comments,
        "like_rate_pct": round((likes / views) * 100, 3) if views and likes is not None else None,
        "comment_rate_pct": round((comments / views) * 100, 3) if views and comments is not None else None,
        "categories": info.get("categories") or [],
        "tags": (info.get("tags") or [])[:25],
        "description": (info.get("description") or "")[:1500],
        "chapters": info.get("chapters") or [],
        "language": info.get("language"),
        "is_short_url": is_shorts_url(url),
    }
    return video_path, yt_meta, sub_files


# ---------------------------------------------------------------------------
# Transcript parsing (json3, vtt, optional Whisper)
# ---------------------------------------------------------------------------


def parse_json3_subtitles(path: Path) -> list[TranscriptSeg]:
    data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    events = data.get("events") or []
    segments: list[TranscriptSeg] = []
    for ev in events:
        segs = ev.get("segs")
        if not segs:
            continue
        text = "".join(s.get("utf8", "") for s in segs)
        text = re.sub(r"\s+", " ", html.unescape(text)).strip()
        if not text or text == "\n":
            continue
        start = float(ev.get("tStartMs", 0)) / 1000.0
        dur = float(ev.get("dDurationMs", 0)) / 1000.0
        end = start + max(dur, 0.25)
        if segments and text == segments[-1].text:
            continue
        segments.append(TranscriptSeg(start=round(start, 2), end=round(end, 2), text=text))
    return merge_short_segments(segments)


def _vtt_ts_to_sec(ts: str) -> float:
    ts = ts.strip().replace(",", ".")
    parts = ts.split(":")
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    return float(parts[0])


def parse_vtt_or_srt(path: Path) -> list[TranscriptSeg]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"\r?\n\r?\n+", raw)
    segments: list[TranscriptSeg] = []
    last_lines: list[str] = []

    for block in blocks:
        lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
        if not lines:
            continue
        if lines[0].startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        ts_idx = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if ts_idx is None:
            continue
        ts_line = lines[ts_idx]
        m = re.match(r"(\d[\d:.,]+)\s*-->\s*(\d[\d:.,]+)", ts_line)
        if not m:
            continue
        start = _vtt_ts_to_sec(m.group(1))
        end = _vtt_ts_to_sec(m.group(2))
        if end - start < 0.05:
            continue

        text_lines = []
        for ln in lines[ts_idx + 1 :]:
            cleaned = re.sub(r"<[^>]+>", "", ln)
            cleaned = re.sub(r"\s+", " ", html.unescape(cleaned)).strip()
            if cleaned:
                text_lines.append(cleaned)
        if not text_lines:
            continue

        # Deduplicate YouTube rolling auto-captions
        new_lines = [ln for ln in text_lines if ln not in last_lines]
        last_lines = text_lines
        if not new_lines:
            continue
        text = " ".join(new_lines).strip()
        if segments and text == segments[-1].text:
            continue
        segments.append(TranscriptSeg(start=round(start, 2), end=round(end, 2), text=text))

    return merge_short_segments(segments)


def merge_short_segments(segments: list[TranscriptSeg]) -> list[TranscriptSeg]:
    """Merge tiny consecutive caption fragments (<1.4s) into readable beats."""
    if not segments:
        return []
    merged: list[TranscriptSeg] = [segments[0]]
    for seg in segments[1:]:
        prev = merged[-1]
        gap = seg.start - prev.end
        prev_len = len(prev.text.split())
        if gap <= 0.45 and (prev.end - prev.start < 2.2) and prev_len < 12 and not prev.text.endswith((".", "?", "!")):
            # Avoid duplicating overlapping suffix/prefix
            if seg.text.startswith(prev.text):
                prev.text = seg.text
            else:
                prev.text = f"{prev.text} {seg.text}".strip()
            prev.end = max(prev.end, seg.end)
        else:
            merged.append(seg)
    return merged


def run_whisper_fallback(video_path: Path, model_name: str) -> tuple[list[TranscriptSeg], str]:
    """Optional local transcription via faster-whisper or openai-whisper."""
    try:
        from faster_whisper import WhisperModel  # type: ignore

        print(f"    Running faster-whisper ({model_name})...")
        model = WhisperModel(model_name, device="auto", compute_type="int8")
        segs_iter, info = model.transcribe(str(video_path), vad_filter=True)
        segs = [
            TranscriptSeg(start=round(s.start, 2), end=round(s.end, 2), text=s.text.strip())
            for s in segs_iter
            if s.text.strip()
        ]
        return segs, f"faster-whisper:{model_name} (lang={info.language})"
    except ImportError:
        pass

    try:
        import whisper  # type: ignore

        print(f"    Running openai-whisper ({model_name})...")
        model = whisper.load_model(model_name)
        res = model.transcribe(str(video_path))
        segs = [
            TranscriptSeg(start=round(float(s["start"]), 2), end=round(float(s["end"]), 2), text=s["text"].strip())
            for s in (res.get("segments") or [])
            if s.get("text", "").strip()
        ]
        return segs, f"openai-whisper:{model_name}"
    except ImportError:
        return [], "missing (install faster-whisper or openai-whisper to enable --whisper)"


def pick_best_subtitle(sub_files: list[Path]) -> Path | None:
    if not sub_files:
        return None

    def score(p: Path) -> tuple[int, int, int]:
        name = p.name.lower()
        ext_score = {".json3": 3, ".vtt": 2, ".srt": 1}.get(p.suffix.lower(), 0)
        en_score = 3 if (".en." in name or ".en-orig." in name or ".en-us." in name or ".en-gb." in name) else (2 if ".en" in name else 1)
        size_score = 1 if p.stat().st_size > 100 else 0
        return (size_score, en_score, ext_score)

    return max(sub_files, key=score)


def load_transcript(
    sub_files: list[Path],
    video_path: Path,
    use_whisper: bool,
    whisper_model: str,
) -> tuple[list[TranscriptSeg], str]:
    best = pick_best_subtitle(sub_files)
    if best is not None:
        try:
            segs = parse_json3_subtitles(best) if best.suffix.lower() == ".json3" else parse_vtt_or_srt(best)
            if segs:
                return segs, f"youtube_captions:{best.name}"
        except Exception as exc:
            print(f"    Warning: failed parsing {best.name}: {exc}")

    if use_whisper:
        return run_whisper_fallback(video_path, whisper_model)

    return [], "unavailable (pass --whisper for local transcription if video has speech)"


# ---------------------------------------------------------------------------
# FFprobe / FFmpeg objective metrics
# ---------------------------------------------------------------------------


def probe_video(video_path: Path) -> dict[str, Any]:
    ffprobe = require_binary("ffprobe")
    proc = run_cmd(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,sample_rate,channels",
            "-of",
            "json",
            str(video_path),
        ]
    )
    data = json.loads(proc.stdout)
    streams = data.get("streams") or []
    vstream = next((s for s in streams if s.get("codec_type") == "video"), {})
    astream = next((s for s in streams if s.get("codec_type") == "audio"), None)

    fps_raw = vstream.get("avg_frame_rate") or vstream.get("r_frame_rate") or "30/1"
    try:
        num, den = fps_raw.split("/")
        fps = float(num) / float(den) if float(den) else 30.0
    except Exception:
        fps = 30.0

    width = int(vstream.get("width") or 0)
    height = int(vstream.get("height") or 0)
    duration = float((data.get("format") or {}).get("duration") or 0.0)
    if width and height:
        gcd = math.gcd(width, height)
        aspect_ratio = f"{width // gcd}:{height // gcd}"
        # Normalize common ratios cleanly
        ratio = width / height
        if 0.54 <= ratio <= 0.59:
            aspect_ratio = "9:16"
        elif 1.74 <= ratio <= 1.82:
            aspect_ratio = "16:9"
        elif 0.96 <= ratio <= 1.04:
            aspect_ratio = "1:1"
        elif 0.78 <= ratio <= 0.82:
            aspect_ratio = "4:5"
    else:
        aspect_ratio = "unknown"

    return {
        "width": width,
        "height": height,
        "aspect_ratio": aspect_ratio,
        "is_vertical": height >= width if (width and height) else False,
        "fps": round(fps, 3),
        "duration_sec": round(duration, 3),
        "video_codec": vstream.get("codec_name"),
        "has_audio": astream is not None,
        "audio_codec": astream.get("codec_name") if astream else None,
        "audio_sample_rate": int(astream.get("sample_rate")) if (astream and astream.get("sample_rate")) else None,
        "size_mb": round(int((data.get("format") or {}).get("size") or 0) / (1024 * 1024), 2),
        "bitrate_kbps": round(int((data.get("format") or {}).get("bit_rate") or 0) / 1000, 0),
    }


def detect_scene_cuts(video_path: Path, threshold: float) -> list[dict[str, float]]:
    """Use FFmpeg scene score filter to find hard cuts and B-roll swaps."""
    ffmpeg = require_binary("ffmpeg")
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-i",
        str(video_path),
        "-vf",
        f"select='gt(scene,{threshold})',metadata=print:file=-",
        "-an",
        "-f",
        "null",
        "-",
    ]
    proc = run_cmd(cmd, check=False)
    output = (proc.stdout or "") + "\n" + (proc.stderr or "")
    cuts: list[dict[str, float]] = []
    cur_t: float | None = None
    for line in output.splitlines():
        mt = re.search(r"pts_time:([0-9.]+)", line)
        if mt:
            cur_t = float(mt.group(1))
            continue
        ms = re.search(r"lavfi\.scene_score=([0-9.]+)", line)
        if ms and cur_t is not None:
            score = float(ms.group(1))
            if cur_t >= 0.15:
                if not cuts or (cur_t - cuts[-1]["time_sec"]) >= 0.22:
                    cuts.append({"time_sec": round(cur_t, 3), "score": round(score, 3)})
                elif score > cuts[-1]["score"]:
                    cuts[-1] = {"time_sec": round(cur_t, 3), "score": round(score, 3)}
            cur_t = None
    return cuts


def detect_silences(video_path: Path, noise_db: float = -32.0, min_dur: float = 0.45) -> list[dict[str, float]]:
    ffmpeg = require_binary("ffmpeg")
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-i",
        str(video_path),
        "-af",
        f"silencedetect=noise={noise_db}dB:d={min_dur}",
        "-vn",
        "-f",
        "null",
        "-",
    ]
    proc = run_cmd(cmd, check=False)
    silences: list[dict[str, float]] = []
    pending_start: float | None = None
    for line in (proc.stderr or "").splitlines():
        ms = re.search(r"silence_start:\s*([0-9.]+)", line)
        if ms:
            pending_start = float(ms.group(1))
            continue
        me = re.search(r"silence_end:\s*([0-9.]+)\s*\|\s*silence_duration:\s*([0-9.]+)", line)
        if me and pending_start is not None:
            end_t = float(me.group(1))
            dur = float(me.group(2))
            silences.append(
                {
                    "start_sec": round(pending_start, 2),
                    "end_sec": round(end_t, 2),
                    "duration_sec": round(dur, 2),
                }
            )
            pending_start = None
    return silences


def measure_loudness(video_path: Path) -> dict[str, float | None]:
    ffmpeg = require_binary("ffmpeg")
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-i",
        str(video_path),
        "-af",
        "ebur128=peak=true",
        "-vn",
        "-f",
        "null",
        "-",
    ]
    proc = run_cmd(cmd, check=False)
    text = proc.stderr or ""
    lufs = None
    lra = None
    peak = None

    m_i = re.findall(r"Integrated loudness:\s*\r?\n\s*I:\s*(-?[0-9.]+)\s*LUFS", text)
    if m_i:
        lufs = float(m_i[-1])
    m_lra = re.findall(r"LRA:\s*(-?[0-9.]+)\s*LU", text)
    if m_lra:
        lra = float(m_lra[-1])
    m_pk = re.findall(r"True peak:\s*\r?\n\s*Peak:\s*(-?[0-9.]+)\s*dBFS", text)
    if m_pk:
        peak = float(m_pk[-1])

    return {
        "integrated_lufs": round(lufs, 1) if lufs is not None else None,
        "loudness_range_lu": round(lra, 1) if lra is not None else None,
        "true_peak_dbtp": round(peak, 1) if peak is not None else None,
    }


def compute_wpm(segments: list[TranscriptSeg], start_sec: float, end_sec: float) -> float | None:
    dur = max(0.0, end_sec - start_sec)
    if not segments or dur < 1.0:
        return None
    words = 0
    for seg in segments:
        if seg.end < start_sec or seg.start > end_sec:
            continue
        seg_dur = max(0.1, seg.end - seg.start)
        overlap = max(0.0, min(seg.end, end_sec) - max(seg.start, start_sec))
        frac = min(1.0, overlap / seg_dur)
        words += len(seg.text.split()) * frac
    return round((words / dur) * 60.0, 1)


# ---------------------------------------------------------------------------
# Adaptive Frame Sampling Plan
# ---------------------------------------------------------------------------


def build_frame_plan(
    duration: float,
    cuts: list[dict[str, float]],
    is_short: bool,
    hook_seconds: float,
    hook_fps: float,
    outro_seconds: float,
    max_frames: int,
) -> list[FrameSpec]:
    candidates: list[tuple[float, str, float | None]] = []
    safe_end = max(0.05, duration - 0.15)
    hook_end = min(safe_end, hook_seconds)
    outro_start = max(hook_end, safe_end - outro_seconds)

    # 1. Cold scroll-stop Frame 0
    candidates.append((min(0.05, safe_end), "first", None))

    # 2. Dense Hook window
    if hook_fps > 0:
        step = 1.0 / hook_fps
        t = step
        while t <= hook_end + 1e-6:
            candidates.append((round(min(t, safe_end), 3), "hook", None))
            t += step

    # 3. Outro window + final readable frame (loop check for Shorts)
    outro_step = 1.0 if is_short else max(2.5, outro_seconds / 5.0)
    t = outro_start
    while t < safe_end - 0.3:
        candidates.append((round(t, 3), "outro", None))
        t += outro_step
    candidates.append((round(safe_end, 3), "outro", None))

    # 4. Scene cuts (sample +0.08s past cut for clean post-cut shot)
    for c in cuts:
        ct = min(safe_end, c["time_sec"] + 0.08)
        candidates.append((round(ct, 3), "cut", c["score"]))

    # Sort & deduplicate close timestamps keeping highest priority
    min_gap_hook = 0.25 if is_short else 0.5
    min_gap_body = 0.35 if is_short else 0.9

    def dedup(items: list[tuple[float, str, float | None]]) -> list[tuple[float, str, float | None]]:
        # Sort by priority desc first so key frames win slots
        by_prio = sorted(items, key=lambda x: (-REASON_PRIORITY.get(x[1], 0), -(x[2] or 0.0), x[0]))
        kept: list[tuple[float, str, float | None]] = []
        for cand in by_prio:
            ct, reason, score = cand
            gap = min_gap_hook if ct <= hook_end else min_gap_body
            if all(abs(ct - kt) >= gap for kt, _, _ in kept):
                kept.append(cand)
        return sorted(kept, key=lambda x: x[0])

    selected = dedup(candidates)

    # 5. Trim if exceeding max_frames (always keep first, hook anchor, outro end; trim lowest-score cuts)
    if len(selected) > max_frames:
        must_keep = [x for x in selected if x[1] in {"first", "hook", "outro"}]
        cuts_only = [x for x in selected if x[1] == "cut"]
        if len(must_keep) > max_frames:
            # Uniformly keep hook/outro anchors while retaining first & last
            first = [must_keep[0]]
            last = [must_keep[-1]]
            mid = must_keep[1:-1]
            slots = max(0, max_frames - 2)
            step = len(mid) / max(1, slots)
            sampled_mid = [mid[int(i * step)] for i in range(min(slots, len(mid)))]
            selected = sorted(first + sampled_mid + last, key=lambda x: x[0])
        else:
            remaining = max_frames - len(must_keep)
            # Keep strongest cuts evenly spread
            cuts_by_score = sorted(cuts_only, key=lambda x: -(x[2] or 0.0))[:remaining]
            selected = sorted(must_keep + cuts_by_score, key=lambda x: x[0])

    # 6. Heartbeat fill if long gaps remain (e.g. single-take talking head)
    remaining_budget = max(0, max_frames - len(selected))
    max_allowed_gap = (2.8 if is_short else 12.0) if duration <= 600 else max(15.0, duration / 40.0)
    if remaining_budget > 0 and len(selected) >= 2:
        beats: list[tuple[float, str, float | None]] = []
        gaps = []
        for a, b in zip(selected, selected[1:]):
            g = b[0] - a[0]
            if g > max_allowed_gap:
                gaps.append((g, a[0], b[0]))
        gaps.sort(reverse=True)
        for g, t0, t1 in gaps:
            if remaining_budget <= 0:
                break
            n_insert = min(remaining_budget, max(1, int(g // max_allowed_gap)))
            for k in range(1, n_insert + 1):
                bt = round(t0 + (g * k) / (n_insert + 1), 3)
                beats.append((bt, "beat", None))
                remaining_budget -= 1
                if remaining_budget <= 0:
                    break
        selected = sorted(selected + beats, key=lambda x: x[0])

    specs: list[FrameSpec] = []
    for idx, (t, reason, score) in enumerate(selected, start=1):
        specs.append(
            FrameSpec(
                index=idx,
                time_sec=round(t, 3),
                time_str=fmt_time(t, with_ms=True),
                reason=reason,
                scene_score=score,
            )
        )
    return specs


# ---------------------------------------------------------------------------
# Frame Extraction & Contact Sheet Rendering
# ---------------------------------------------------------------------------


def extract_single_frame(
    ffmpeg: str,
    video_path: Path,
    spec: FrameSpec,
    frames_dir: Path,
    max_dim: int = 960,
) -> None:
    fname = f"f{spec.index:03d}_{fmt_fname_time(spec.time_sec)}_{spec.reason}.jpg"
    out_path = frames_dir / fname
    spec.frame_file = f"frames/{fname}"
    vf = f"scale='if(gte(iw,ih),min({max_dim},iw),-2)':'if(gte(iw,ih),-2,min({max_dim},ih))'"
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{spec.time_sec:.3f}",
        "-i",
        str(video_path),
        "-frames:v",
        "1",
        "-vf",
        vf,
        "-q:v",
        "3",
        "-y",
        str(out_path),
    ]
    run_cmd(cmd, check=False)
    if not out_path.exists() and spec.time_sec > 0.2:
        # Retry slightly earlier near EOF
        retry_t = max(0.0, spec.time_sec - 0.3)
        cmd[cmd.index("-ss") + 1] = f"{retry_t:.3f}"
        run_cmd(cmd, check=False)


def extract_all_frames(video_path: Path, specs: list[FrameSpec], frames_dir: Path) -> None:
    ffmpeg = require_binary("ffmpeg")
    frames_dir.mkdir(parents=True, exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(extract_single_frame, ffmpeg, video_path, s, frames_dir) for s in specs]
        for fut in futures:
            fut.result()


def render_contact_sheets(
    specs: list[FrameSpec],
    out_dir: Path,
    sheets_dir: Path,
    title: str,
    is_short: bool,
    aspect_ratio: str,
    cols_override: int | None,
    rows_override: int | None,
) -> list[dict[str, Any]]:
    if not HAS_PIL:
        print("    Warning: Pillow not installed; skipping contact sheets (raw frames saved in frames/).")
        return []

    sheets_dir.mkdir(parents=True, exist_ok=True)

    # Choose crisp layout based on orientation
    if is_short:
        cols = cols_override or 5
        rows = rows_override or 2
        tile_w, tile_h = 300, 533
    else:
        cols = cols_override or 4
        rows = rows_override or 3
        tile_w, tile_h = 420, 236

    per_sheet = cols * rows
    pad = 14
    tile_bar_h = 32
    sheet_hdr_h = 56
    bg = (16, 18, 22)
    card_bg = (26, 29, 36)

    font_title = load_font(20, bold=True)
    font_sub = load_font(14, bold=False)
    font_badge = load_font(13, bold=True)
    font_ts = load_font(14, bold=True)

    total_sheets = max(1, math.ceil(len(specs) / per_sheet))
    sheet_meta: list[dict[str, Any]] = []

    for s_idx in range(total_sheets):
        chunk = specs[s_idx * per_sheet : (s_idx + 1) * per_sheet]
        if not chunk:
            continue
        actual_rows = math.ceil(len(chunk) / cols)
        canvas_w = pad + cols * (tile_w + pad)
        canvas_h = sheet_hdr_h + pad + actual_rows * (tile_h + tile_bar_h + pad)
        canvas = Image.new("RGB", (canvas_w, canvas_h), bg)
        draw = ImageDraw.Draw(canvas)

        # Header bar
        draw.rectangle([0, 0, canvas_w, sheet_hdr_h], fill=(22, 25, 32))
        fmt_tag = f"SHORT {aspect_ratio}" if is_short else f"VIDEO {aspect_ratio}"
        t_range = f"{chunk[0].time_str} - {chunk[-1].time_str}"
        short_title = title if len(title) <= 68 else title[:65] + "..."
        draw.text((pad, 9), f"{short_title}", fill=(242, 245, 250), font=font_title)
        draw.text(
            (pad, 34),
            f"Sheet {s_idx + 1}/{total_sheets}  |  {fmt_tag}  |  Range: {t_range}  |  Frames: #F{chunk[0].index:02d}-#F{chunk[-1].index:02d}",
            fill=(165, 175, 192),
            font=font_sub,
        )

        # Legend pills on right side of header
        legend_items = [("FIRST", "first"), ("HOOK", "hook"), ("CUT", "cut"), ("BEAT", "beat"), ("END", "outro")]
        lx = canvas_w - pad
        for label, key in reversed(legend_items):
            color = REASON_COLORS[key]
            tw = int(draw.textlength(label, font=font_badge)) + 14
            lx -= tw
            draw.rounded_rectangle([lx, 17, lx + tw, 39], radius=5, fill=color)
            draw.text((lx + 7, 21), label, fill=(255, 255, 255), font=font_badge)
            lx -= 8

        sheet_name = f"sheet_{s_idx + 1:02d}.jpg"
        sheet_rel = f"sheets/{sheet_name}"

        for pos, spec in enumerate(chunk):
            r = pos // cols
            c = pos % cols
            x0 = pad + c * (tile_w + pad)
            y0 = sheet_hdr_h + pad + r * (tile_h + tile_bar_h + pad)
            spec.sheet_file = sheet_rel
            spec.cell_pos = f"R{r + 1}C{c + 1}"

            # Card container
            draw.rounded_rectangle([x0, y0, x0 + tile_w, y0 + tile_bar_h + tile_h], radius=6, fill=card_bg)

            # Top label bar
            accent = REASON_COLORS.get(spec.reason, (110, 120, 138))
            badge_text = "END" if spec.reason == "outro" else spec.reason.upper()
            draw.rectangle([x0, y0, x0 + tile_w, y0 + tile_bar_h], fill=(32, 36, 44))
            draw.rectangle([x0, y0, x0 + 6, y0 + tile_bar_h], fill=accent)

            draw.text((x0 + 12, y0 + 7), f"#F{spec.index:02d}  {spec.time_str}", fill=(244, 246, 250), font=font_ts)
            bw = int(draw.textlength(badge_text, font=font_badge)) + 12
            bx = x0 + tile_w - bw - 8
            draw.rounded_rectangle([bx, y0 + 6, bx + bw, y0 + tile_bar_h - 6], radius=4, fill=accent)
            draw.text((bx + 6, y0 + 8), badge_text, fill=(255, 255, 255), font=font_badge)

            # Paste fitted frame
            fp = out_dir / spec.frame_file
            if fp.exists():
                with Image.open(fp) as im:
                    im_rgb = im.convert("RGB")
                    fitted = ImageOps.contain(im_rgb, (tile_w, tile_h))
                    px = x0 + (tile_w - fitted.width) // 2
                    py = y0 + tile_bar_h + (tile_h - fitted.height) // 2
                    canvas.paste(fitted, (px, py))
            else:
                draw.text((x0 + 16, y0 + tile_bar_h + 24), "Frame unavailable", fill=(180, 90, 90), font=font_sub)

        out_sheet = sheets_dir / sheet_name
        canvas.save(out_sheet, quality=88, optimize=True)
        sheet_meta.append(
            {
                "file": sheet_rel,
                "sheet_number": s_idx + 1,
                "total_sheets": total_sheets,
                "time_start": chunk[0].time_str,
                "time_end": chunk[-1].time_str,
                "frame_start": f"#F{chunk[0].index:02d}",
                "frame_end": f"#F{chunk[-1].index:02d}",
                "frame_count": len(chunk),
            }
        )

    return sheet_meta


def render_loop_strip(specs: list[FrameSpec], out_dir: Path, sheets_dir: Path) -> str | None:
    """Create side-by-side [END-1] [END]  ->  [FIRST] [HOOK-2] strip to audit Shorts looping."""
    if not HAS_PIL or len(specs) < 4:
        return None
    picked = [
        ("END-1", specs[-2], (40, 185, 120)),
        ("END", specs[-1], (40, 185, 120)),
        ("START", specs[0], (225, 45, 95)),
        ("HOOK+1", specs[1], (240, 145, 30)),
    ]
    tile_w, tile_h = 320, 568
    pad = 16
    hdr_h = 56
    bar_h = 34
    gap_mid = 48
    w = pad + 4 * tile_w + 3 * pad + gap_mid
    h = hdr_h + pad + bar_h + tile_h + pad

    canvas = Image.new("RGB", (w, h), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    font_title = load_font(20, bold=True)
    font_sub = load_font(14, bold=False)
    font_ts = load_font(15, bold=True)

    draw.rectangle([0, 0, w, hdr_h], fill=(22, 25, 32))
    draw.text((pad, 9), "SHORTS LOOP CONTINUITY CHECK  (Ending  ->  Opening)", fill=(242, 245, 250), font=font_title)
    draw.text((pad, 34), "Compare final framing/expression/text on the left against the cold restart frame on the right.", fill=(165, 175, 192), font=font_sub)

    x = pad
    for i, (label, spec, color) in enumerate(picked):
        if i == 2:
            # Draw loop arrow centered in center gap
            arrow_font = load_font(26, bold=True)
            aw = int(draw.textlength(">>", font=arrow_font))
            ax = x - pad + (pad + gap_mid - aw) // 2
            ay = hdr_h + pad + bar_h + tile_h // 2 - 14
            draw.text((ax, ay), ">>", fill=(240, 180, 50), font=arrow_font)
            x += gap_mid
        y = hdr_h + pad
        draw.rectangle([x, y, x + tile_w, y + bar_h], fill=(32, 36, 44))
        draw.rectangle([x, y, x + 7, y + bar_h], fill=color)
        draw.text((x + 14, y + 8), f"{label}  #F{spec.index:02d}  {spec.time_str}", fill=(244, 246, 250), font=font_ts)
        fp = out_dir / spec.frame_file
        if fp.exists():
            with Image.open(fp) as im:
                fitted = ImageOps.contain(im.convert("RGB"), (tile_w, tile_h))
                canvas.paste(fitted, (x + (tile_w - fitted.width) // 2, y + bar_h + (tile_h - fitted.height) // 2))
        x += tile_w + pad

    out_path = sheets_dir / "hook_loop_strip.jpg"
    canvas.save(out_path, quality=90, optimize=True)
    return "sheets/hook_loop_strip.jpg"


# ---------------------------------------------------------------------------
# Timeline Markdown Builder
# ---------------------------------------------------------------------------


def _transcript_between(segments: list[TranscriptSeg], t0: float, t1: float) -> str:
    hits = [s.text for s in segments if s.end >= t0 and s.start <= t1]
    return " ".join(hits).strip()


def write_timeline_md(
    out_dir: Path,
    meta: dict[str, Any],
    pacing: dict[str, Any],
    specs: list[FrameSpec],
    segments: list[TranscriptSeg],
    sheets: list[dict[str, Any]],
    loop_strip: str | None,
) -> None:
    lines: list[str] = []
    title = meta.get("title") or meta.get("filename") or "Video"
    lines.append(f"# Video Analysis Bundle: {title}")
    lines.append("")
    lines.append("## 1. Quick Stats")
    lines.append(f"- **Format**: `{pacing['format_label']}` (`{meta['width']}x{meta['height']}`, `{meta['aspect_ratio']}`, `{meta['fps']} fps`)")
    lines.append(f"- **Duration**: `{fmt_time(meta['duration_sec'])}` (`{meta['duration_sec']}s`)")
    if meta.get("source_type") == "youtube":
        lines.append(f"- **Channel**: {meta.get('channel') or 'N/A'} | **Uploaded**: {meta.get('upload_date') or 'N/A'}")
        lines.append(
            f"- **Performance**: Views `{meta.get('view_count')}` | Likes `{meta.get('like_count')}` "
            f"(`{meta.get('like_rate_pct')}%`) | Comments `{meta.get('comment_count')}` (`{meta.get('comment_rate_pct')}%`)"
        )
    lines.append(f"- **Transcript Source**: `{pacing['transcript_source']}`")
    lines.append("")
    lines.append("## 2. Pacing & Audio Engineering Metrics")
    lines.append(f"- **Detected Scene Cuts**: `{pacing['cut_count']}` (threshold `{pacing['scene_threshold']}`)")
    lines.append(f"- **Cuts Per Minute (CPM)**: Overall `{pacing['cpm_overall']}` | Hook (`0-{pacing['hook_seconds']}s`) `{pacing['cpm_hook']}`")
    lines.append(f"- **Average Shot Length (ASL)**: `{pacing['asl_sec']}s`")
    lines.append(f"- **Dead-Air / Silence Gaps (`>=0.45s @ -32dB`)**: `{pacing['silence_count']}` gaps totaling `{pacing['silence_total_sec']}s`")
    lines.append(f"- **Speaking Rate (WPM)**: Overall `{pacing['wpm_overall']}` | Hook `{pacing['wpm_hook']}`")
    loud = pacing.get("loudness") or {}
    lines.append(
        f"- **Audio Loudness**: Integrated `{loud.get('integrated_lufs')} LUFS` | "
        f"LRA `{loud.get('loudness_range_lu')} LU` | True Peak `{loud.get('true_peak_dbtp')} dBTP`"
    )
    lines.append("")

    if sheets:
        lines.append("## 3. Contact Sheets to Inspect (Read in Order)")
        lines.append("| Sheet | Time Range | Frames | File |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for sh in sheets:
            lines.append(f"| Sheet {sh['sheet_number']}/{sh['total_sheets']} | `{sh['time_start']} - {sh['time_end']}` | `{sh['frame_start']}-{sh['frame_end']}` | `{sh['file']}` |")
        if loop_strip:
            lines.append(f"| **Loop Check** | `END -> START` | Final 2 -> First 2 | `{loop_strip}` |")
        lines.append("")

    if pacing["silences"]:
        lines.append("## 4. Detected Silence / Dead-Air Gaps")
        for s in pacing["silences"][:20]:
            lines.append(f"- `{fmt_time(s['start_sec'])} - {fmt_time(s['end_sec'])}` (`{s['duration_sec']}s`)")
        if len(pacing["silences"]) > 20:
            lines.append(f"- *(+{len(pacing['silences']) - 20} more in `pacing.json`)*")
        lines.append("")

    lines.append("## 5. Frame-by-Frame Aligned Beat Sheet (Hook -> End)")
    lines.append("| Frame | Time | Tag | Sheet Cell | Raw Frame | Spoken Words in Window | Audio Cue |")
    lines.append("| :--- | :--- | :--- | :--- | :--- | :--- | :--- |")
    for i, spec in enumerate(specs):
        t0 = spec.time_sec
        t1 = specs[i + 1].time_sec if i + 1 < len(specs) else meta["duration_sec"]
        spoken = _transcript_between(segments, t0, max(t0 + 0.4, t1 - 0.05)).replace("|", "\\|")
        if len(spoken) > 160:
            spoken = spoken[:157] + "..."
        cue = ""
        for sil in pacing["silences"]:
            if sil["start_sec"] < t1 - 0.02 and sil["end_sec"] > t0 + 0.02:
                cue = f"SILENCE {sil['duration_sec']}s"
                break
        if spec.scene_score is not None:
            cue = (f"{cue}; " if cue else "") + f"score={spec.scene_score}"
        cell = f"`{spec.sheet_file}` {spec.cell_pos}" if spec.sheet_file else "-"
        tag = f"`{spec.reason.upper()}`"
        lines.append(f"| `#F{spec.index:02d}` | `{spec.time_str}` | {tag} | {cell} | `{spec.frame_file}` | {spoken or '-'} | {cue or '-'} |")

    (out_dir / "timeline.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Main CLI
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Prepare a YouTube video, Short, or local video file for frame-by-frame AI analysis."
    )
    parser.add_argument("target", help="YouTube URL (watch/shorts/youtu.be) or path to local video file.")
    parser.add_argument("--output", "-o", default=None, help="Output directory (default: ./video_analysis/<slug>).")
    parser.add_argument("--mode", choices=["auto", "short", "long"], default="auto", help="Sampling profile.")
    parser.add_argument("--hook-seconds", type=float, default=None, help="Hook window duration in seconds.")
    parser.add_argument("--hook-fps", type=float, default=None, help="Sampling FPS inside the hook window.")
    parser.add_argument("--outro-seconds", type=float, default=None, help="Outro window duration in seconds.")
    parser.add_argument("--max-frames", type=int, default=None, help="Maximum sampled frames.")
    parser.add_argument("--scene-threshold", type=float, default=0.28, help="FFmpeg scene cut threshold (0.05-0.9).")
    parser.add_argument("--max-height", type=int, default=720, help="Max download resolution height (default: 720).")
    parser.add_argument("--sheet-cols", type=int, default=None, help="Override contact sheet column count.")
    parser.add_argument("--sheet-rows", type=int, default=None, help="Override contact sheet row count.")
    parser.add_argument("--whisper", action="store_true", help="Fallback to local Whisper if captions are absent.")
    parser.add_argument("--whisper-model", default="base", help="Whisper model size (default: base).")
    parser.add_argument("--cookies-from-browser", default=None, help="Browser name for yt-dlp cookies.")
    parser.add_argument("--no-download", action="store_true", help="Reuse existing <output>/source.* file.")
    args = parser.parse_args()

    require_binary("ffmpeg")
    require_binary("ffprobe")

    slug = extract_slug(args.target)
    out_dir = Path(args.output).resolve() if args.output else (Path.cwd() / "video_analysis" / slug)
    out_dir.mkdir(parents=True, exist_ok=True)

    sub_files: list[Path] = []
    extra_meta: dict[str, Any] = {}

    if args.no_download:
        matches = sorted(
            p for p in out_dir.glob("source.*")
            if p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov", ".m4v"}
        )
        if not matches:
            print(f"ERROR: --no-download specified, but no source.* video found in {out_dir}", file=sys.stderr)
            return 1
        video_path = matches[0]
        existing_meta = out_dir / "metadata.json"
        if existing_meta.exists():
            extra_meta = json.loads(existing_meta.read_text(encoding="utf-8"))
        sub_dir = out_dir / "subs"
        if sub_dir.exists():
            sub_files = sorted(p for p in sub_dir.glob("*") if p.suffix.lower() in {".json3", ".vtt", ".srt"})
        print(f"[1/6] Reusing existing video: {video_path.name}")
    elif is_url(args.target):
        video_path, extra_meta, sub_files = download_youtube(
            args.target, out_dir, args.max_height, args.cookies_from_browser
        )
    else:
        src_path = Path(args.target).resolve()
        if not src_path.exists():
            print(f"ERROR: Local video file not found: {src_path}", file=sys.stderr)
            return 1
        video_path = out_dir / f"source{src_path.suffix.lower()}"
        if src_path != video_path:
            shutil.copy2(src_path, video_path)
        extra_meta = {
            "source_type": "local",
            "filename": src_path.name,
            "original_path": str(src_path),
            "title": src_path.stem,
        }
        print(f"[1/6] Ingested local video: {src_path.name}")

    # Probe media properties
    print("[2/6] Probing media specs...")
    probe = probe_video(video_path)
    meta = {**extra_meta, **probe, "local_video_path": str(video_path)}

    duration = probe["duration_sec"]
    if duration <= 0:
        print("ERROR: Video duration is 0s or unreadable.", file=sys.stderr)
        return 1

    # Detect Shorts vs Long-Form
    if args.mode == "short":
        is_short = True
    elif args.mode == "long":
        is_short = False
    else:
        is_short = bool(meta.get("is_short_url")) or (probe["is_vertical"] and duration <= 185.0)

    format_label = "SHORT" if is_short else "LONG-FORM"
    hook_seconds = args.hook_seconds if args.hook_seconds is not None else (5.0 if is_short else 15.0)
    hook_fps = args.hook_fps if args.hook_fps is not None else (2.0 if is_short else 1.0)
    outro_seconds = args.outro_seconds if args.outro_seconds is not None else (5.0 if is_short else 15.0)
    max_frames = args.max_frames if args.max_frames is not None else (64 if is_short else 96)

    # Objective audio & cut metrics
    print("[3/6] Detecting scene cuts, silences & loudness...")
    cuts = detect_scene_cuts(video_path, args.scene_threshold)
    silences = detect_silences(video_path) if probe["has_audio"] else []
    loudness = measure_loudness(video_path) if probe["has_audio"] else {"integrated_lufs": None, "loudness_range_lu": None, "true_peak_dbtp": None}

    # Transcript
    print("[4/6] Processing transcript...")
    segments, transcript_source = load_transcript(sub_files, video_path, args.whisper, args.whisper_model)
    (out_dir / "transcript.json").write_text(
        json.dumps([asdict(s) for s in segments], indent=2, ensure_ascii=False), encoding="utf-8"
    )
    txt_lines = [f"[{fmt_time(s.start)} -> {fmt_time(s.end)}] {s.text}" for s in segments]
    (out_dir / "transcript.txt").write_text("\n".join(txt_lines) + ("\n" if txt_lines else ""), encoding="utf-8")

    # Frame sampling plan & extraction
    print(f"[5/6] Sampling & extracting frames ({format_label}, max {max_frames})...")
    specs = build_frame_plan(
        duration=duration,
        cuts=cuts,
        is_short=is_short,
        hook_seconds=hook_seconds,
        hook_fps=hook_fps,
        outro_seconds=outro_seconds,
        max_frames=max_frames,
    )
    frames_dir = out_dir / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    extract_all_frames(video_path, specs, frames_dir)

    # Contact sheets
    print(f"[6/6] Rendering contact sheets ({len(specs)} frames)...")
    sheets_dir = out_dir / "sheets"
    if sheets_dir.exists():
        shutil.rmtree(sheets_dir)
    sheets = render_contact_sheets(
        specs=specs,
        out_dir=out_dir,
        sheets_dir=sheets_dir,
        title=meta.get("title") or slug,
        is_short=is_short,
        aspect_ratio=probe["aspect_ratio"],
        cols_override=args.sheet_cols,
        rows_override=args.sheet_rows,
    )
    loop_strip = render_loop_strip(specs, out_dir, sheets_dir) if is_short else None

    # Pacing stats
    hook_cuts = [c for c in cuts if c["time_sec"] <= hook_seconds]
    cpm_overall = round((len(cuts) / duration) * 60.0, 1) if duration > 0 else 0.0
    cpm_hook = round((len(hook_cuts) / max(0.1, min(duration, hook_seconds))) * 60.0, 1)
    asl_sec = round(duration / (len(cuts) + 1), 2)
    silence_total = round(sum(s["duration_sec"] for s in silences), 2)
    wpm_overall = compute_wpm(segments, 0.0, duration)
    wpm_hook = compute_wpm(segments, 0.0, min(duration, hook_seconds))

    pacing = {
        "format_label": format_label,
        "is_short": is_short,
        "scene_threshold": args.scene_threshold,
        "hook_seconds": hook_seconds,
        "hook_fps": hook_fps,
        "outro_seconds": outro_seconds,
        "cut_count": len(cuts),
        "cpm_overall": cpm_overall,
        "cpm_hook": cpm_hook,
        "asl_sec": asl_sec,
        "silence_count": len(silences),
        "silence_total_sec": silence_total,
        "loudness": loudness,
        "wpm_overall": wpm_overall,
        "wpm_hook": wpm_hook,
        "transcript_source": transcript_source,
        "cuts": cuts,
        "silences": silences,
        "sheets": sheets,
        "loop_strip": loop_strip,
        "frames": [asdict(s) for s in specs],
    }

    (out_dir / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "pacing.json").write_text(json.dumps(pacing, indent=2, ensure_ascii=False), encoding="utf-8")
    write_timeline_md(out_dir, meta, pacing, specs, segments, sheets, loop_strip)

    print("")
    print(f"DONE: Analysis bundle ready at {out_dir}")
    print(f"  Format : {format_label} ({probe['width']}x{probe['height']}, {fmt_time(duration)})")
    print(f"  Frames : {len(specs)} sampled -> {len(sheets)} contact sheet(s)" + (" + hook_loop_strip.jpg" if loop_strip else ""))
    print(f"  Pacing : {len(cuts)} cuts | CPM {cpm_overall} (hook {cpm_hook}) | ASL {asl_sec}s | {len(silences)} silences ({silence_total}s)")
    print(f"  Audio  : {loudness['integrated_lufs']} LUFS | Peak {loudness['true_peak_dbtp']} dBTP | WPM {wpm_overall}")
    print(f"  Start  : Read {out_dir / 'timeline.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
