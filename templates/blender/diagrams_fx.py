#!/usr/bin/env python3
"""
Blender 5.x slotted Action keyframe utilities and shadowless 2D-in-3D physics
diagram builders (arrows, rings, labels) for studio3d-shorts.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence, Tuple

import bmesh
import bpy
from mathutils import Vector


def _iter_action_fcurves(action: bpy.types.Action):
    """Iterate F-curves safely in both Blender 5.x slotted actions and legacy actions."""
    if hasattr(action, "layers") and action.layers:
        for layer in action.layers:
            for strip in layer.strips:
                for bag in getattr(strip, "channelbags", []):
                    for fc in bag.fcurves:
                        yield fc
    elif hasattr(action, "fcurves"):
        for fc in action.fcurves:
            yield fc


def kf(obj, data_path: str, frame: int, value=None, interp: str = "BEZIER") -> None:
    """
    Insert a keyframe and enforce interpolation cleanly on Blender 5.x slotted Actions.
    Use interp="CONSTANT" for hide_render / visibility swaps to guarantee zero flicker.
    """
    if value is not None:
        setattr(obj, data_path, value)
    obj.keyframe_insert(data_path=data_path, frame=int(frame))

    anim = getattr(obj, "animation_data", None)
    if anim and anim.action:
        for fc in _iter_action_fcurves(anim.action):
            if fc.data_path == data_path:
                for kp in fc.keyframe_points:
                    if abs(kp.co.x - frame) < 0.01:
                        kp.interpolation = interp


def kf_hide_ranges(
    obj: bpy.types.Object,
    visible_ranges: Sequence[Tuple[int, int]],
    total_frames: int,
) -> None:
    """
    Show obj ONLY during visible_ranges using CONSTANT hide_render/hide_viewport keys.
    Keeps heavy off-camera assets (fur, dense props) out of Cycles/EEVEE BVHs.
    """
    def is_vis(fr: int) -> bool:
        return any(s <= fr <= e for (s, e) in visible_ranges)

    marks = sorted(
        set(
            [1, int(total_frames)]
            + [max(1, int(s) - 1) for (s, _) in visible_ranges]
            + [int(s) for (s, _) in visible_ranges]
            + [int(e) for (_, e) in visible_ranges]
            + [min(int(total_frames), int(e) + 1) for (_, e) in visible_ranges]
        )
    )
    for fr in marks:
        hidden = not is_vis(fr)
        kf(obj, "hide_render", fr, hidden, "CONSTANT")
        kf(obj, "hide_viewport", fr, hidden, "CONSTANT")


def kf_pop_scale(
    obj: bpy.types.Object,
    f_appear: int,
    f_hide: int | None = None,
    base_scale: Tuple[float, float, float] = (1.0, 1.0, 1.0),
    total_frames: int = 1200,
) -> None:
    """Snappy 6-frame elastic diagram pop-in & clean shrink-out with zero flicker."""
    sx, sy, sz = base_scale
    end_vis = f_hide if f_hide is not None else total_frames
    kf_hide_ranges(obj, [(f_appear, end_vis)], total_frames=max(total_frames, end_vis + 1))

    kf(obj, "scale", max(1, f_appear - 1), (0.001, 0.001, 0.001), "CONSTANT")
    kf(obj, "scale", f_appear, (0.04 * sx, 0.04 * sy, 0.04 * sz), "BEZIER")
    kf(obj, "scale", f_appear + 5, (1.10 * sx, 1.10 * sy, 1.10 * sz), "BEZIER")
    kf(obj, "scale", f_appear + 9, (sx, sy, sz), "BEZIER")
    if f_hide is not None:
        kf(obj, "scale", max(f_appear + 10, f_hide - 5), (sx, sy, sz), "BEZIER")
        kf(obj, "scale", f_hide, (0.01 * sx, 0.01 * sy, 0.01 * sz), "BEZIER")


def make_emission_diagram_mat(
    name: str,
    color_rgba: Tuple[float, float, float, float],
    strength: float = 2.6,
) -> bpy.types.Material:
    """Clean emissive material for floating physics arrows, arcs, and vector callouts."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = color_rgba
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


def create_3d_arrow(
    scene: bpy.types.Scene,
    name: str,
    start: Tuple[float, float, float],
    end: Tuple[float, float, float],
    color_rgba: Tuple[float, float, float, float] = (0.12, 0.96, 0.42, 1.0),
    shaft_radius: float = 0.014,
    head_radius: float = 0.036,
    head_length: float = 0.075,
) -> bpy.types.Object:
    """
    Create a crisp shadowless 3D physics vector arrow pointing from start -> end.
    visible_shadow is forced False so diagrams never cast fake shadows onto the bench.
    """
    p0 = Vector(start)
    p1 = Vector(end)
    vec = p1 - p0
    total_len = max(head_length + 0.02, vec.length)
    shaft_len = total_len - head_length

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=20,
        radius1=shaft_radius,
        radius2=shaft_radius,
        depth=shaft_len,
    )
    bmesh.ops.translate(bm, verts=bm.verts[:], vec=(0.0, 0.0, shaft_len * 0.5))

    head_ret = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=20,
        radius1=head_radius,
        radius2=0.0005,
        depth=head_length,
    )
    bmesh.ops.translate(bm, verts=head_ret["verts"], vec=(0.0, 0.0, shaft_len + head_length * 0.5))

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new(name, mesh)
    obj.location = p0
    obj.rotation_euler = vec.normalized().to_track_quat("Z", "Y").to_euler()
    obj.data.materials.append(make_emission_diagram_mat(f"Mat_{name}", color_rgba))
    obj.visible_shadow = False
    scene.collection.objects.link(obj)
    return obj


def mix_rgba_node(node_tree: bpy.types.NodeTree, blend_type: str = "MULTIPLY"):
    """
    Safe Blender 5.x ShaderNodeMix (RGBA) creator returning (node, fac_in, col_a_in, col_b_in, col_out).
    Avoids inputs['A']/['B'] string collision bug on ShaderNodeMix.
    """
    node = node_tree.nodes.new("ShaderNodeMix")
    node.data_type = "RGBA"
    node.blend_type = blend_type
    rgba_ins = [s for s in node.inputs if s.type == "RGBA"]
    rgba_outs = [s for s in node.outputs if s.type == "RGBA"]
    return node, node.inputs["Factor"], rgba_ins[0], rgba_ins[1], rgba_outs[0]
