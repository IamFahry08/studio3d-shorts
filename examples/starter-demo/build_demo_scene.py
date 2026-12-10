#!/usr/bin/env python3
"""
Self-contained starter demo proving all locked studio3d-shorts Blender modules work
together with zero external assets required.

Demonstrates:
  - studio_stage.py    : Sky-Cyan World (GI isolated), Satin Lab Bench, 3-Point Warm Rim
  - rig_and_attach.py  : Physical glass with Solidify, brushed steel & copper, Child Of rotor lock
  - camera_framing.py  : Continuous DoF camera + verify_subject_framing() bounds pass
  - diagrams_fx.py     : Shadowless 2D-in-3D emissive physics arrows + 6-frame elastic pop-in

Usage:
  blender -b -y --factory-startup --python examples/starter-demo/build_demo_scene.py -- \
      --profile auto --samples 24 --qa-still out/demo_lookdev.png
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bmesh
import bpy

REPO_ROOT = Path(__file__).resolve().parents[2]
BLENDER_TPL = REPO_ROOT / "templates" / "blender"
if str(BLENDER_TPL) not in sys.path:
    sys.path.insert(0, str(BLENDER_TPL))

from camera_framing import create_studio_camera, kf_continuous_creep, verify_subject_framing
from diagrams_fx import create_3d_arrow, kf, kf_pop_scale
from rig_and_attach import (
    attach_child_of,
    ensure_glass_thickness,
    make_brushed_metal_mat,
    make_physical_glass_mat,
)
from studio_stage import (
    build_satin_lab_bench,
    build_sky_cyan_world,
    build_three_point_rig,
    clear_scene,
    configure_render,
)


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser(description="Build & verify studio3d-shorts starter demo")
    p.add_argument("--profile", choices=("auto", "cycles-gpu", "eevee-calibrated"), default="auto")
    p.add_argument("--samples", type=int, default=24)
    p.add_argument("--save-blend", type=Path, default=None)
    p.add_argument("--qa-still", type=Path, default=None)
    p.add_argument("--framing-report", type=Path, default=None)
    return p.parse_args(argv)


def add_cylinder_mesh(scene, name: str, radius: float, height: float, loc_z: float, mat, open_ends: bool = False):
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=not open_ends,
        cap_tris=False,
        segments=48,
        radius1=radius,
        radius2=radius,
        depth=height,
    )
    if not open_ends:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(0.004, height * 0.15), segments=2, affect="EDGES", clamp_overlap=True)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    obj = bpy.data.objects.new(name, mesh)
    obj.location = (0.0, 0.0, loc_z)
    obj.data.materials.append(mat)
    scene.collection.objects.link(obj)
    return obj


def main() -> None:
    args = parse_args()
    total_frames = 90

    scene = clear_scene()
    cfg = configure_render(scene, profile=args.profile, samples=args.samples, total_frames=total_frames)
    build_sky_cyan_world(scene)
    build_satin_lab_bench(scene, length_x=10.0, depth_y=5.0)
    build_three_point_rig(scene, center_x=0.0, target_z=0.30, scale=1.0)

    # Locked studio materials
    mat_steel = make_brushed_metal_mat("Mat_DarkSteel", (0.14, 0.16, 0.19, 1.0), metallic=0.92, roughness=0.28)
    mat_copper = make_brushed_metal_mat("Mat_CopperCoil", (0.92, 0.44, 0.18, 1.0), metallic=0.98, roughness=0.20)
    mat_glass = make_physical_glass_mat("Mat_LabGlass", roughness=0.03, ior=1.48)

    # Turbine pedestal base sitting flush on bench Z = 0.000
    base = add_cylinder_mesh(scene, "Chamber_Base", radius=0.24, height=0.06, loc_z=0.03, mat=mat_steel)
    cap = add_cylinder_mesh(scene, "Chamber_Cap", radius=0.23, height=0.045, loc_z=0.5825, mat=mat_steel)

    # Thick-walled physical glass cylinder (Solidify enforces true double-wall refraction)
    glass = add_cylinder_mesh(scene, "Chamber_Glass", radius=0.21, height=0.50, loc_z=0.31, mat=mat_glass, open_ends=True)
    ensure_glass_thickness(glass, thickness_m=0.008)

    # Rotating axle hub + copper coil ring locked via Child Of (zero floating/drift)
    rotor_hub = add_cylinder_mesh(scene, "Rotor_Hub", radius=0.045, height=0.36, loc_z=0.31, mat=mat_steel)
    coil = add_cylinder_mesh(scene, "Rotor_CopperCore", radius=0.115, height=0.14, loc_z=0.0, mat=mat_copper)
    attach_child_of(coil, rotor_hub, keep_world_transform=False)

    # Animate smooth spin on rotor hub (coil follows automatically via Child Of)
    kf(rotor_hub, "rotation_euler", 1, (0.0, 0.0, 0.0), "LINEAR")
    kf(rotor_hub, "rotation_euler", total_frames, (0.0, 0.0, math.radians(1080.0)), "LINEAR")

    # Shadowless 2D-in-3D physics vector arrows
    arr_up = create_3d_arrow(scene, "Vec_LiftUp", (-0.31, 0.0, 0.24), (-0.31, 0.0, 0.54), color_rgba=(0.12, 0.96, 0.42, 1.0))
    arr_dn = create_3d_arrow(scene, "Vec_GravityDown", (0.31, 0.0, 0.52), (0.31, 0.0, 0.22), color_rgba=(1.0, 0.16, 0.14, 1.0))
    kf_pop_scale(arr_up, f_appear=1, f_hide=None, total_frames=total_frames)
    kf_pop_scale(arr_dn, f_appear=1, f_hide=None, total_frames=total_frames)

    # Continuous studio camera with gentle creep (0% dead static holds)
    cam, tgt = create_studio_camera(scene, location=(0.0, -2.18, 0.58), target_location=(0.0, 0.0, 0.30), lens_mm=50.0, fstop=3.4)
    kf_continuous_creep(
        cam,
        tgt,
        f_start=1,
        f_end=total_frames,
        cam_start=(-0.12, -2.22, 0.58),
        cam_end=(0.12, -2.06, 0.54),
        tgt_start=(0.0, 0.0, 0.30),
        tgt_end=(0.0, 0.0, 0.31),
    )

    # Verify hero framing mathematically across timeline
    hero_objs = [base, cap, glass, rotor_hub, coil]
    framing = verify_subject_framing(
        scene,
        cam,
        hero_objs,
        check_frames=[1, 30, 60, 90],
        report_path=args.framing_report,
    )
    print(f"[starter_demo] Profile={cfg['profile']} ({cfg['backend']}) | Framing passed={framing['passed']}")
    if not framing["passed"]:
        raise RuntimeError(f"Starter demo framing check failed: {framing}")

    if args.save_blend:
        args.save_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save_blend.resolve()))

    if args.qa_still:
        still_path = args.qa_still.resolve()
        still_path.parent.mkdir(parents=True, exist_ok=True)
        scene.frame_set(30)
        scene.render.use_overwrite = True
        scene.render.filepath = str(still_path)
        bpy.ops.render.render(write_still=True)
        print(f"[starter_demo] Rendered lookdev still -> {still_path}")


if __name__ == "__main__":
    main()
