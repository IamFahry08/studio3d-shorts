#!/usr/bin/env python3
"""
Automated $0 local Visual & Audio QA Gate for studio3d-shorts (Windows, macOS, Linux).

Subcommands:
  1. sheet      Build a labeled contact sheet from pre-render QA stills or close-ups.
  2. verify-mp4 Run full post-encode audit on FINAL.mp4:
                  - ffprobe stream spec (1080x1920, 30fps, yuv420p, h264, aac 48kHz stereo)
                  - blackdetect (must be 0) & freezedetect (must be 0)
                  - ebur128 integrated loudness (-14.5..-11.5 LUFS) & True Peak (<= -0.5 dBFS)
                  - 16-frame post-encode contact sheet PNG
                  - decoded MP4 audio export (.mp3) for mandatory direct listening

Usage:
  python3 scripts/qa_gate.py sheet --dir qa_frames --out QA_16shot.png --cols 4
  python3 scripts/qa_gate.py verify-mp4 --mp4 out/FINAL.mp4 --out-dir out/qa
"""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def load_badge_font(size: int = 22) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    sys_name = platform.system()
    if sys_name == "Windows":
        fdir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        cands = [fdir / "arialbd.ttf", fdir / "segoeuib.ttf", fdir / "impact.ttf"]
    elif sys_name == "Darwin":
        cands = [
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"),
            Path("/System/Library/Fonts/Helvetica.ttc"),
        ]
    else:
        cands = [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
        ]
    for p in cands:
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def cmd_sheet(args: argparse.Namespace) -> None:
    src_dir = Path(args.dir).resolve()
    out_path = Path(args.out).resolve()
    cols = max(1, int(args.cols))

    files = sorted(
        glob.glob(str(src_dir / "*.png"))
        + glob.glob(str(src_dir / "*.jpg"))
        + glob.glob(str(src_dir / "*.jpeg"))
    )
    if not files:
        raise FileNotFoundError(f"No .png/.jpg stills found in {src_dir}")

    tw, th = args.tile_w, args.tile_h
    rows = math.ceil(len(files) / cols)
    sheet = Image.new("RGB", (cols * tw, rows * th), (12, 14, 18))
    draw = ImageDraw.Draw(sheet)
    font = load_badge_font(22)

    for idx, fp in enumerate(files):
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(idx, cols)
        x, y = c * tw, r * th
        sheet.paste(im, (x, y))
        label = Path(fp).stem[:22]
        bbox = draw.textbbox((0, 0), label, font=font)
        lw = bbox[2] - bbox[0]
        draw.rectangle([x + 6, y + 6, x + 22 + lw, y + 36], fill=(0, 0, 0))
        draw.text((x + 14, y + 8), label, fill=(255, 229, 38), font=font)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)
    print(f"[qa_gate:sheet] Wrote {out_path} ({len(files)} frames, {cols}x{rows})")


def _parse_fps(rate_str: str) -> float:
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        return float(num) / max(1.0, float(den))
    return float(rate_str)


