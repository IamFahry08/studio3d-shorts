#!/usr/bin/env python3
"""
Crash-safe resumable headless frame renderer for studio3d-shorts (Blender 5.1-5.3+).

Usage:
  blender -b -y scene.blend --python templates/blender/render_resumable.py -- \
      --out-dir frames --start 1 --end 1200 --profile auto
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import bpy

# Allow importing sibling studio_stage when invoked directly from another cwd
THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from studio_stage import configure_render


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Resumable PNG frame renderer")
    p.add_argument("--out-dir", required=True, help="Output directory for frame_####.png")
    p.add_argument("--start", type=int, default=None, help="First frame (inclusive)")
    p.add_argument("--end", type=int, default=None, help="Last frame (inclusive)")
    p.add_argument("--profile", choices=("auto", "cycles-gpu", "eevee-calibrated"), default="auto")
    p.add_argument("--samples", type=int, default=None, help="Override render sample count")
    return p.parse_args(argv)


def main() -> None:
    args = parse_args()
    scene = bpy.context.scene
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    f_start = args.start if args.start is not None else scene.frame_start
    f_end = args.end if args.end is not None else scene.frame_end

    cfg = configure_render(
        scene,
        profile=args.profile,
        samples=args.samples,
        total_frames=max(scene.frame_end, f_end),
    )
    scene.render.use_overwrite = False
    scene.render.use_placeholder = False

    pending = [
        fr for fr in range(f_start, f_end + 1)
        if not (out_dir / f"frame_{fr:04d}.png").is_file()
    ]
    print(f"[render_resumable] Profile={cfg['profile']} Engine={cfg['engine']} Backend={cfg['backend']} Samples={cfg['samples']}")
    print(f"[render_resumable] Range={f_start}..{f_end} | Existing={(f_end - f_start + 1) - len(pending)} | Pending={len(pending)}")

    t0 = time.time()
    for idx, fr in enumerate(pending, start=1):
        scene.frame_set(fr)
        out_fp = out_dir / f"frame_{fr:04d}.png"
        scene.render.filepath = str(out_fp)
        bpy.ops.render.render(write_still=True)
        elapsed = time.time() - t0
        sec_per_f = elapsed / idx
        eta_min = sec_per_f * (len(pending) - idx) / 60.0
        print(f"[render_resumable] {idx}/{len(pending)} frame_{fr:04d}.png | {sec_per_f:.2f}s/f | ETA {eta_min:.1f}m", flush=True)

    missing = [
        fr for fr in range(f_start, f_end + 1)
        if not (out_dir / f"frame_{fr:04d}.png").is_file()
    ]
    if missing:
        raise RuntimeError(f"Missing {len(missing)} frames after render: {missing[:10]}")
    print(f"[render_resumable] DONE: {f_end - f_start + 1} frames verified in {out_dir}")


if __name__ == "__main__":
    main()
