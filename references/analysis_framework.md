# YouTube & Shorts Frame-by-Frame Analysis Framework

Use this rubric to evaluate every video objectively from **Frame 0** to the **final frame/loop**. Ground every judgment in observed frames, timestamps, transcript lines, and computed metrics (`pacing.json`, `metadata.json`).

---

## 1. The First 0–3 Seconds: Scroll-Stop & Hook Engineering

The opening decides whether the viewer stays or leaves. Inspect the **Visual Hook**, **Verbal Hook**, and **Text/Context Hook** *separately* and check whether they align.

### Visual Hook (Frame 0 → 00:01.5)
- **Motion in Frame 0–1**: Does movement, facial expression, reveal, or contrast happen immediately — or is it a blank fade-in, logo sting, or "hi guys" throat-clear?
- **Subject Clarity & Framing**: Is the focal subject instantly readable at mobile thumbnail size (eyes/face well-lit, tight framing, clear figure-ground separation)?
- **Curiosity / Tension Frame**: Does the very first frame visually telegraph a question, transformation, stakes, or unusual object?
- **Thumbnail / First-Frame Consistency**:
  - *Long-form*: Does 00:00–00:05 visually confirm the title & thumbnail promise (eliminating click-mismatch bounce)?
  - *Shorts*: Does Frame 0 work as a cold scroll-stopper in the feed with sound OFF?

### Verbal Hook (00:00 → 00:03.0 / 00:08.0)
- **Time-to-Value (TTV)**: How many milliseconds until the premise/stakes are clear? Best Shorts establish tension inside **1.5s**; long-form inside **10–15s**.
- **Hook Archetypes**:
  - *Contrarian / Myth-break* ("Everyone edits hooks wrong—here's why")
  - *Stakes / Outcome-first* ("I tested X for 30 days and lost $4,000")
  - *Open Loop / Question* ("Wait until you see what happens at 0:42")
  - *Visual Proof / In Medias Res* (start mid-action, skip setup)
  - *Direct Relatability / Call-out* ("If your Shorts stall at 200 views...")
- **Dead Intro Check**: Flag greetings ("Hey guys welcome back"), throat-clearing, pre-roll pauses > 0.35s, or generic filler words.

### On-Screen Text Hook
- **Readability**: High contrast, bold sans-serif, max ~4–7 words per burst, instant comprehension without audio.
- **No Duplication Friction**: Text should reinforce/sharpen the spoken hook rather than cluttering the frame with tiny paragraphs.
- **Safe Zone Check (9:16 Shorts)**: Flag text/faces obscured by Shorts UI overlays:
  - **Bottom ~20–24%**: channel handle, caption/title, audio bar
  - **Right ~15–18%**: like, dislike, comment, share, remix buttons
  - **Top ~10–12%**: status bar, search/back/sound icons

---

## 2. Retention Architecture (Hook → Body → Payoff → Ending)

Track the **Retention Tension Curve** beat by beat:

| Stage | Goal | Failure Mode (Drop-off Cause) |
| :--- | :--- | :--- |
| **Hook (0–3s Short / 0–15s Long)** | Stop scroll, open curiosity loop, prove value | Slow intro, greeting, vague topic, static shot |
| **Lock / Setup (3–8s Short / 15–45s Long)** | Raise stakes, preview payoff, set expectations | Over-explaining backstory before viewer cares |
| **Escalation (Body)** | Deliver mini-payoffs every 5–10s (Short) or 30–60s (Long) while opening the next micro-loop ("But / Therefore" storytelling) | Flat "And then... and then..." listing, predictable pacing, visual stagnation |
| **Climax / Payoff** | Satisfy the opening curiosity loop with maximum emotional/informational clarity | Payoff buried too early (viewer leaves right after), anticlimactic reveal, missing proof |
| **Ending / CTA / Loop** | Either trigger a seamless **rewatch loop** (Short) or bridge directly into the **next video / session** (Long) | "So yeah, like and subscribe, thanks for watching!" — signals the viewer to swipe away early |

### Storytelling Check: "But / Therefore" vs "And Then"
Check transcript transitions between beats:
- **Strong**: Problem → *BUT* complication → *THEREFORE* twist/action → *Payoff*.
- **Weak**: Fact 1 → *and then* Fact 2 → *and then* Fact 3 (no momentum).

---

## 3. Pacing, Editing & Pattern Interrupts

Use the objective metrics from `pacing.json` alongside visual inspection:

### Target Editing Benchmarks (Contextual, Not Rigid)
- **High-retention Shorts (9:16)**:
  - Hook (0–5s): visual change/zoom/caption pop every **0.8–1.8s** (`33–75` CPM equivalent)
  - Body: average shot length (ASL) typically **1.5–4.0s** (higher for fast commentary/edits; slower OK if intense single-take storytelling with kinetic movement/expressions)
  - Dead air: ideally **0 gaps > 0.45s** unless used deliberately for dramatic tension or comedic beat
- **Long-form YouTube (16:9)**:
  - Hook (0–30s): noticeably denser visual variation than body (B-roll, motion graphics, punch-in zooms, angle changes)
  - Body: ASL typically **3–8s** for educational/commentary/vlogs; intentional longer takes allowed for deep tutorials, podcasts, or cinematic atmosphere if visual value stays high
