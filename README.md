# YouTube Frame-by-Frame Analyzer Skill

[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](./LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-Required-007808.svg?logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)
[![Agents](https://img.shields.io/badge/Agents-Claude%20Code%20%7C%20Codex%20%7C%20Antigravity-7c3aed.svg)](https://captainraze.github.io/youtube-frame-analyzer-skill/)
[![GitHub stars](https://img.shields.io/github/stars/CaptainRaze/youtube-frame-analyzer-skill?style=social)](https://github.com/CaptainRaze/youtube-frame-analyzer-skill/stargazers)

An open-source **AI agent skill** for **Claude Code**, **OpenAI Codex**, and **Google Antigravity** that analyzes **any YouTube video, YouTube Short, or local `.mp4` frame by frame — from the opening hook to the final frame and loop**.

Instead of relying on transcripts alone or blowing up your context window with thousands of raw PNGs, this skill combines **adaptive frame sampling**, **timestamped contact sheets**, **objective FFmpeg audio/pacing metrics**, and a **structured retention rubric** so your AI agent answers two crucial questions with exact timestamped proof:

1. **Why is this video good?** (Hook psychology, pacing rhythm, visual craft, storytelling, audio energy, Shorts loop mechanics)
2. **How can you get more views?** (Exact timestamped cuts, 3 rewritten hook variants, safe-zone & caption fixes, packaging upgrades, and a single-variable A/B test)

🌐 **Live Guide & Documentation:** [captainraze.github.io/youtube-frame-analyzer-skill](https://captainraze.github.io/youtube-frame-analyzer-skill/)

![YouTube Frame-by-Frame Analyzer Pipeline](./docs/architecture.svg)

---

## Why Use This Instead of Dumping Raw Frames?

| Approach | Typical Failure | How `youtube-frame-analyzer-skill` Solves It |
| :--- | :--- | :--- |
| **Transcript-only AI analysis** | Misses visual hooks, bad lighting, UI overlap, B-roll rhythm, and Shorts loop cuts | Extracts labeled visual frames paired directly with the spoken transcript in `timeline.md` |
| **Uniform 1 FPS screenshots** | Misses rapid 0–3s hook cuts while wasting tokens on static segments | **Adaptive sampling**: dense hook (`2 fps` Shorts / `1 fps` long-form), every detected hard cut, periodic body beats, and dense outro |
| **Thousands of loose PNGs** | Overflow context limits and confuse timestamps | Bundles frames into crisp, badge-coded **contact sheets** (`FIRST`, `HOOK`, `CUT`, `BEAT`, `END`) + full-res `frames/` + on-demand `--every-frame` zoom |
| **Vague AI feedback** | Generic advice like *"make the hook more engaging"* | Measures real **CPM**, **ASL**, **dead-air gaps**, **LUFS loudness**, **True Peak dBTP**, and **WPM** so every critique cites exact numbers & frames |

---

## What You Get in Every Analysis

Every run produces a clean, self-contained bundle under `./video_analysis/<slug>/`:

- **`timeline.md`** — Pre-aligned beat sheet merging frame IDs, timestamps, contact sheet coordinates, cut/silence flags, and spoken transcript lines.
- **`sheets/sheet_*.jpg`** — High-contrast, timestamped contact sheets designed for multimodal LLM inspection.
- **`sheets/hook_loop_strip.jpg`** — *(YouTube Shorts)* Side-by-side **`END → START`** strip showing whether the final frames loop seamlessly back into Frame #1.
- **`frames/f*.jpg`** — Individual full-resolution extracted frames for inspecting tiny text, captions, or facial expressions.
- **`metadata.json` & `pacing.json`** — Views, likes, comments, like/comment ratios, aspect ratio, scene cuts, CPM, ASL, silences, loudness, and WPM.
- **`transcript.json` & `transcript.txt`** — Deduplicated YouTube captions (`json3` or rolling-line-cleaned `vtt`), with optional `--whisper` fallback.
- **`extract_range.py`** — On-demand **true native frame-by-frame (`--every-frame`)** micro-zoom for any timestamp window (e.g., `0:00–0:03`).

---

## Quick Start & Installation

### Prerequisites

- **FFmpeg & FFprobe** on your `PATH`
  - Windows: `winget install Gyan.FFmpeg`
  - macOS: `brew install ffmpeg`
  - Linux: `sudo apt install ffmpeg`
- **[uv](https://docs.astral.sh/uv/)** *(recommended — scripts use PEP 723 inline metadata to auto-install `yt-dlp` and `Pillow` with zero manual setup)* **OR** Python 3.10+ with `yt-dlp` and `pillow` installed.
- *(Optional)* `faster-whisper` or `openai-whisper` if you want local transcription via `--whisper` when YouTube captions are disabled.

### Install for Claude Code, Codex, and Antigravity

Clone directly into your agent's skill directory (`SKILL.md`, `scripts/`, and `references/` sit at the repository root for zero-friction installation):

| AI Agent | Global Skill Directory | Command |
| :--- | :--- | :--- |
| **Claude Code** | `~/.claude/skills/youtube-frame-analyzer` | `git clone https://github.com/CaptainRaze/youtube-frame-analyzer-skill ~/.claude/skills/youtube-frame-analyzer` |
| **OpenAI Codex** | `~/.codex/skills/youtube-frame-analyzer` | `git clone https://github.com/CaptainRaze/youtube-frame-analyzer-skill ~/.codex/skills/youtube-frame-analyzer` |
| **Google Antigravity** | `~/.gemini/config/skills/youtube-frame-analyzer` | `git clone https://github.com/CaptainRaze/youtube-frame-analyzer-skill ~/.gemini/config/skills/youtube-frame-analyzer` |
| **Universal (`.agents`)** | `~/.agents/skills/youtube-frame-analyzer` | `git clone https://github.com/CaptainRaze/youtube-frame-analyzer-skill ~/.agents/skills/youtube-frame-analyzer` |

#### Windows PowerShell One-Liner (Install Globally for All 3 Agents)

```powershell
$tmp = "$env:TEMP\youtube-frame-analyzer-skill"
git clone https://github.com/CaptainRaze/youtube-frame-analyzer-skill $tmp
foreach ($dest in @(
  "$env:USERPROFILE\.agents\skills\youtube-frame-analyzer",
  "$env:USERPROFILE\.claude\skills\youtube-frame-analyzer",
  "$env:USERPROFILE\.codex\skills\youtube-frame-analyzer",
  "$env:USERPROFILE\.gemini\config\skills\youtube-frame-analyzer"
)) {
  New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
  Copy-Item -Recurse -Force $tmp $dest
}
```

---

## How to Use

### With Any AI Agent (Natural Language)

- *"Analyze this YouTube Short frame by frame from the hook to the end and tell me how to get more views: `https://youtube.com/shorts/VIDEO_ID`"*
- *"Break down this competitor YouTube video frame by frame — why is it performing so well and what should I improve in my version?"*
- *"Run `youtube-frame-analyzer` on `./my-edit.mp4`, inspect the first 3 seconds frame by frame, and give me 3 stronger hooks."*

### Direct CLI Usage

```bash
# 1. Build the complete analysis bundle (auto-detects Short vs Long-Form)
uv run scripts/prepare_video.py "https://www.youtube.com/shorts/VIDEO_ID" --output "./video_analysis/demo"

# 2. Zoom true native frame-by-frame into the opening hook (0:00 -> 0:03)
uv run scripts/extract_range.py "./video_analysis/demo/source.mp4" --start 0:00 --end 0:03 --every-frame --output "./video_analysis/demo/zoom_hook"
```

### Key CLI Flags

| Flag | Default | Description |
| :--- | :--- | :--- |
| `--mode auto\|short\|long` | `auto` | Force vertical Short (`9:16`, ≤185s) or long-form sampling profile |
| `--hook-seconds FLOAT` | `5.0` (Short) / `15.0` (Long) | Length of the dense opening hook window |
| `--hook-fps FLOAT` | `2.0` (Short) / `1.0` (Long) | Frame rate sampled inside the hook window |
| `--max-frames INT` | `64` (Short) / `96` (Long) | Maximum extracted frames across the entire video |
| `--scene-threshold FLOAT` | `0.28` | FFmpeg cut-detection sensitivity (lower = more subtle cuts) |
| `--whisper` | off | Transcribe locally with `faster-whisper` / `openai-whisper` if captions are missing |
| `--cookies-from-browser` | none | Pass browser cookies (`chrome`, `firefox`, `edge`) for restricted videos |
| `--no-download` | off | Re-run analysis on an existing `<output>/source.mp4` |

---

## Repository Structure

```text
youtube-frame-analyzer-skill/
├── SKILL.md                         # Cross-agent skill instructions (Claude Code, Codex, Antigravity)
├── scripts/
│   ├── prepare_video.py             # Ingestion, metrics, adaptive frame sampling & contact sheets
│   └── extract_range.py             # High-FPS / every-native-frame zoom generator
├── references/
│   ├── analysis_framework.md        # YouTube & Shorts retention, editing, audio & algorithm rubric
│   └── report_template.md           # Actionable report structure (why it works + more views)
├── docs/                            # GitHub Pages SEO landing site
│   ├── index.html
│   ├── architecture.svg
│   ├── robots.txt
│   └── sitemap.xml
├── LICENSE                          # MIT License
└── README.md
```

---

## Frequently Asked Questions (FAQ)

### Can AI analyze YouTube Shorts frame by frame?
Yes. `youtube-frame-analyzer-skill` detects vertical Shorts automatically, samples the opening 0–5s hook densely (`2 fps` default), captures every hard cut and ending frame, builds a side-by-side `END → START` loop check strip, and supports `--every-frame` zooming for exact frame-by-frame inspection of any moment.

### Does this work with Claude Code, OpenAI Codex, and Google Antigravity?
Yes. It follows the open `SKILL.md` Agent Skills layout with zero vendor lock-in. Any multimodal coding agent that can run shell commands and read local image files can execute the full workflow out of the box.

### Do I need a GPU or a paid video API?
No. Frame extraction, scene-cut detection, silence detection, loudness measurement (EBU R128), and contact-sheet rendering run locally on CPU using `ffmpeg`, `ffprobe`, `yt-dlp`, and `Pillow`. Optional `--whisper` local transcription only runs if you pass that flag.

### What metrics does the analyzer compute?
It computes exact **scene cut count**, **Cuts Per Minute (CPM)** overall and inside the hook, **Average Shot Length (ASL)**, **silence/dead-air gaps** (`≥0.45s @ -32dB`), **speaking pace (WPM)** overall and in the hook, **integrated loudness (LUFS)**, **loudness range (LRA)**, **true peak (dBTP)**, and YouTube **like-to-view / comment-to-view ratios** when analyzing a YouTube URL.

---

## More Open-Source Creator & AI Agent Tools by CaptainRaze

- [reel-clipper-skill](https://github.com/CaptainRaze/reel-clipper-skill) — Turn long-form videos into viral 9:16 Reels, Shorts & TikToks with 3s hooks, smart face-crop & kinetic captions.
- [animated-shorts-skill](https://github.com/CaptainRaze/animated-shorts-skill) — Turn any topic into a 3D animated 9:16 explainer Short with neural narration & retention storytelling.
- [youtube-automation-mcp](https://github.com/CaptainRaze/youtube-automation-mcp) — 31-tool YouTube Automation & SEO MCP Server for AI agents (analytics, retention cliffs, keywords, thumbnails & uploads).

---

## License

Released under the [MIT License](./LICENSE) © 2027 [Captain Raze](https://github.com/CaptainRaze).
