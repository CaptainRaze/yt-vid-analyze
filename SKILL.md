---
name: youtube-frame-analyzer
description: >-
  Use this skill when the user asks to analyze any YouTube video, YouTube Short,
  or local video file frame by frame — from the opening hook through the ending
  and loop — to explain why the video works (retention, pacing, visuals, audio,
  story, packaging) and give specific, actionable methods to get more views.
  Works across Claude Code, Codex, and Antigravity.
---

# YouTube Frame-by-Frame Analyzer

Analyze any YouTube video, YouTube Short, or local video file **from the opening hook frame to the final frame/loop** using an evidence-backed multimodal pipeline:

1. Ingest video + metadata + transcript + objective pacing/audio metrics (`ffmpeg`/`ffprobe`/`yt-dlp`).
2. Extract **adaptive high-density frames** (dense hook, every scene cut, periodic body beats, dense outro, plus a Shorts end→start loop strip) into **timestamped contact sheets** and full-resolution individual frames.
3. Visually inspect the contact sheets (and zoom true frame-by-frame into the hook or key moments when needed) alongside the aligned transcript and pacing metrics.
4. Deliver a crisp, timestamped report covering **frame-by-frame breakdown**, **why the video is good**, and **concrete methods to get more views**.

## Prerequisites

- `ffmpeg` and `ffprobe` on `PATH`
- `uv` (recommended — auto-installs `yt-dlp` and `Pillow` cleanly via PEP 723 inline metadata) OR Python 3.10+ with `yt-dlp` and `pillow` installed

## Step 1: Prepare the Video Analysis Bundle

Run [prepare_video.py](./scripts/prepare_video.py) with the YouTube URL or local video path. Resolve the script path relative to this `SKILL.md` directory.

```bash
uv run "<skill-dir>/scripts/prepare_video.py" "<youtube_url_or_local_path>" --output "./video_analysis/<slug>"
```

Without `uv` (when `yt-dlp` and `pillow` are already installed in Python):

```bash
python "<skill-dir>/scripts/prepare_video.py" "<youtube_url_or_local_path>" --output "./video_analysis/<slug>"
```

Useful options:

| Flag | Purpose |
| :--- | :--- |
| `--mode auto\|short\|long` | Force Shorts (`9:16` / ≤180s) or long-form sampling profile (default: `auto`) |
| `--hook-seconds FLOAT` | Extend or tighten dense hook window (defaults: `5.0` short, `15.0` long) |
| `--hook-fps FLOAT` | Sampling FPS in the hook (defaults: `2.0` short, `1.0` long) |
| `--max-frames INT` | Cap total extracted frames (defaults: `64` short, `96` long) |
| `--scene-threshold FLOAT` | Cut detection sensitivity, lower = more cuts (default: `0.28`) |
| `--whisper` | Fallback local transcription via `faster-whisper` or `openai-whisper` if YouTube captions are missing |
| `--cookies-from-browser NAME` | Pass browser cookies (e.g. `chrome`, `firefox`, `edge`) for restricted videos |
| `--no-download` | Re-run extraction on an already-downloaded `<output>/source.mp4` |

### Verify Step 1

Check that the output directory contains:
- `timeline.md` — pre-aligned beat sheet (metrics, sheet index, transcript synced to frames)
- `metadata.json` — title, views, likes, comments, engagement ratios, dimensions, duration
- `pacing.json` — scene cuts, ASL, CPM, silence/dead-air gaps, audio loudness (LUFS / true peak)
- `transcript.txt` — clean deduplicated transcript (if captions exist)
- `sheets/sheet_*.jpg` — timestamped contact sheets (plus `sheets/hook_loop_strip.jpg` for Shorts)
- `frames/f*.jpg` — individual full-resolution frames for close inspection

If `prepare_video.py` reports a download or caption error, report it clearly (do not invent unseen video content or unverified metrics). If captions are missing on a video with speech, mention `--whisper` or offer to analyze visuals + audio timing directly.

## Step 2: Read the Timeline & Metrics

Read `<output>/timeline.md` first (and `<output>/metadata.json` / `<output>/pacing.json` if you need exact raw numbers).

