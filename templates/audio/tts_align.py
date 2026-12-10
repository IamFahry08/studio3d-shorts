#!/usr/bin/env python3
"""
Modular Voiceover & Word-Level Timestamp Adapter for studio3d-shorts.

Supports 3 interchangeable providers that all output the exact same contract:
  - <out-dir>/vo_raw.wav       (48 kHz mono/stereo clean audio)
  - <out-dir>/words_raw.json   ([{"text": "...", "start": 0.00, "end": 0.34}, ...])

Providers:
  1. elevenlabs : Reads ELEVENLABS_API_KEY from env (never hardcoded). Supports
                  --estimate-only so users confirm character spend before billing.
  2. local      : Bring-Your-Own-Voice (.wav/.mp3) aligned via `uv run --with faster-whisper`.
  3. edge       : $0 free neural TTS via `uv run --with edge-tts` (EN & ID voices) +
                  word alignment via `uv run --with faster-whisper`.

Usage:
  python3 templates/audio/tts_align.py --provider edge --lang en --script script.txt --out-dir audio
  python3 templates/audio/tts_align.py --provider local --audio my_vo.wav --lang id --out-dir audio
  python3 templates/audio/tts_align.py --provider elevenlabs --voice <id> --script script.txt --estimate-only
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

DEFAULT_EDGE_VOICES = {
    "en": "en-US-AndrewMultilingualNeural",
    "id": "id-ID-ArdiNeural",
}


def _require_bin(name: str) -> str:
    hit = shutil.which(name)
    if not hit:
        raise RuntimeError(f"Required binary '{name}' not found on PATH. Run scripts/env_check.py first.")
    return hit


def normalize_to_wav(src: Path, dst: Path) -> None:
    _require_bin("ffmpeg")
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(src),
            "-ar",
            "48000",
            "-ac",
            "2",
            "-c:a",
            "pcm_s16le",
            str(dst),
        ],
        check=True,
    )


def align_with_faster_whisper(audio_path: Path, out_json: Path, lang: str | None) -> list[dict]:
    uv_bin = _require_bin("uv")
    helper = (
        "import json, sys; "
        "from faster_whisper import WhisperModel; "
        "model = WhisperModel('base', device='cpu', compute_type='int8'); "
        "lang = sys.argv[3] if sys.argv[3] != 'auto' else None; "
        "segs, _ = model.transcribe(sys.argv[1], language=lang, word_timestamps=True); "
        "words = [{'text': w.word.strip(), 'start': round(float(w.start), 3), 'end': round(float(w.end), 3)} "
        "for s in segs for w in (s.words or []) if w.word.strip()]; "
        "open(sys.argv[2], 'w', encoding='utf-8').write(json.dumps(words, indent=2, ensure_ascii=False))"
    )
    subprocess.run(
        [
            uv_bin,
            "run",
            "--with",
            "faster-whisper",
            "python",
            "-c",
            helper,
            str(audio_path),
            str(out_json),
            lang or "auto",
        ],
        check=True,
    )
    return json.loads(out_json.read_text(encoding="utf-8"))


def generate_edge_tts(script_text: str, voice: str, out_mp3: Path) -> None:
    uv_bin = _require_bin("uv")
    subprocess.run(
        [
            uv_bin,
            "run",
            "--with",
            "edge-tts",
            "edge-tts",
            "--voice",
            voice,
            "--text",
            script_text,
            "--write-media",
            str(out_mp3),
        ],
        check=True,
    )


def generate_elevenlabs_tts(script_text: str, voice_id: str, model_id: str, out_mp3: Path) -> None:
    api_key = os.environ.get("ELEVENLABS_API_KEY")
    if not api_key:
        raise RuntimeError(
            "ELEVENLABS_API_KEY is not set in environment. Export it locally or use ElevenLabs MCP / --provider local / --provider edge."
        )
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    payload = json.dumps(
        {
            "text": script_text,
            "model_id": model_id,
            "voice_settings": {"stability": 0.45, "similarity_boost": 0.78},
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "audio/mpeg",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        out_mp3.write_bytes(resp.read())


def main() -> None:
    p = argparse.ArgumentParser(description="Modular VO generation & word alignment")
    p.add_argument("--provider", choices=("elevenlabs", "local", "edge"), required=True)
    p.add_argument("--script", type=Path, default=None, help="UTF-8 narration text file")
    p.add_argument("--audio", type=Path, default=None, help="Existing audio file for --provider local")
    p.add_argument("--lang", choices=("en", "id", "auto"), default="auto")
    p.add_argument("--voice", default=None, help="Voice ID (ElevenLabs) or neural voice name (Edge-TTS)")
    p.add_argument("--model-id", default="eleven_multilingual_v2", help="ElevenLabs model ID")
    p.add_argument("--out-dir", type=Path, default=Path("audio"))
    p.add_argument("--estimate-only", action="store_true", help="Print character estimate without calling paid APIs")
    args = p.parse_args()

    out_dir = args.out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    out_wav = out_dir / "vo_raw.wav"
    out_words = out_dir / "words_raw.json"

    if args.provider in ("elevenlabs", "edge"):
        if not args.script or not args.script.is_file():
            raise FileNotFoundError("--script <path> is required for elevenlabs and edge providers.")
        text = args.script.read_text(encoding="utf-8").strip()
        char_count = len(text)
        word_count = len(text.split())
        print(f"[tts_align] Script loaded: {word_count} words, {char_count} characters")
        if args.estimate_only:
            print(
                json.dumps(
                    {
                        "provider": args.provider,
                        "characters": char_count,
                        "words": word_count,
                        "estimated_credits": char_count if args.provider == "elevenlabs" else 0,
                        "action": "estimate_only (no network request sent)",
                    },
                    indent=2,
                )
            )
            return

        tmp_mp3 = out_dir / "_vo_download.mp3"
        if args.provider == "edge":
            voice = args.voice or DEFAULT_EDGE_VOICES.get(args.lang, DEFAULT_EDGE_VOICES["en"])
            print(f"[tts_align] Generating free Edge-TTS ({voice})...")
            generate_edge_tts(text, voice, tmp_mp3)
        else:
            if not args.voice:
                raise ValueError("--voice <elevenlabs_voice_id> is required for --provider elevenlabs.")
            print(f"[tts_align] Generating ElevenLabs TTS (voice={args.voice}, model={args.model_id})...")
            generate_elevenlabs_tts(text, args.voice, args.model_id, tmp_mp3)
        normalize_to_wav(tmp_mp3, out_wav)
        tmp_mp3.unlink(missing_ok=True)
    else:
        if not args.audio or not args.audio.is_file():
            raise FileNotFoundError("--audio <path> is required for --provider local.")
        normalize_to_wav(args.audio.resolve(), out_wav)

    print("[tts_align] Running word-level alignment via faster-whisper...")
    words = align_with_faster_whisper(out_wav, out_words, None if args.lang == "auto" else args.lang)
    print(f"[tts_align] DONE: {len(words)} aligned words -> {out_words}")


if __name__ == "__main__":
    main()
