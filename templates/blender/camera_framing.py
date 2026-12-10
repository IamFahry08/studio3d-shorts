#!/usr/bin/env python3
"""
Continuous studio camera rig, motion-blur whip-pans, and mathematical
world_to_camera_view framing verifier for studio3d-shorts (Blender 5.1-5.3+).

Prevents off-frame heroes, tiny unreadable phone subjects (< 6% frame height),
and caption safe-zone collisions before burning GPU render time.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Tuple

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

from diagrams_fx import kf


def create_studio_camera(
    scene: bpy.types.Scene,
    name: str = "Studio_Cam",
    location: Tuple[float, float, float] = (0.0, -1.85, 0.52),
    target_location: Tuple[float, float, float] = (0.0, 0.0, 0.28),
    lens_mm: float = 50.0,
    fstop: float = 3.2,
) -> Tuple[bpy.types.Object, bpy.types.Object]:
    """
    Create a continuous studio camera tracked cleanly to a target Empty with
    shallow DoF locked directly onto the target Empty.
    """
    tgt = bpy.data.objects.new(f"{name}_Target", None)
    tgt.empty_display_type = "SPHERE"
    tgt.empty_display_size = 0.06
    tgt.location = Vector(target_location)
    scene.collection.objects.link(tgt)

    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = lens_mm
    cam_data.clip_start = 0.02
    cam_data.clip_end = 200.0
    cam_data.dof.use_dof = True
    cam_data.dof.focus_object = tgt
    cam_data.dof.aperture_fstop = fstop

    cam_obj = bpy.data.objects.new(name, cam_data)
    cam_obj.location = Vector(location)
    scene.collection.objects.link(cam_obj)

    trk = cam_obj.constraints.new(type="TRACK_TO")
    trk.target = tgt
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"

    scene.camera = cam_obj
    return cam_obj, tgt


def kf_continuous_creep(
    cam_obj: bpy.types.Object,
    tgt_obj: bpy.types.Object,
    f_start: int,
    f_end: int,
    cam_start: Tuple[float, float, float],
    cam_end: Tuple[float, float, float],
    tgt_start: Tuple[float, float, float],
    tgt_end: Tuple[float, float, float],
    lens_mm: float | None = None,
) -> None:
    """
    Keyframe a smooth living camera glide (zero dead static holds).
    Uses BEZIER easing with explicit start/end holds to avoid cross-act overshoot.
    """
    kf(cam_obj, "location", f_start, cam_start, "BEZIER")
    kf(cam_obj, "location", f_end, cam_end, "BEZIER")
    kf(tgt_obj, "location", f_start, tgt_start, "BEZIER")
    kf(tgt_obj, "location", f_end, tgt_end, "BEZIER")
    if lens_mm is not None:
        kf(cam_obj.data, "lens", f_start, lens_mm, "BEZIER")
        kf(cam_obj.data, "lens", f_end, lens_mm, "BEZIER")


def kf_whip_pan(
    cam_obj: bpy.types.Object,
    tgt_obj: bpy.types.Object,
    f_leave: int,
    f_arrive: int,
    cam_to: Tuple[float, float, float],
    tgt_to: Tuple[float, float, float],
    lens_to: float | None = None,
) -> None:
    """
    Fast continuous whip-pan (typically 8-12 frames) between studio stations so
    Cycles/EEVEE motion blur creates a clean single-take transition.
    """
    if f_arrive <= f_leave:
        raise ValueError(f"kf_whip_pan requires f_arrive > f_leave ({f_leave} -> {f_arrive}).")
    kf(cam_obj, "location", f_arrive, cam_to, "BEZIER")
    kf(tgt_obj, "location", f_arrive, tgt_to, "BEZIER")
    if lens_to is not None:
        kf(cam_obj.data, "lens", f_arrive, lens_to, "BEZIER")


def verify_subject_framing(
    scene: bpy.types.Scene,
    cam_obj: bpy.types.Object,
    subject_objs: Iterable[bpy.types.Object],
    check_frames: Iterable[int],
    min_height_frac: float = 0.06,
    edge_margin: float = 0.03,
    caption_zone_bottom: float = 0.14,
    report_path: str | Path | None = None,
) -> dict:
    """
    Verify hero visibility, phone readability (>= 6% frame height), and safe margins
    using Blender's exact camera projection (world_to_camera_view).

    Vertical normalized coordinates:
      y = 0.0 is bottom of frame, y = 1.0 is top of frame.
      Captions sit around y = 0.18..0.28 from the bottom (center ~76.5% from top).
    """
    meshes = [o for o in subject_objs if o.type == "MESH"]
    if not meshes:
        raise ValueError("verify_subject_framing() requires at least one MESH object.")

    results = []
    failures = []
    orig_frame = scene.frame_current

    for fr in check_frames:
        scene.frame_set(int(fr))
        bpy.context.view_layer.update()

        xs, ys, zs = [], [], []
        for obj in meshes:
            if obj.hide_render:
                continue
            mw = obj.matrix_world
            for corner in obj.bound_box:
                p = world_to_camera_view(scene, cam_obj, mw @ Vector(corner))
                xs.append(p.x)
                ys.append(p.y)
                zs.append(p.z)

        if not xs:
            rec = {"frame": int(fr), "ok": False, "reasons": ["all hero meshes hidden in render"]}
            results.append(rec)
            failures.append(rec)
            continue

        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        min_z = min(zs)
        h_frac = max_y - min_y
        w_frac = max_x - min_x

        reasons = []
        if min_z <= 0.0:
            reasons.append("subject behind camera plane")
        if h_frac < min_height_frac:
            reasons.append(f"subject too small for phone ({h_frac:.3f} < {min_height_frac:.3f})")
        if max_x < edge_margin or min_x > 1.0 - edge_margin or max_y < edge_margin or min_y > 1.0 - edge_margin:
            reasons.append("subject outside camera frame")
        if max_y < caption_zone_bottom:
            reasons.append(f"subject buried below bottom safe zone (max_y={max_y:.3f})")

        rec = {
            "frame": int(fr),
            "ok": len(reasons) == 0,
            "bbox_ndc": {
                "min_x": round(min_x, 3),
                "max_x": round(max_x, 3),
                "min_y": round(min_y, 3),
                "max_y": round(max_y, 3),
            },
            "height_frac": round(h_frac, 3),
            "width_frac": round(w_frac, 3),
            "reasons": reasons,
        }
        results.append(rec)
        if not rec["ok"]:
            failures.append(rec)

    scene.frame_set(orig_frame)
    summary = {
        "passed": len(failures) == 0,
        "checked_frames": len(results),
        "failed_frames": len(failures),
        "frames": results,
    }
    if report_path is not None:
        out = Path(report_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
