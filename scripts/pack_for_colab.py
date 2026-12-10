#!/usr/bin/env python3
"""
Portable asset packer for remote GPU or Google Colab Blender 5.x rendering.

Opens a .blend file headless, packs every external image and font inside the file,
verifies zero missing unpacked textures, enforces crash-safe resume flags, and saves
`<stem>_PACKED.blend`.

Usage:
  blender -b -y --python scripts/pack_for_colab.py -- path/to/scene.blend
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import bpy


def main() -> None:
    argv = sys.argv
    if "--" not in argv or len(argv) <= argv.index("--") + 1:
        print("Usage: blender -b -y --python scripts/pack_for_colab.py -- path/to/scene.blend")
        sys.exit(1)

    in_blend = Path(argv[argv.index("--") + 1]).resolve()
    if not in_blend.is_file():
        print(f"ERROR: File not found: {in_blend}")
        sys.exit(1)

    out_blend = in_blend.with_name(f"{in_blend.stem}_PACKED{in_blend.suffix}")
    bpy.ops.wm.open_mainfile(filepath=str(in_blend))

    bpy.ops.file.pack_all()
    for fnt in bpy.data.fonts:
        if fnt.filepath and fnt.filepath != "<builtin>" and not fnt.packed_file:
            try:
                fnt.pack()
            except Exception as exc:
                print(f"[pack_for_colab] Warning: could not pack font {fnt.name}: {exc}")

    missing = [
        (img.name, img.filepath)
        for img in bpy.data.images
        if img.source == "FILE" and not img.packed_file
    ]

    for sc in bpy.data.scenes:
        sc.render.use_overwrite = False
        sc.render.use_placeholder = False

    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend), compress=True)
    mb = out_blend.stat().st_size / 1e6
    print(f"[pack_for_colab] Saved {out_blend} ({mb:.1f} MB)")
    print(f"  Packed images : {sum(1 for i in bpy.data.images if i.packed_file)}")
    print(f"  Packed fonts  : {sum(1 for f in bpy.data.fonts if f.packed_file)}")
    print(f"  Unpacked imgs : {len(missing)}")
    if missing:
        for nm, fp in missing:
            print(f"    MISSING: {nm} -> {fp}")
        sys.exit(2)


if __name__ == "__main__":
    main()