Note immediately:
- Format (`SHORT 9:16` vs `LONG 16:9`), duration, resolution, aspect ratio
- Hook cuts per minute (CPM) vs body CPM vs average shot length (ASL)
- Total dead-air / silence gaps > 0.45s and exact timestamps
- Speaking pace (hook WPM vs overall WPM) and audio loudness (integrated LUFS / true peak dBTP)
- Engagement ratios (`like / view`, `comment / view`) when YouTube metadata is present

## Step 3: Visually Inspect Every Contact Sheet (Hook → End)

Use your agent's image-reading tool (`read_file` in Antigravity, `Read` in Claude Code, or image view tool in Codex) to open **every** contact sheet in order:

1. `sheets/sheet_01.jpg` (Hook & Opening)
2. `sheets/sheet_02.jpg` ... through the final sheet (Body, Escalation, Payoff, Outro/CTA)
3. `sheets/hook_loop_strip.jpg` (if present — shows final frames directly flowing into opening frames for Shorts loop quality)

When inspecting, **ground every observation in real frame IDs (`#F01`, `#F02`...) and exact timestamps (`00:00.50`)** visible in the tile headers.

### Drill Down Frame-by-Frame When Needed

For a razor-sharp audit of the hook, a viral transition, tiny on-screen text, a graphic reveal, or the ending loop:
- Open individual frames directly from `frames/f*.jpg` (higher resolution than tiles).
- Or run [extract_range.py](./scripts/extract_range.py) to capture **true frame-by-frame** (or high-FPS) frames of any window:

```bash
uv run "<skill-dir>/scripts/extract_range.py" "<output>/source.mp4" --start 0:00 --end 0:03 --fps 6 --output "<output>/zoom_hook"
```

Pass `--every-frame` instead of `--fps` to dump literally every native video frame in a short window (e.g., 0.5–2.0 seconds) into a zoomed contact sheet. Read the resulting `zoom_*/sheet_zoom_*.jpg` image(s).

## Step 4: Apply the Analysis Framework & Write the Report

Read both reference files before finalizing your analysis:
- [analysis_framework.md](./references/analysis_framework.md) — retention psychology, hook engineering, visual/editing craft, audio engineering, Shorts safe zones & loop mechanics, algorithm metrics
- [report_template.md](./references/report_template.md) — structured final report format

Your final answer MUST deliver:
1. **Executive Snapshot**: metrics, format, pacing verdict, and one-line thesis.
2. **Frame-by-Frame Breakdown (Hook → End)**: chronological beat table pairing exact timestamps/frames with what is seen, what is said, cut/audio events, and retention impact (stay vs swipe/drop-off risk).
3. **Why This Video Is Good**: concrete, evidence-backed strengths tied to specific frames, timestamps, and metrics (no vague praise like "engaging hook").
4. **How to Get More Views**: prioritized, actionable improvements ranked by **Expected View Impact × Ease**, including:
   - Exact timestamped cuts/fixes (dead air, slow shots, caption/framing/safe-zone issues, lighting/contrast, visual clutter)
   - **3 rewritten Hook alternatives** (visual first frame + spoken opening line + on-screen hook text)
   - Retention & re-edit upgrades (pattern interrupts, B-roll cues, payoff timing, seamless Shorts loop or YouTube outro bridge)
   - Packaging upgrades (title/thumbnail concepts for long-form, or first-frame/caption/SEO upgrades for Shorts)
   - A short **Next-Video Test Plan** (what single variable to A/B test next)

## Guardrails

- **Never fabricate observations.** If you could not read an image or a transcript is missing, explicitly state what was missing.
- **Cite exact frames and timestamps** for every claim (`#F01 @ 00:00.05`, dead-air `00:08.42–00:09.10`, etc.).
- **Differentiate Shorts vs Long-Form.** Shorts optimize swipe-away rate, 0–2s visual lock, >100% APV via seamless loops, and mobile UI safe zones. Long-form optimizes Title/Thumbnail CTR, 0–30s promise confirmation, chapter pacing, and AVD/session continuation.
- **Do not modify or delete unrelated workspace files.** Keep all generated outputs isolated under the chosen `--output` directory.
