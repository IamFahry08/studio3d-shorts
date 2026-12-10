#!/usr/bin/env python3
"""
Deterministic Broadcast Audio Masterer for studio3d-shorts (Windows, macOS, Linux).

Hardened against every real production audio trap:
  1. Uses sample-accurate `atrim=start=...:end=...,asetpts=PTS-STARTPTS` strictly BEFORE
     `atempo` (eliminates MP3 seek drift and post-tempo truncation).
  2. Never passes `afade=t=out` without `st=` to FFmpeg (all fades happen in NumPy).
  3. Enforces a mandatory VO RMS sanity guard (`vo_rms < 0.03 -> RuntimeError`) so
     silent/muted voiceovers can NEVER slip through to final encode.
  4. Synthesizes an upbeat 122 BPM inquisitive studio marimba/bass BGM with smooth
     RMS sidechain ducking and automatic -24 dB punchline pockets.
  5. Masters via 2-pass FFmpeg loudnorm to broadcast -12.8 LUFS / -1.0 dBTP.

Usage:
  python3 templates/audio/master_mix.py --plan mix_plan.json --out-dir audio
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 48000
DEFAULT_FPS = 30
TARGET_LUFS = -12.8
TARGET_TP = -1.0
TARGET_LRA = 4.0
MIN_VO_RMS = 0.03


def read_wav_f32(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        n = wf.getnframes()
        raw = wf.readframes(n)
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if ch == 2:
        return arr.reshape(-1, 2)
    return np.stack([arr, arr], axis=-1)


def write_wav_s16(path: Path, arr: np.ndarray, sr: int = SR) -> None:
    pcm = np.clip(arr * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def decode_audio_clip(path: Path, trim_sec: float | None = None, tempo: float = 1.0) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        af_parts: list[str] = []
        if trim_sec is not None:
            af_parts.append(f"atrim=start=0.000:end={trim_sec:.3f},asetpts=PTS-STARTPTS")
        if abs(tempo - 1.0) > 1e-4:
            af_parts.append(f"atempo={tempo:.4f}")
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(path)]
        if af_parts:
            cmd += ["-af", ",".join(af_parts)]
        cmd += ["-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(tmp)]
        subprocess.run(cmd, check=True)
        return read_wav_f32(tmp)
    finally:
        tmp.unlink(missing_ok=True)


def slice_vo_segment(vo_raw: Path, raw_start: float, raw_end: float, tempo: float) -> np.ndarray:
    """Sample-accurate PCM trim strictly BEFORE atempo + crisp voice presence EQ."""
    if raw_end <= raw_start:
        raise ValueError(f"Invalid VO slice: raw_end ({raw_end}) <= raw_start ({raw_start})")
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        af = (
            f"atrim=start={raw_start:.3f}:end={raw_end:.3f},asetpts=PTS-STARTPTS,"
            f"atempo={tempo:.4f},"
            f"highpass=f=85,equalizer=f=3200:t=q:w=1.2:g=2.2,"
            f"acompressor=threshold=-16dB:ratio=3:attack=5:release=60"
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-v",
                "error",
                "-i",
                str(vo_raw),
                "-af",
                af,
                "-ar",
                str(SR),
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(tmp),
            ],
            check=True,
        )
        return read_wav_f32(tmp)
    finally:
        tmp.unlink(missing_ok=True)


def add_clip(
    buf: np.ndarray,
    clip: np.ndarray,
    start_sec: float,
    gain: float = 1.0,
    fade_in: float = 0.008,
    fade_out: float = 0.025,
) -> None:
    c = clip.copy() * gain
    n = len(c)
    if n == 0:
        return
    fi = min(int(fade_in * SR), n // 3)
    fo = min(int(fade_out * SR), n // 3)
    if fi > 1:
        c[:fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)[:, None]
    if fo > 1:
        c[-fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)[:, None]
    i0 = max(0, int(round(start_sec * SR)))
    i1 = min(len(buf), i0 + n)
    if i1 > i0:
        buf[i0:i1] += c[: i1 - i0]


def synthesize_studio_bgm(total_sec: float, drop_windows: list[tuple[float, float]]) -> np.ndarray:
    """
    Upbeat 122 BPM inquisitive studio science marimba + muted bass BGM.
    Automatically drops by -24 dB inside every punchline/meme window.
    """
    n_tot = int(round(total_sec * SR))
    t = np.arange(n_tot, dtype=np.float32) / SR
    bpm = 122.0
    beat = 60.0 / bpm
    step = beat / 2.0

    chords = [
        [261.63, 329.63, 392.00, 523.25],  # C
        [293.66, 392.00, 493.88, 587.33],  # G
        [220.00, 261.63, 329.63, 440.00],  # Am
        [174.61, 220.00, 261.63, 349.23],  # F
    ]
    arp = [0, 2, 1, 3, 2, 3, 1, 2]
    bgm_l = np.zeros(n_tot, dtype=np.float32)
    bgm_r = np.zeros(n_tot, dtype=np.float32)

    total_steps = int(math.ceil(total_sec / step))
    for s_idx in range(total_steps):
        st = s_idx * step
        chord = chords[(s_idx // 8) % len(chords)]
        freq = chord[arp[s_idx % len(arp)]]
        i0 = int(round(st * SR))
        dur = min(int(0.24 * SR), n_tot - i0)
        if dur <= 0:
            break
        lt = np.arange(dur, dtype=np.float32) / SR
        env = np.exp(-lt * 13.5) * (1.0 - np.exp(-lt * 260.0))
        note = (0.72 * np.sin(2.0 * math.pi * freq * lt) + 0.28 * np.sin(2.0 * math.pi * (freq * 2.0) * lt)) * env
        pan = 0.5 + (0.14 if s_idx % 2 == 0 else -0.14)
        bgm_l[i0 : i0 + dur] += note * (1.0 - pan) * 0.24
        bgm_r[i0 : i0 + dur] += note * pan * 0.24

        # Subtle muted bass on every bar downbeat & beat 3
        if s_idx % 4 == 0:
            bdur = min(int(0.32 * SR), n_tot - i0)
            blt = np.arange(bdur, dtype=np.float32) / SR
            benv = np.exp(-blt * 7.5) * (1.0 - np.exp(-blt * 160.0))
            bass = np.sin(2.0 * math.pi * (chord[0] * 0.5) * blt) * benv * 0.22
            bgm_l[i0 : i0 + bdur] += bass
            bgm_r[i0 : i0 + bdur] += bass

    bgm = np.stack([bgm_l, bgm_r], axis=-1)

    # Apply -24 dB smooth drop pockets on meme/punchline beats
    env_mask = np.ones(n_tot, dtype=np.float32)
    ramp_n = int(0.06 * SR)
    for w_start, w_end in drop_windows:
        a = max(0, int(round(w_start * SR)))
        b = min(n_tot, int(round(w_end * SR)))
        if b <= a:
            continue
        env_mask[a:b] = 0.06
        r0 = max(0, a - ramp_n)
        if a > r0:
            env_mask[r0:a] = np.minimum(env_mask[r0:a], np.linspace(1.0, 0.06, a - r0, dtype=np.float32))
        r1 = min(n_tot, b + ramp_n)
        if r1 > b:
            env_mask[b:r1] = np.minimum(env_mask[b:r1], np.linspace(0.06, 1.0, r1 - b, dtype=np.float32))

    # Gentle fade-out on final 0.5s
    tail_n = min(int(0.50 * SR), n_tot)
    env_mask[-tail_n:] *= np.linspace(1.0, 0.0, tail_n, dtype=np.float32)
    bgm *= env_mask[:, None]
    return bgm


def apply_vo_sidechain(bgm: np.ndarray, vo: np.ndarray, duck_gain: float = 0.34) -> np.ndarray:
    """Smooth RMS sidechain ducking so BGM stays lively between phrases and tucks under VO."""
    vo_mono = np.mean(np.abs(vo), axis=1)
    win = int(0.08 * SR)
    kernel = np.ones(win, dtype=np.float32) / win
    env = np.convolve(vo_mono, kernel, mode="same")
    speech = np.clip((env - 0.008) / 0.035, 0.0, 1.0)
    gain = 1.0 - speech * (1.0 - duck_gain)
    return bgm * gain[:, None]


def two_pass_loudnorm(in_wav: Path, out_wav: Path, target_i: float = TARGET_LUFS, target_tp: float = TARGET_TP) -> dict:
    p1 = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(in_wav),
            "-af",
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={TARGET_LRA}:print_format=json",
            "-f",
            "null",
            "-",
        ],
        text=True,
        capture_output=True,
        check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    if not m:
        raise RuntimeError("Failed to parse loudnorm pass-1 JSON stats.")
    stats = json.loads(m.group(0))

    af = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={TARGET_LRA}:linear=true:"
        f"measured_I={stats['input_i']}:measured_LRA={stats['input_lra']}:"
        f"measured_TP={stats['input_tp']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(in_wav),
            "-af",
            af,
            "-ar",
            str(SR),
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(out_wav),
        ],
        check=True,
    )
    return stats


def main() -> None:
    p = argparse.ArgumentParser(description="Deterministic studio3d-shorts broadcast audio masterer")
    p.add_argument("--plan", type=Path, required=True, help="Path to mix_plan.json")
    p.add_argument("--out-dir", type=Path, required=True, help="Directory for master_mix.wav & words_final.json")
    args = p.parse_args()

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    vo_raw = Path(plan["vo_raw"]).resolve()
    words_raw_path = Path(plan["words_raw"]).resolve()
    words_raw = json.loads(words_raw_path.read_text(encoding="utf-8"))
    fps = int(plan.get("fps", DEFAULT_FPS))
    tempo = float(plan.get("tempo", 1.15))
    segments = plan["segments"]

    # Pass 1: slice VO segments and remap word timestamps accurately
    cursor = float(plan.get("lead_in_sec", 0.10))
    vo_clips = []
    words_final = []
    beats = []
    drop_windows: list[tuple[float, float]] = []

    for seg in segments:
        s0 = float(seg["raw_start"])
        s1 = float(seg["raw_end"])
        seg_tempo = float(seg.get("tempo", tempo))
        clip = slice_vo_segment(vo_raw, s0, s1, tempo=seg_tempo)
        clip_dur = len(clip) / SR
        act_start = cursor
        act_end = act_start + clip_dur
        vo_clips.append((clip, act_start))

        for w in words_raw:
            ws, we = float(w["start"]), float(w["end"])
            if we > s0 + 0.005 and ws < s1 - 0.005:
                mapped_s = act_start + max(0.0, ws - s0) / seg_tempo
                mapped_e = act_start + max(0.02, min(s1, we) - s0) / seg_tempo
                words_final.append(
                    {
                        "text": w["text"].strip(),
                        "start": round(mapped_s, 3),
                        "end": round(max(mapped_s + 0.04, mapped_e), 3),
                        "act": seg["id"],
                    }
                )

        gap_after = float(seg.get("gap_after", 0.35))
        if seg.get("meme_drop", False) and gap_after > 0.20:
            drop_windows.append((act_end + 0.08, act_end + gap_after - 0.04))

        beats.append(
            {
                "id": seg["id"],
                "start_sec": round(act_start, 3),
                "end_sec": round(act_end, 3),
                "start_frame": int(round(act_start * fps)) + 1,
                "end_frame": int(round(act_end * fps)) + 1,
                "gap_after": gap_after,
            }
        )
        cursor = act_end + gap_after

    total_sec = float(plan.get("total_sec", round(cursor + 0.40, 2)))
    total_frames = int(round(total_sec * fps))
    n_tot = int(round(total_sec * SR))

    vo_buf = np.zeros((n_tot, 2), dtype=np.float32)
    for clip, st in vo_clips:
        add_clip(vo_buf, clip, st, gain=1.0)

    # CRITICAL VO RMS SANITY GUARD (prevents silent-VO regressions)
    vo_rms = float(np.sqrt(np.mean(vo_buf ** 2)))
    print(f"[master_mix] VO RMS = {vo_rms:.4f} (guard threshold >= {MIN_VO_RMS:.3f})")
    if vo_rms < MIN_VO_RMS:
        raise RuntimeError(
            f"VO RMS guard FAILED ({vo_rms:.4f} < {MIN_VO_RMS:.3f})! Check raw_start/raw_end slices and source audio level."
        )

    # BGM (custom file or built-in procedural studio BGM)
    bgm_file = plan.get("bgm_file")
    if bgm_file and Path(bgm_file).is_file():
        bgm_raw = decode_audio_clip(Path(bgm_file).resolve(), trim_sec=total_sec)
        bgm_buf = np.zeros((n_tot, 2), dtype=np.float32)
        add_clip(bgm_buf, bgm_raw, 0.0, gain=float(plan.get("bgm_gain", 0.28)), fade_in=0.1, fade_out=0.5)
    else:
        bgm_buf = synthesize_studio_bgm(total_sec, drop_windows) * float(plan.get("bgm_gain", 0.42))

    bgm_ducked = apply_vo_sidechain(bgm_buf, vo_buf, duck_gain=0.34)

    # Optional Foley & Meme SFX events
    sfx_buf = np.zeros((n_tot, 2), dtype=np.float32)
    for ev in plan.get("sfx_events", []):
        fp = Path(ev["file"]).resolve()
        if not fp.is_file():
            raise FileNotFoundError(f"SFX event file not found: {fp}")
        clip = decode_audio_clip(fp, trim_sec=ev.get("max_sec"))
        add_clip(sfx_buf, clip, float(ev["start_sec"]), gain=float(ev.get("gain", 0.75)))

    mix_raw = vo_buf * 0.96 + bgm_ducked + sfx_buf
    peak = float(np.max(np.abs(mix_raw)))
    if peak > 0.95:
        mix_raw *= 0.92 / peak

    pre_wav = out_dir / "_mix_pre_norm.wav"
    master_wav = out_dir / "master_mix.wav"
    write_wav_s16(pre_wav, mix_raw, SR)
    two_pass_loudnorm(pre_wav, master_wav)
    pre_wav.unlink(missing_ok=True)

    (out_dir / "words_final.json").write_text(json.dumps(words_final, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "timeline_beats.json").write_text(
        json.dumps({"fps": fps, "total_sec": total_sec, "total_frames": total_frames, "beats": beats}, indent=2),
        encoding="utf-8",
    )
    print(f"[master_mix] DONE -> {master_wav} ({total_sec:.2f}s / {total_frames} frames, {len(words_final)} words)")


if __name__ == "__main__":
    main()
