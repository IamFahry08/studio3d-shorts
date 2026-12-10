#!/usr/bin/env python3
"""
Cross-platform preflight environment doctor for studio3d-shorts (Windows, macOS, Linux).

Run this BEFORE generating any scene or audio code so the agent knows the exact
Blender binary, GPU render profile, FFmpeg capabilities, system fonts, and TTS paths.

Usage:
  python3 scripts/env_check.py
  python3 scripts/env_check.py --json
"""
from __future__ import annotations

import glob
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Tuple


def find_blender() -> str | None:
    env_bin = os.environ.get("BLENDER_BIN") or os.environ.get("BLENDER_EXE")
    if env_bin and Path(env_bin).is_file():
        return str(Path(env_bin).resolve())

    hit = shutil.which("blender")
    if hit:
        return hit

    sys_name = platform.system()
    candidates: list[str] = []
    if sys_name == "Windows":
        for root in (
            os.environ.get("ProgramFiles", r"C:\Program Files"),
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"),
        ):
            if root:
                candidates.extend(
                    sorted(
                        glob.glob(os.path.join(root, "Blender Foundation", "Blender*", "blender.exe")),
                        reverse=True,
                    )
                )
    elif sys_name == "Darwin":
        candidates.extend(
            [
                "/Applications/Blender.app/Contents/MacOS/Blender",
                "/opt/homebrew/bin/blender",
                "/usr/local/bin/blender",
            ]
        )
    else:
        candidates.extend(
            [
                "/usr/bin/blender",
                "/usr/local/bin/blender",
                "/snap/bin/blender",
                str(Path.home() / ".local" / "bin" / "blender"),
            ]
        )

    for c in candidates:
        if Path(c).is_file():
            return c
    return None


def get_blender_version(blender_bin: str | None) -> Tuple[str | None, bool]:
    if not blender_bin:
        return None, False
    try:
        out = subprocess.check_output(
            [blender_bin, "--version"],
            text=True,
            stderr=subprocess.STDOUT,
            timeout=15,
        )
        m = re.search(r"Blender\s+(\d+)\.(\d+)(?:\.(\d+))?", out)
        if not m:
            return out.splitlines()[0].strip(), False
        major, minor = int(m.group(1)), int(m.group(2))
        patch = int(m.group(3)) if m.group(3) else 0
        ver_str = f"{major}.{minor}.{patch}"
        ok = (major > 5) or (major == 5 and minor >= 1)
        return ver_str, ok
    except Exception:
        return None, False


