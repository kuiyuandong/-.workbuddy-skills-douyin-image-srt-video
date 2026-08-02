#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""douyin-image-srt-video builder.

Usage (run inside the edge-tts venv, e.g. binaries/python/envs/default):
  python build.py --srt /path/new.srt --out /path/out.mp4 \
      /path/开头.png /path/大纲01.png ... /path/结尾.png

- Synthesizes one edge-tts voice line per SRT cue, padded/compressed to the exact cue slot.
- Maps cues to images in order (img = floor(cue * N_images / N_cues)).
- Builds 1080x1920 30fps MP4 with Ken Burns / blurred-bg layout, grade, 0.2s xfade, burned ASS subs.
"""
import os, re, sys, subprocess, asyncio
import edge_tts

VOICE = "zh-CN-XiaoxiaoNeural"
GRADE = "eq=brightness=0.03:contrast=1.06:saturation=1.05,colorbalance=rs=-0.02:bs=0.02"
SHARP = "unsharp=5:5:1.2"
TD = 0.2  # xfade duration (s)


def srt2sec(s):
    h, m, rest = s.split(":"); sec, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000.0


def parse_srt(path):
    txt = open(path, encoding="utf-8-sig").read(); cues = []
    for blk in re.split(r"\n\s*\n", txt.strip()):
        m = re.search(r"(\d{2}:\d{2}:\d{2},\d{3})\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})", blk)
        if not m:
            continue
        cues.append([srt2sec(m.group(1)), srt2sec(m.group(2)), blk[m.end():].strip()])
    return cues


def probe_dur(p):
    return float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", p]).strip())


def img_dims(p):
    w, h = subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "csv=p=0", p]).decode().strip().split(",")
    return int(w), int(h)


def ff(args):
    r = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    if r.returncode != 0:
        sys.stderr.write(r.stderr.decode(errors="ignore")[-2000:])
        raise SystemExit(f"ffmpeg failed: {' '.join(args[:6])} ...")


async def synth(text, out_mp3):
    await edge_tts.Communicate(text, VOICE).save(out_mp3)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--srt", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("images", nargs="+")
    args = ap.parse_args()

    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    work = out_dir  # run ffmpeg with cwd=work so subtitles=subs.ass is relative
    cues = parse_srt(args.srt)
    n_img = len(args.images)
    n_cue = len(cues)

    # ---- audio: per cue -> pad/compress -> concat ----
    seg_wavs = []
    for i, (s, e, t) in enumerate(cues, 1):
        mp3 = os.path.join(work, f"_cue_{i:02d}.mp3")
        wav = os.path.join(work, f"_cue_{i:02d}.wav")
        seg = os.path.join(work, f"_seg_{i:02d}.wav")
        asyncio.run(synth(t, mp3))
        ff(["ffmpeg", "-y", "-i", mp3, "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", wav])
        dur = probe_dur(wav); slot = e - s
        if dur <= slot:
            ff(["ffmpeg", "-y", "-i", wav, "-af", f"apad=whole_dur={slot:.3f}", "-c:a", "pcm_s16le", seg])
        else:
            ff(["ffmpeg", "-y", "-i", wav, "-af", f"atempo={min(dur/slot,2.0):.3f}", "-c:a", "pcm_s16le", seg])
        seg_wavs.append(seg)
    lst = os.path.join(work, "_audio_list.txt")
    with open(lst, "w") as f:
        for p in seg_wavs:
            f.write(f"file '{p}'\n")
    full_audio = os.path.join(work, "_full_audio.wav")
    ff(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", full_audio])

    # ---- ASS subtitles ----
    ass_path = os.path.join(work, "subs.ass")
    def sec2ass(x):
        h = int(x // 3600); m = int((x % 3600) // 60); s = x % 60
        return f"{h:01d}:{m:02d}:{s:06.2f}".replace(".", ".")

    # ASS WrapStyle 0 对无空格中文不会自动断行，必须按字符宽度手动插 \N。
    def wrap_text(text, fontsize=58, max_px=1000):
        def cw(ch):
            return fontsize * 0.95 if "\u4e00" <= ch <= "\u9fff" else fontsize * 0.55
        lines, cur, cur_w = [], "", 0
        for ch in text:
            w = cw(ch)
            if cur_w + w > max_px and cur:
                lines.append(cur)
                cur, cur_w = ch, w
            else:
                cur += ch
                cur_w += w
        if cur:
            lines.append(cur)
        return "\\N".join(lines)

    with open(ass_path, "w", encoding="utf-8") as f:
        f.write("[Script Info]\nScriptType: v4.00+\nWrapStyle: 0\nScaledBorderAndShadow: yes\n")
        f.write("PlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n")
        f.write("Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Italic, "
                "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
                "Alignment, MarginL, MarginR, MarginV, Encoding\n")
        # 醒目字幕：亮黄字 + 加粗 + 粗黑描边 + 阴影；配合 wrap_text 强制中文换行。
        f.write("Style: Default,Microsoft YaHei,58,&H0000FFFF,&H00000000,&H50000000,1,0,0,0,100,100,0,0,1,4,1,2,40,40,360,1\n\n")
        f.write("[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
        for s, e, t in cues:
            wt = wrap_text(t)
            f.write(f"Dialogue: 0,{sec2ass(s)},{sec2ass(e)},Default,,0,0,0,,{wt}\n")

    # ---- image slots via cue->image mapping ----
    # assign each cue to image index = floor(cue_idx * n_img / n_cue)
    assign = [i * n_img // n_cue for i in range(n_cue)]
    img_slots = []
    for k in range(n_img):
        cs = [c for i, c in enumerate(cues) if assign[i] == k]
        if cs:
            img_slots.append((cs[0][0], cs[-1][1]))
        else:
            img_slots.append((0.0, 0.0))
    durs = [e - s for s, e in img_slots]

    # ---- build filter_complex ----
    parts = []; inputs = []
    for i, ip in enumerate(args.images):
        d = durs[i]
        inputs += ["-loop", "1", "-t", f"{d:.3f}", "-r", "30", "-i", ip]
        w, h = img_dims(ip); landscape = w > h
        if not landscape:
            parts.append(f"[{i}:v]scale=1080:1920,zoompan=z='min(zoom+0.0007,1.12)':d=1:s=1080x1920:fps=30,{GRADE},{SHARP}[v{i}]")
        else:
            parts.append(f"[{i}:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=22,zoompan=z='min(zoom+0.0004,1.08)':d=1:s=1080x1920:fps=30,{GRADE}[bg{i}]")
            parts.append(f"[{i}:v]scale=1080:-1[fg{i}]")
            parts.append(f"[bg{i}][fg{i}]overlay=(W-w)/2:(H-h)/2[v{i}]")

    prev = "v0"; combined = durs[0]
    for j in range(1, n_img):
        offset = combined - TD
        outl = f"cx{j}" if j < n_img - 1 else "vcombined"
        parts.append(f"[{prev}][v{j}]xfade=transition=fade:duration={TD}:offset={offset:.3f}[{outl}]")
        prev = outl; combined = combined + durs[j] - TD

    parts.append(f"[{prev}]subtitles=subs.ass[vout]")
    filter_complex = ";".join(parts)

    cmd = ["ffmpeg", "-y"] + inputs + ["-i", full_audio, "-filter_complex", filter_complex,
           "-map", "[vout]", "-map", f"{n_img}:a",
           "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "128k", "-r", "30", "-movflags", "+faststart", args.out]
    # 最终合成需在 work 目录执行，subtitles=subs.ass 为相对路径
    r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, cwd=work)
    if r.returncode != 0:
        sys.stderr.write(r.stderr.decode(errors="ignore")[-2000:])
        raise SystemExit(f"ffmpeg failed: final composite")

    # cleanup temp files
    for f in os.listdir(work):
        if f.startswith("_cue_") or f.startswith("_seg_") or f in ("_audio_list.txt", "_full_audio.wav", "subs.ass"):
            try:
                os.remove(os.path.join(work, f))
            except OSError:
                pass

    print(f"[DONE] {args.out}  dur={probe_dur(args.out):.2f}s  size={os.path.getsize(args.out)} bytes")


if __name__ == "__main__":
    main()
