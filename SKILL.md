---
name: douyin-image-srt-video
description: "Produce a vertical 9:16 short video for Douyin / Xiaohongshu / Bilibili / 蝴蝶号 from a set of ordered images plus an SRT voiceover script. Covers the verified pipeline: per-cue edge-tts voiceover aligned to the SRT timeline, ffmpeg image adaptation (Ken Burns for portrait, blurred-background plus centered for landscape), approximate 剪映 color grade, 0.2s xfade transitions, and burned-in ASS subtitles concatenated into one 1080x1920 MP4. Trigger phrases: 用这组图出个视频, 图片+SRT 做抖音短视频, 把这篇的图按时间轴剪出来, or any request to mass-produce matrix-account short videos from image decks and voiceover scripts."
---

# Douyin Image + SRT → Vertical Video

## Overview

Turn a deck of ordered images and an SRT voiceover script into a finished 9:16 (1080x1920) short video
suitable for multi-platform distribution (Douyin, Xiaohongshu, Bilibili, 蝴蝶号). The pipeline is
deterministic and fully offline except for the edge-tts voice synthesis step. It is the validated
content-mass-production backbone for matrix accounts.

## When to Use

- The user supplies (or points to) a folder of sequentially named images and an SRT with timed lines.
- Goal is a talking-head-free, image-driven explainer / lead-magnet short (e.g. exam-prep highlights,
  scenic spot intros, knowledge cards).
- No real recording exists yet → synthesize voice from the SRT; if a real recording exists, skip TTS
  and mux it directly (see Variations).

## Prerequisites

- `ffmpeg` 8.x with libx264 + aac (standard build).
- Python venv with `edge-tts` installed (the project venv `binaries/python/envs/default` already has
  7.2.8). Run the build script **inside that venv** so `import edge_tts` resolves.
- Voice: `zh-CN-XiaoxiaoNeural` (free neural female). To use the brand voice (Tencent TTS 101001),
  first confirm the Tencent resource pack is not exhausted — if it returns `PkgExhausted`, fall back to
  edge-tts.

## Workflow

### Step 0 — Fact-check the script (exam / official content)

Before running the build, if the SRT contains exam, policy, or official claims, verify every line
against the authoritative source. Today's validated ingestion flow for a scanned/official PDF:

- **Scanned PDF has no text layer:** `pdftotext` / `pdfplumber` return only page breaks. Do NOT assume
  the model "cannot see images" — the model CAN read PNG screenshots. Two ways to ingest a scanned PDF:
  1. Render to PNG locally: `pip install pymupdf` then `python scripts/pdf_to_png.py source.pdf out_dir/`
     (PyMuPDF renders every page; `pdftoppm` may be absent in this environment).
  2. Ask the user to screenshot the relevant pages and Read them directly.
- Read each page, compare against the SRT cues, and mark each claim as confirmed / unverified / wrong.
- **Comparison framing:** many exam-short claims are "vs last year" (e.g. score ratio changed from 4:6 to
  5:5, or "understanding/familiarity/mastery" tiers merged into "mastery"). These are valid ONLY as a
  comparison; in the voiceover say "compared to last year" so viewers don't mistake them for this-year
  official text.
- **Non-official wording:** avoid unofficial shorthand like "科目四" (the official 大纲 has no such
  label). Prefer precise phrasing, e.g. "content tiers removed: from 了解/熟悉/掌握 unified to 掌握".
- Only run Step 2+ after the user confirms the corrected SRT.

### Step 1 — Gather inputs

Ordered image list (pass as positional args **in the exact intended order**; do NOT rely on filename
sorting — Chinese code-point order is wrong, e.g. 大 sorts before 开). Plus the SRT.

```
python scripts/build.py --srt /path/new.srt --out /path/out.mp4 \
    /path/开头.png /path/大纲01.png ... /path/结尾.png
```

### Step 2 — Synthesize voiceover per cue (edge-tts)

For each SRT cue: synthesize with edge-tts, decode to `pcm_s16le` wav, then **pad or compress to the
exact cue slot** so audio and subtitle timeline match:
- if speech ≤ slot: `apad=whole_dur=<slot>` to pad with silence;
- if speech > slot: `atempo=<min(rate,2.0)>` to fit (rate = speech/slot).

Concatenate all cue segments (`-f concat -safe 0`) into `full_audio.wav` (~60s for a 1-minute script).

### Step 3 — Build ASS subtitles

Convert the SRT to ASS with styling optimized for mobile short-video legibility:
Microsoft YaHei **58px bold**, bright yellow `&H0000FFFF`, black outline `&H00000000`,
`Outline=4` (thick), semi-transparent black shadow `&H50000000`, `Alignment=2` (bottom-center),
`MarginV=360`, and pre-wrap long Chinese lines with hard `\\N` breaks (ASS/libass will not auto-break
Chinese without spaces).
`PlayResX=1080 PlayResY=1920`. Keep times in `h:mm:ss.cc`.