- **Pattern Interrupt Types** (count & evaluate variety):
  - Hard cut / jump cut (tightened breath)
  - Scale punch-in / punch-out (105–125% crop)
  - B-roll / screen recording / visual proof overlay
  - Text/graphic callout, arrow, highlight box, diagram
  - Lighting/angle/location change
  - Audio interrupt (music drop, whoosh, riser, sudden silence for emphasis)

### Flag Visual Fatigue & Over-Editing
- **Under-edited**: Static talking head > 8–10s (Short) or > 20–30s (Long) with no visual progression, graphic, B-roll, or energy shift.
- **Over-edited**: Random flashing stock B-roll or excessive shake/transitions unrelated to spoken meaning (causes cognitive exhaustion and distrust).

---

## 4. Visual Craft & Framing

Evaluate directly from the contact sheets & zoomed frames:
- **Composition**: Rule of thirds, headroom, eye-line height, clean background vs distracting clutter.
- **Lighting & Separation**: Key-light clarity on face, rim/backlight separation, exposure consistency, color grading harmony.
- **Motion & Eye Guidance**: Does every shot direct the viewer's eye immediately to one focal point, or do competing elements fight for attention?
- **Visual Proof**: When claiming results, steps, or comparisons, does the video *show* proof on screen (screenshots, numbers, demos, before/after) or merely *tell*?
- **Typography Consistency**: Consistent brand fonts, color hierarchy (accent color for keywords), clean caption timing aligned to speech stress words.

---

## 5. Audio Engineering & Vocal Delivery

Correlate `pacing.json` audio metrics with transcript & pacing:
- **Integrated Loudness (LUFS)**:
  - Web/YouTube playback target: roughly **-14 LUFS** integrated (Shorts often punch effectively between **-14 to -11 LUFS**; quieter than **-19 LUFS** feels weak on mobile speakers).
  - True Peak: keep below **-1.0 dBTP** to prevent lossy transcode clipping.
- **Silence / Dead-Air Audit**: Inspect every gap flagged in `pacing.json` (`>= 0.45s`). Distinguish *accidental dead air* (slow cuts, breath drags) from *intentional comedic/dramatic pauses*.
- **Speaking Rate (WPM)**:
  - Conversational clarity: ~145–185 WPM (Shorts often crisp at **165–205 WPM**).
  - Flag rushed unintelligible peaks (> 225 WPM) or sluggish monotone drags (< 130 WPM without visual suspense).
- **Vocal Energy & Inflection**: Does the voice rise/vary on key hooks and twists? Check against transcript punctuation/emphasis.

---

## 6. Algorithm & Growth Signals (Getting More Views)

Translate creative observations directly into platform metrics:

### YouTube Shorts Levers
1. **Viewed vs Swiped Away (VVSA)** — Driven by Frame 0–1 visual shock, immediate topic clarity, first spoken phrase, no dead air. Aim for **> 70–80%+ viewed**.
2. **Average Percentage Viewed (APV)** — Driven by tight pacing, open loops, delaying final payoff to near the end, trimming fluff, and **seamless audio/visual loop** (`END → HOOK` strip!).
3. **Rewatches & Shares** — Driven by high information density, unexpected punchlines, visual easter eggs, save-worthy lists/frameworks, and relatable identity moments.
4. **Comment Triggers** — Specific, low-friction polarizing/opinion questions or subtle deliberate debate points (avoid robotic "comment below").

### Long-Form YouTube Levers
1. **Click-Through Rate (CTR)** — Title × Thumbnail synergy (curiosity gap, emotion, visual simplicity, <5 words on thumb, zero title duplication).
2. **First 30s Retention** — Confirm the thumbnail promise immediately in visuals + voice, establish stakes, kill throat-clearing.
3. **Average View Duration (AVD) & Mid-Video Dips** — Re-hook every 60–120s, cut rambling tangents, insert visual proof when explaining abstract points.
4. **End-Screen / Binge Bridge** — Never give a "wrap-up tone" ("in conclusion..."); pivot straight from the final payoff into the next related video ("Which creates an even bigger problem—and I broke down the fix right here").

### Engagement Ratio Context (from `metadata.json`)
- **Like-to-View Ratio**: Roughly 2–4% solid for long-form, 3–6%+ strong for Shorts (varies wildly by niche/viral reach; mega-viral broad reach often drops ratio while raw reach spikes).
- **Comment-to-View Ratio**: > 0.1–0.3% shows active community spark / debate / utility.

---

## 7. Prioritizing "How to Get More Views"

Always rank recommendations using an **Impact × Effort Matrix**:
- **Quick Wins (Re-edit / Packaging — High Impact, Low Effort)**: First 2s trim, tighter silence cuts, moving captions out of Shorts UI safe zone, title/thumbnail upgrade, loop trim at end, loudness boost.
- **Structural Upgrades (Next Video / Retake — High Impact, Medium Effort)**: Rewriting the hook architecture, reordering to put proof first, adding B-roll/visual proof beats, using "But/Therefore" escalation, replacing dead outro with seamless loop or binge bridge.
- **Channel/Series Levers (Compound Growth)**: Turning the highest-tension beat into a repeatable format, follow-up Part 2, remix/Short funnel into long-form, specific niche keyword alignment.
