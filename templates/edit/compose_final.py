#!/usr/bin/env python3
"""
Cross-OS Single-Generation Pillow Karaoke Subtitle + Watermark Assembler for studio3d-shorts.

Why this never breaks across Windows, macOS, and Linux:
  - Does NOT require FFmpeg `libass`, `drawtext`, or macOS-only `swiftc`.
  - Renders cached 1080x300 transparent RGBA karaoke strips via Pillow and pipes
    them directly into FFmpeg's `overlay` filter over raw PNG frames (`frame_0001.png..`).
  - Dynamic bold font discovery across Windows, macOS, and Linux (or custom `--font`).
  - Optional subtle top-center watermark (`--watermark`, 34 px, white 30% opacity, y=250).

Usage:
  python3 templates/edit/compose_final.py \
      --frames-dir frames --audio audio/master_mix.wav \
      --words audio/words_final.json --out out/FINAL.mp4 \
      --watermark "YourChannel"
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
STRIP_W, STRIP_H = 1080, 300
STRIP_Y = 1320  # Caption center y = 1470 (76.5% height, safe above TikTok/Reels/Shorts UI)

WATERMARK_FONT_SIZE = 34
WATERMARK_ALPHA = 77  # ~30% opacity
WATERMARK_Y = 250

ACCENT_PRESETS = {
    "gold": (255, 229, 38, 255),   # #ffe526
    "cyan": (45, 232, 255, 255),   # #2de8ff
}


def resolve_bold_font(override: str | None = None) -> str:
    if override and Path(override).is_file():
        return str(Path(override).resolve())
    sys_name = platform.system()
    if sys_name == "Windows":
        fdir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        cands = [fdir / "arlrdbd.ttf", fdir / "arialbd.ttf", fdir / "segoeuib.ttf", fdir / "ariblk.ttf"]
    elif sys_name == "Darwin":
        cands = [
            Path("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
            Path("/System/Library/Fonts/Supplemental/Verdana Bold.ttf"),
        ]
    else:
        cands = [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
            Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
        ]
    for p in cands:
        if p.is_file():
            return str(p)
    raise FileNotFoundError(
        "No bold TrueType font found automatically. Pass --font /path/to/BoldFont.ttf."
    )


def build_subtitle_chunks(words: list[dict], max_words: int = 3) -> list[list[dict]]:
    chunks: list[list[dict]] = []
    cur: list[dict] = []
    for w in words:
        if cur:
            gap = float(w["start"]) - float(cur[-1]["end"])
            same_act = w.get("act") == cur[-1].get("act")
            ends_sentence = cur[-1]["text"][-1:] in ".!?"
            if len(cur) >= max_words or gap > 0.38 or not same_act or ends_sentence:
                chunks.append(cur)
                cur = []
        cur.append(w)
    if cur:
        chunks.append(cur)
    return chunks


def render_karaoke_strip(
    chunk_words: list[dict],
    active_idx: int,
    font_path: str,
    accent_rgba: tuple[int, int, int, int],
    font_base: int = 76,
    font_pop: int = 84,
) -> bytes:
    texts = [w["text"].strip() for w in chunk_words]
    scale = 1.0
    for _ in range(5):
        fb = ImageFont.truetype(font_path, max(24, int(round(font_base * scale))))
        fp = ImageFont.truetype(font_path, max(26, int(round(font_pop * scale))))
        gap = int(round(20 * scale))
        stroke_w = max(5, int(round(7 * scale)))
        widths = []
        for j, txt in enumerate(texts):
            fnt = fp if j == active_idx else fb
            bbox = fnt.getbbox(txt, stroke_width=stroke_w)
            widths.append(bbox[2] - bbox[0])
        total_w = sum(widths) + gap * max(0, len(texts) - 1)
        if total_w <= 940:
            break
        scale *= 920.0 / max(1.0, float(total_w))

    shadow_img = Image.new("RGBA", (STRIP_W, STRIP_H), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_img)
    fg_img = Image.new("RGBA", (STRIP_W, STRIP_H), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(fg_img)

    cur_x = (STRIP_W - total_w) / 2.0
    cy = STRIP_H // 2

    for j, txt in enumerate(texts):
        is_active = j == active_idx
        fnt = fp if is_active else fb
        w_px = widths[j]
        wx = cur_x + w_px / 2.0
        wy = cy - (3 if is_active else 0)
        fill_col = accent_rgba if is_active else (255, 255, 255, 255)

        sdraw.text(
            (wx, wy + 7),
            txt,
            font=fnt,
            fill=(0, 0, 0, 185),
            anchor="mm",
            stroke_width=stroke_w + 3,
            stroke_fill=(0, 0, 0, 185),
        )
        fdraw.text(
            (wx, wy),
            txt,
            font=fnt,
            fill=fill_col,
            anchor="mm",
            stroke_width=stroke_w,
            stroke_fill=(12, 16, 24, 255),
        )
        cur_x += w_px + gap

    shadow_blur = shadow_img.filter(ImageFilter.GaussianBlur(radius=6))
    comp = Image.alpha_composite(shadow_blur, fg_img)
    return comp.tobytes()


def build_watermark_png(text: str, font_path: str, out_path: Path) -> Path:
    wm = Image.new("RGBA", (STRIP_W, 100), (0, 0, 0, 0))
    draw = ImageDraw.Draw(wm)
    fnt = ImageFont.truetype(font_path, WATERMARK_FONT_SIZE)
    draw.text((STRIP_W // 2, 50), text, font=fnt, fill=(255, 255, 255, WATERMARK_ALPHA), anchor="mm")
    wm.save(out_path)
    return out_path


def main() -> None:
    p = argparse.ArgumentParser(description="Cross-OS Pillow RGBA karaoke + single-gen H.264 encoder")
    p.add_argument("--frames-dir", type=Path, required=True, help="Directory containing frame_0001.png..")
    p.add_argument("--audio", type=Path, required=True, help="Mastered WAV audio (48 kHz stereo)")
    p.add_argument("--words", type=Path, required=True, help="Synced words_final.json")
    p.add_argument("--out", type=Path, required=True, help="Output FINAL.mp4 path")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--total-frames", type=int, default=None, help="Explicit frame count (auto-detected if omitted)")
    p.add_argument("--font", default=None, help="Optional custom bold TTF font path")
    p.add_argument("--accent", choices=("gold", "cyan"), default="gold", help="Active word highlight color")
    p.add_argument("--watermark", default="", help="Optional subtle top-center watermark text (leave empty for none)")
    p.add_argument("--crf", type=int, default=17)
    p.add_argument("--preset", default="slow")
    args = p.parse_args()

    frames_dir = args.frames_dir.resolve()
    audio_path = args.audio.resolve()
    words_path = args.words.resolve()
    out_mp4 = args.out.resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    font_path = resolve_bold_font(args.font)
    accent_rgba = ACCENT_PRESETS[args.accent]

    pngs = sorted(frames_dir.glob("frame_*.png"))
    if not pngs:
        raise FileNotFoundError(f"No frame_####.png files found in {frames_dir}")
    total_frames = args.total_frames if args.total_frames is not None else len(pngs)
    missing = [f for f in range(1, total_frames + 1) if not (frames_dir / f"frame_{f:04d}.png").is_file()]
    if missing:
        raise RuntimeError(f"Missing {len(missing)} PNG frames in {frames_dir}. First 10: {missing[:10]}")

    words = json.loads(words_path.read_text(encoding="utf-8"))
    chunks = build_subtitle_chunks(words, max_words=3)

    # Pre-build frame -> (chunk_idx, active_word_idx) timeline map
    frame_map: list[tuple[int, int] | None] = [None] * total_frames
    for c_idx, ch in enumerate(chunks):
        for w_idx, w in enumerate(ch):
            st = float(w["start"])
            en = float(ch[w_idx + 1]["start"]) if w_idx + 1 < len(ch) else (float(w["end"]) + 0.14)
            f0 = max(0, int(round(st * args.fps)))
            f1 = min(total_frames, int(round(en * args.fps)))
            for fr in range(f0, f1):
                frame_map[fr] = (c_idx, w_idx)

    # Cache every unique subtitle state so encoding runs at maximum speed
    empty_bytes = bytes(STRIP_W * STRIP_H * 4)
    strip_cache: dict[tuple[int, int], bytes] = {}
    for key in set(k for k in frame_map if k is not None):
        c_idx, w_idx = key
        strip_cache[key] = render_karaoke_strip(chunks[c_idx], w_idx, font_path, accent_rgba)

    wm_tmp: Path | None = None
    try:
        cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-framerate",
            str(args.fps),
            "-i",
            str(frames_dir / "frame_%04d.png"),
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{STRIP_W}x{STRIP_H}",
            "-r",
            str(args.fps),
            "-i",
            "pipe:0",
            "-i",
            str(audio_path),
        ]

        if args.watermark.strip():
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                wm_tmp = Path(tf.name)
            build_watermark_png(args.watermark.strip(), font_path, wm_tmp)
            cmd += ["-i", str(wm_tmp)]
            fc = (
                f"[0:v][1:v]overlay=0:{STRIP_Y}:format=auto[vsub];"
                f"[vsub][3:v]overlay=0:{WATERMARK_Y - 50}:format=auto,format=yuv420p[vout]"
            )
        else:
            fc = f"[0:v][1:v]overlay=0:{STRIP_Y}:format=auto,format=yuv420p[vout]"

        cmd += [
            "-filter_complex",
            fc,
            "-map",
            "[vout]",
            "-map",
            "2:a:0",
            "-frames:v",
            str(total_frames),
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-preset",
            args.preset,
            "-crf",
            str(args.crf),
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-colorspace",
            "bt709",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            "-shortest",
            str(out_mp4),
        ]

        print(
            f"[compose_final] Encoding {total_frames} frames ({total_frames / args.fps:.2f}s) | "
            f"font={Path(font_path).name} | accent={args.accent} | watermark={args.watermark.strip() or 'none'}"
        )
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        assert proc.stdin is not None
        for fr in range(total_frames):
            key = frame_map[fr]
            proc.stdin.write(strip_cache[key] if key is not None else empty_bytes)
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"FFmpeg compose_final exited with code {ret}")
        print(f"[compose_final] DONE -> {out_mp4} ({out_mp4.stat().st_size / 1e6:.2f} MB)")
    finally:
        if wm_tmp is not None:
            wm_tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