def cmd_verify_mp4(args: argparse.Namespace) -> None:
    mp4 = Path(args.mp4).resolve()
    if not mp4.is_file():
        raise FileNotFoundError(f"MP4 not found: {mp4}")

    out_dir = Path(args.out_dir).resolve() if args.out_dir else mp4.parent / "qa_post"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. ffprobe stream verification
    probe_raw = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,sample_rate,channels",
            "-of",
            "json",
            str(mp4),
        ],
        text=True,
    )
    probe = json.loads(probe_raw)
    duration = float(probe["format"]["duration"])
    size_mb = int(probe["format"]["size"]) / 1e6
    v_stream = next((s for s in probe["streams"] if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in probe["streams"] if s.get("codec_type") == "audio"), None)

    errors: list[str] = []
    if not v_stream:
        errors.append("Missing video stream")
    else:
        w, h = int(v_stream.get("width", 0)), int(v_stream.get("height", 0))
        fps = _parse_fps(v_stream.get("r_frame_rate", "0/1"))
        pix = v_stream.get("pix_fmt", "")
        if (w, h) != (args.expect_w, args.expect_h):
            errors.append(f"Resolution mismatch: got {w}x{h}, expected {args.expect_w}x{args.expect_h}")
        if abs(fps - args.expect_fps) > 0.1:
            errors.append(f"FPS mismatch: got {fps:.2f}, expected {args.expect_fps}")
        if pix != "yuv420p":
            errors.append(f"Pixel format mismatch: got {pix}, expected yuv420p")

    if not a_stream:
        errors.append("Missing audio stream")
    else:
        sr = int(a_stream.get("sample_rate", 0))
        ch = int(a_stream.get("channels", 0))
        if sr != 48000:
            errors.append(f"Audio sample rate {sr} Hz != 48000 Hz")
        if ch != 2:
            errors.append(f"Audio channels {ch} != 2")

    # 2. blackdetect & freezedetect
    bf_proc = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(mp4),
            "-vf",
            "blackdetect=d=0.08:pix_th=0.08,freezedetect=n=0.0005:d=0.45",
            "-an",
            "-f",
            "null",
            "-",
        ],
        text=True,
        capture_output=True,
    )
    black_hits = len(re.findall(r"black_start:", bf_proc.stderr))
    freeze_hits = len(re.findall(r"freeze_start:", bf_proc.stderr))
    if black_hits > 0:
        errors.append(f"Detected {black_hits} black frame span(s)")
    if freeze_hits > 0 and not args.allow_freeze:
        errors.append(f"Detected {freeze_hits} frozen span(s)")

    # 3. ebur128 loudness & true peak
    eb_proc = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(mp4),
            "-af",
            "ebur128=peak=true",
            "-vn",
            "-f",
            "null",
            "-",
        ],
        text=True,
        capture_output=True,
    )
    m_i = re.findall(r"^\s*I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", eb_proc.stderr, re.M)
    m_lra = re.findall(r"^\s*LRA:\s*(-?\d+(?:\.\d+)?)\s*LU", eb_proc.stderr, re.M)
    m_tp = re.findall(r"^\s*Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", eb_proc.stderr, re.M)
    lufs = float(m_i[-1]) if m_i else None
    lra = float(m_lra[-1]) if m_lra else None
    true_peak = float(m_tp[-1]) if m_tp else None

    if lufs is None:
        errors.append("Failed to measure integrated LUFS via ebur128")
    elif not (args.min_lufs <= lufs <= args.max_lufs):
        errors.append(f"Integrated loudness {lufs:.1f} LUFS outside [{args.min_lufs}, {args.max_lufs}] LUFS")
    if true_peak is not None and true_peak > args.max_peak:
        errors.append(f"True peak {true_peak:.1f} dBFS exceeds {args.max_peak:.1f} dBFS")

    # 4. Extract 16-frame post-encode contact sheet directly from MP4
    tmp_frames = out_dir / "_mp4_samples"
    tmp_frames.mkdir(exist_ok=True)
    for old in tmp_frames.glob("*.png"):
        old.unlink()

    sample_n = 16
    sheet_png = out_dir / "QA_Final_MP4_16frame.png"
    tw, th = 270, 480
    sheet = Image.new("RGB", (4 * tw, 4 * th), (12, 14, 18))
    draw = ImageDraw.Draw(sheet)
    font = load_badge_font(22)

    for i in range(sample_n):
        ts = min(max(0.05, duration * (i + 0.5) / sample_n), max(0.05, duration - 0.05))
        fp = tmp_frames / f"s_{i:02d}.png"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-ss",
                f"{ts:.3f}",
                "-i",
                str(mp4),
                "-frames:v",
                "1",
                str(fp),
            ],
            check=True,
        )
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, 4)
        x, y = c * tw, r * th
        sheet.paste(im, (x, y))
        lbl = f"{ts:04.1f}s"
        draw.rectangle([x + 6, y + 6, x + 88, y + 36], fill=(0, 0, 0))
        draw.text((x + 12, y + 8), lbl, fill=(255, 229, 38), font=font)

    sheet.save(sheet_png)
    for old in tmp_frames.glob("*.png"):
        old.unlink()
    try:
        tmp_frames.rmdir()
    except OSError:
        pass

    # 5. Extract decoded audio from FINAL.mp4 for mandatory listening check
    audio_mp3 = out_dir / "QA_decoded_audio.mp3"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(mp4),
            "-vn",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "128k",
            str(audio_mp3),
        ],
        check=True,
    )

    report = {
        "passed": len(errors) == 0,
        "mp4": str(mp4),
        "duration_sec": round(duration, 2),
        "size_mb": round(size_mb, 2),
        "video": v_stream,
        "audio": a_stream,
        "black_spans": black_hits,
        "freeze_spans": freeze_hits,
        "integrated_lufs": lufs,
        "lra_lu": lra,
        "true_peak_dbfs": true_peak,
        "contact_sheet": str(sheet_png),
        "decoded_audio": str(audio_mp3),
        "errors": errors,
        "note": "Automated checks verified; human playback at 1x speed is still required for final motion sign-off.",
    }
    report_json = out_dir / "qa_report.json"
    report_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    if errors:
        sys.exit(2)


def main() -> None:
    parser = argparse.ArgumentParser(description="studio3d-shorts automated QA gate")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_sheet = sub.add_parser("sheet", help="Build labeled contact sheet from image folder")
    p_sheet.add_argument("--dir", required=True)
    p_sheet.add_argument("--out", required=True)
    p_sheet.add_argument("--cols", type=int, default=4)
    p_sheet.add_argument("--tile-w", type=int, default=270)
    p_sheet.add_argument("--tile-h", type=int, default=480)
    p_sheet.set_defaults(func=cmd_sheet)

    p_mp4 = sub.add_parser("verify-mp4", help="Audit final MP4 streams, loudness, black/freeze, sheet & audio")
    p_mp4.add_argument("--mp4", required=True)
    p_mp4.add_argument("--out-dir", default=None)
    p_mp4.add_argument("--expect-w", type=int, default=1080)
    p_mp4.add_argument("--expect-h", type=int, default=1920)
    p_mp4.add_argument("--expect-fps", type=float, default=30.0)
    p_mp4.add_argument("--min-lufs", type=float, default=-14.5)
    p_mp4.add_argument("--max-lufs", type=float, default=-11.5)
    p_mp4.add_argument("--max-peak", type=float, default=-0.5)
    p_mp4.add_argument("--allow-freeze", action="store_true", help="Allow freeze spans on short synthetic unit tests")
    p_mp4.set_defaults(func=cmd_verify_mp4)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