def detect_gpu_and_profile() -> dict:
    sys_name = platform.system()
    machine = platform.machine().lower()

    # 1. NVIDIA GPU via nvidia-smi
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            out = subprocess.check_output(
                [nvidia_smi, "--query-gpu=name,memory.total", "--format=csv,noheader"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=8,
            ).strip()
            if out:
                gpus = [line.strip() for line in out.splitlines() if line.strip()]
                return {
                    "vendor": "NVIDIA",
                    "devices": gpus,
                    "recommended_profile": "cycles-gpu",
                    "notes": "Cycles OptiX/CUDA GPU recommended (48 spp + OpenImageDenoise).",
                }
        except Exception:
            pass

    # 2. Apple Silicon Metal
    if sys_name == "Darwin" and ("arm64" in machine or "aarch64" in machine):
        chip = "Apple Silicon"
        try:
            chip = subprocess.check_output(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=5,
            ).strip() or chip
        except Exception:
            pass
        return {
            "vendor": "Apple",
            "devices": [chip],
            "recommended_profile": "cycles-gpu",
            "notes": "Cycles Metal supported; use eevee-calibrated or Colab OptiX if faster turnaround is needed.",
        }

    # 3. AMD ROCm / HIP probe on Linux
    if sys_name == "Linux" and shutil.which("rocminfo"):
        return {
            "vendor": "AMD",
            "devices": ["ROCm/HIP GPU"],
            "recommended_profile": "cycles-gpu",
            "notes": "Cycles HIP supported if GPU generation is supported by Blender 5.x.",
        }

    return {
        "vendor": "Unknown/Integrated",
        "devices": [],
        "recommended_profile": "eevee-calibrated",
        "notes": "No dedicated Cycles GPU detected. Use eevee-calibrated locally or templates/render/Blender53_Cycles_OptiX_Colab.ipynb.",
    }


def find_fonts() -> dict[str, str | None]:
    sys_name = platform.system()
    if sys_name == "Windows":
        fdir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        caption_cands = [
            fdir / "arlrdbd.ttf",
            fdir / "arialbd.ttf",
            fdir / "segoeuib.ttf",
            fdir / "ariblk.ttf",
            fdir / "impact.ttf",
        ]
    elif sys_name == "Darwin":
        caption_cands = [
            Path("/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
            Path("/System/Library/Fonts/Supplemental/Verdana Bold.ttf"),
            Path("/System/Library/Fonts/Helvetica.ttc"),
        ]
    else:
        caption_cands = [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"),
            Path("/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
            Path("/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf"),
        ]

    resolved = None
    for p in caption_cands:
        if p.is_file():
            resolved = str(p)
            break
    return {"caption_bold": resolved}


def check_ffmpeg_caps(ffmpeg_bin: str | None) -> dict:
    if not ffmpeg_bin:
        return {"ok": False, "libx264": False, "aac": False, "loudnorm": False, "ebur128": False}
    try:
        enc = subprocess.check_output([ffmpeg_bin, "-hide_banner", "-encoders"], text=True, stderr=subprocess.STDOUT, timeout=10)
        flt = subprocess.check_output([ffmpeg_bin, "-hide_banner", "-filters"], text=True, stderr=subprocess.STDOUT, timeout=10)
        has_x264 = "libx264" in enc
        has_aac = " aac " in enc
        has_loudnorm = "loudnorm" in flt
        has_ebur128 = "ebur128" in flt
        return {
            "ok": has_x264 and has_aac and has_loudnorm and has_ebur128,
            "libx264": has_x264,
            "aac": has_aac,
            "loudnorm": has_loudnorm,
            "ebur128": has_ebur128,
        }
    except Exception:
        return {"ok": False, "libx264": False, "aac": False, "loudnorm": False, "ebur128": False}


def check_mod(name: str) -> bool:
    try:
        __import__(name)
        return True
    except ImportError:
        return False


def install_hints(sys_name: str, missing: list[str]) -> list[str]:
    hints: list[str] = []
    if "blender" in missing:
        if sys_name == "Windows":
            hints.append("Blender 5.1+: winget install BlenderFoundation.Blender")
        elif sys_name == "Darwin":
            hints.append("Blender 5.1+: brew install --cask blender")
        else:
            hints.append("Blender 5.1+: download tarball from blender.org or sudo snap install blender --classic")
    if "ffmpeg" in missing or "ffprobe" in missing:
        if sys_name == "Windows":
            hints.append("FFmpeg: winget install Gyan.FFmpeg")
        elif sys_name == "Darwin":
            hints.append("FFmpeg: brew install ffmpeg")
        else:
            hints.append("FFmpeg: sudo apt install ffmpeg")
    if "numpy" in missing or "pillow" in missing:
        hints.append("Python packages: pip install numpy Pillow")
    if "uv" in missing:
        if sys_name == "Windows":
            hints.append("uv (for free Edge-TTS / faster-whisper): winget install astral-sh.uv")
        elif sys_name == "Darwin":
            hints.append("uv (for free Edge-TTS / faster-whisper): brew install uv")
        else:
            hints.append("uv (for free Edge-TTS / faster-whisper): curl -LsSf https://astral.sh/uv/install.sh | sh")
    return hints


def main() -> None:
    sys_name = platform.system()
    blender_bin = find_blender()
    blender_ver, blender_ver_ok = get_blender_version(blender_bin)
    ffmpeg_bin = shutil.which("ffmpeg")
    ffprobe_bin = shutil.which("ffprobe")
    uv_bin = shutil.which("uv")
    has_numpy = check_mod("numpy")
    has_pillow = check_mod("PIL")
    gpu_info = detect_gpu_and_profile()
    fonts = find_fonts()
    ff_caps = check_ffmpeg_caps(ffmpeg_bin)

    missing_required: list[str] = []
    if not blender_bin or not blender_ver_ok:
        missing_required.append("blender")
    if not ffmpeg_bin or not ff_caps["ok"]:
        missing_required.append("ffmpeg")
    if not ffprobe_bin:
        missing_required.append("ffprobe")
    if not has_numpy:
        missing_required.append("numpy")
    if not has_pillow:
        missing_required.append("pillow")

    optional_missing: list[str] = []
    if not uv_bin:
        optional_missing.append("uv")

    report = {
        "ready": len(missing_required) == 0,
        "os": sys_name,
        "os_release": platform.release(),
        "arch": platform.machine(),
        "python": sys.executable,
        "python_version": platform.python_version(),
        "numpy": has_numpy,
        "pillow": has_pillow,
        "blender_bin": blender_bin,
        "blender_version": blender_ver,
        "blender_version_ok": blender_ver_ok,
        "ffmpeg_bin": ffmpeg_bin,
        "ffprobe_bin": ffprobe_bin,
        "ffmpeg_caps": ff_caps,
        "uv_bin": uv_bin,
        "elevenlabs_api_key_set": bool(os.environ.get("ELEVENLABS_API_KEY")),
        "fonts": fonts,
        "gpu": gpu_info,
        "missing_required": missing_required,
        "missing_optional": optional_missing,
        "install_hints": install_hints(sys_name, missing_required + optional_missing),
    }

    if "--json" in sys.argv:
        print(json.dumps(report, indent=2))
    else:
        print("=== studio3d-shorts Environment Check ===")
        print(f"OS             : {report['os']} {report['os_release']} ({report['arch']})")
        print(f"Python         : {report['python_version']} ({report['python']})")
        print(f"numpy / Pillow : {'OK' if has_numpy else 'MISSING'} / {'OK' if has_pillow else 'MISSING'}")
        print(f"Blender 5.1+   : {blender_ver or 'MISSING'} ({'OK' if blender_ver_ok else 'NEEDS 5.1+'}) -> {blender_bin or 'not found'}")
        print(f"FFmpeg/FFprobe : {'OK' if (ffmpeg_bin and ff_caps['ok']) else 'MISSING'} / {'OK' if ffprobe_bin else 'MISSING'}")
        print(f"uv (optional)  : {'OK' if uv_bin else 'MISSING (needed for faster-whisper / edge-tts)'}")
        print(f"ElevenLabs key : {'SET' if report['elevenlabs_api_key_set'] else 'not set (MCP, BYOV, or Edge-TTS still usable)'}")
        print(f"Caption font   : {fonts['caption_bold'] or 'FALLBACK (pass --font /path/to/Bold.ttf)'}")
        print(f"GPU / Profile  : {gpu_info['vendor']} {gpu_info['devices']} -> {gpu_info['recommended_profile']}")
        print(f"Status         : {'READY' if report['ready'] else 'MISSING REQUIRED TOOLS'}")
        if report["install_hints"]:
            print("\nInstall hints:")
            for h in report["install_hints"]:
                print(f"  - {h}")

    if not report["ready"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