### Step 4 — Map images to time slots

Auto-map cues to images in order: `img_index = floor(cue_idx * num_images / num_cues)`. Each image's
slot = [start of its first cue, end of its last cue]. This keeps subtitles visually aligned to the
correct image without manual timing.

### Step 5 — Assemble video (ffmpeg filter_complex)

For each image input use `-loop 1 -t <slot> -r 30 -i <img>`. Per-image filter:

- **Portrait (h > w, e.g. 1440x2560):** `scale=1080:1920,zoompan=z='min(zoom+0.0007,1.12)':d=1:s=1080x1920:fps=30,<GRADE>,<SHARP>[vN]`
- **Landscape (w > h, e.g. 3024x1296):** blurred background + centered foreground:
  `[N:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=22,zoompan=z='min(zoom+0.0004,1.08)':d=1:s=1080x1920:fps=30,<GRADE>[bgN];[N:v]scale=1080:-1[fgN];[bgN][fgN]overlay=(W-w)/2:(H-h)/2[vN]`

where
`GRADE = eq=brightness=0.03:contrast=1.06:saturation=1.05,colorbalance=rs=-0.02:bs=0.02`
`SHARP  = unsharp=5:5:1.2`

Chain images with **0.2s xfade**:
`[v0][v1]xfade=transition=fade:duration=0.2:offset=<d0-0.2>[cx1]` … offset for clip j = (running
combined duration) − 0.2.

Burn subtitles last: `[vcombined]subtitles=subs.ass[vout]` — **use the relative filename and run
ffmpeg with `cwd` = the output directory** (see Pitfalls). Mux audio: `-map [vout] -map <N>:a` where N
= number of image inputs. Encode `-c:v libx264 -preset fast -crf 23 -pix_fmt yuv420p -c:a aac -r 30
-movflags +faststart`.

### Step 6 — Verify

`ffprobe` the output: expect `h264 / 1080x1920 / 30fps` video + `aac / 44100` audio; duration ≈ SRT
total. Spot-extract 2 frames (`ffmpeg -ss 3 -frames:v 1`, `ffmpeg -ss 20 -frames:v 1`) to confirm
subtitles render and layout is correct.

## Pitfalls (all hit and fixed during first build)

1. **colorbalance out of range:** `bs=1.02` errors (`Value 1.020000 ... out of range [-1 - 1]`). Use
   `rs=-0.02:bs=0.02`.
2. **unsharp chroma size 0:** `unsharp=5:5:1.2:0:0:0` → `chroma_msize_x Value 0.000000 out of range
   [3 - 23]`. Use luma-only `unsharp=5:5:1.2`.
3. **subtitles path colon + cwd:** a Windows path like `C:/.../subs.ass` makes ffmpeg parse the
   drive colon as a filter option separator (`Unable to parse option value ... as image size`).
   Write `subs.ass` next to the output and pass the **relative** name `subtitles=subs.ass`, running
   ffmpeg with `cwd=<output dir>`. Without `cwd` the relative lookup fails (`No such file or
   directory`).
4. **ASS does not auto-wrap Chinese:** libass / WrapStyle=0 will not break a long Chinese sentence
   that has no spaces; the line can overflow and be cropped by the screen edge. Always pre-wrap
   Chinese subtitle text by character width and insert `\\N` hard line breaks before writing the ASS
   Dialogue lines.
5. **Tencent TTS exhaustion:** if the brand voice is required but returns `PkgExhausted`, fall back to
   edge-tts and flag to the user.
6. **Fact-check before publish:** when the SRT text is exam/official content, verify claims against the
   authoritative source (Step 0) before shipping — mismatched claims (e.g. a wrong service-standard year,
   or a "科目四" label the official 大纲 never uses) damage a credential brand. Synthesize from the SRT
   only after the user confirms or accepts the risk.
7. **Scanned PDF / no text layer:** `pdftotext` and `pdfplumber` extract nothing from an image-only PDF —
   you get only page breaks. To read it: render pages to PNG with `pymupdf` (`pip install pymupdf`;
   `pdftoppm` is often missing here) and Read the PNGs, OR ask the user to screenshot pages. Do not give
   up citing "no OCR".
8. **Model sees images:** this session's model reads PNG/JPG via the Read tool. An image-only PDF failing
   text extraction is NOT the same as "can't see images". Use the PDF→PNG route or screenshots.

## Variations

- **Real recording instead of TTS:** skip Step 2; pass the audio file as the `-i` audio input and drop
  the per-cue padding. Still burn SRT subtitles (or a corrected SRT).
- **Different voice:** change `VOICE` in the script (e.g. `zh-CN-YunxiNeural` male).
- **Longer decks:** the auto cue→image mapping scales to any N images / M cues.

## Resources

- `scripts/build.py` — self-contained end-to-end builder (edge-tts + ffmpeg). Run inside the edge-tts
  venv; takes ordered image paths + `--srt` + `--out`.
