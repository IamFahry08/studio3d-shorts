#!/usr/bin/env python3
"""
Zero-bug prop attachment, imported asset normalizer, and physical PBR materials
for studio3d-shorts (Blender 5.1-5.3+).

Core invariant: Props that sit on, wrap around, or are held by a moving subject
MUST use attach_child_of() so they stay locked mathematically across every frame.
Never hand-key separate locations for attached props.
"""
from __future__ import annotations

from typing import Iterable, Tuple

import bpy
from mathutils import Matrix, Vector


def set_input(node, names: str | Iterable[str], value) -> bool:
    if isinstance(names, str):
        names = [names]
    for name in names:
        if name in node.inputs:
            node.inputs[name].default_value = value
            return True
    return False


def attach_child_of(
    child_obj: bpy.types.Object,
    parent_obj: bpy.types.Object,
    subtarget: str | None = None,
    keep_world_transform: bool = False,
    name: str = "Studio_ChildOf",
) -> bpy.types.Constraint:
    """
    Attach child_obj to parent_obj (or a bone via subtarget) using a Child Of
    constraint with a deterministic inverse matrix.

    - keep_world_transform=False (default): sets inverse_matrix = Identity so
      child_obj.location/rotation_euler work cleanly in parent-local socket space.
    - keep_world_transform=True: preserves child_obj's current world pose relative
      to parent_obj at the current evaluated depsgraph frame.
    """
    bpy.context.view_layer.update()
    con = child_obj.constraints.new(type="CHILD_OF")
    con.name = name
    con.target = parent_obj
    if subtarget:
        con.subtarget = subtarget
    if keep_world_transform:
        if subtarget and parent_obj.type == "ARMATURE":
            pbone = parent_obj.pose.bones[subtarget]
            target_world = parent_obj.matrix_world @ pbone.matrix
        else:
            target_world = parent_obj.matrix_world
        con.inverse_matrix = target_world.inverted()
    else:
        con.inverse_matrix = Matrix.Identity(4)
    return con


def world_bounds(objs: Iterable[bpy.types.Object]) -> Tuple[Vector, Vector]:
    """Compute tight world-space AABB (min_vec, max_vec) across mesh objects."""
    bpy.context.view_layer.update()
    pts: list[Vector] = []
    for obj in objs:
        if obj.type != "MESH":
            continue
        mw = obj.matrix_world
        for corner in obj.bound_box:
            pts.append(mw @ Vector(corner))
    if not pts:
        raise ValueError("world_bounds() received no MESH objects.")
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx


def normalize_imported_asset(
    scene: bpy.types.Scene,
    objs: list[bpy.types.Object],
    root_name: str,
    target_height_m: float,
    ground_z: float = 0.0,
    center_xy: Tuple[float, float] = (0.0, 0.0),
) -> bpy.types.Object:
    """
    Parent imported meshes under a clean Empty root, normalize to exact real-world
    height in meters, center on center_xy, and rest bounding-box bottom on ground_z.
    Eliminates floating assets and inconsistent Sketchfab/GLB scales.
    """
    meshes = [o for o in objs if o.type == "MESH"]
    if not meshes:
        raise ValueError(f"normalize_imported_asset({root_name}): no MESH objects found.")

    mn, mx = world_bounds(meshes)
    cur_h = max(1e-5, mx.z - mn.z)
    scale_fac = target_height_m / cur_h
    cur_cx = 0.5 * (mn.x + mx.x)
    cur_cy = 0.5 * (mn.y + mx.y)

    root = bpy.data.objects.new(root_name, None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = max(0.08, target_height_m * 0.25)
    scene.collection.objects.link(root)

    # Move top-level objects so root owns the normalized local transform cleanly
    top_level = [o for o in objs if o.parent is None]
    for o in top_level:
        o.parent = root
        o.matrix_parent_inverse = Matrix.Identity(4)

    root.scale = (scale_fac, scale_fac, scale_fac)
    bpy.context.view_layer.update()

    mn2, mx2 = world_bounds(meshes)
    dx = center_xy[0] - 0.5 * (mn2.x + mx2.x)
    dy = center_xy[1] - 0.5 * (mn2.y + mx2.y)
    dz = ground_z - mn2.z
    root.location = (root.location.x + dx, root.location.y + dy, root.location.z + dz)
    bpy.context.view_layer.update()
    return root


def ensure_glass_thickness(obj: bpy.types.Object, thickness_m: float = 0.008) -> bpy.types.Modifier:
    """
    Glass cylinders/panes MUST have real wall thickness plus an Edge Split after
    Solidify so smooth shading never bends normals across 90-degree rims into a
    fisheye magnifying lens in Cycles.
    """
    sol = None
    for mod in obj.modifiers:
        if mod.type == "SOLIDIFY":
            mod.thickness = thickness_m
            sol = mod
            break
    if sol is None:
        sol = obj.modifiers.new(name="Glass_Solidify", type="SOLIDIFY")
        sol.thickness = thickness_m
        sol.offset = 0.0

    has_split = any(m.type == "EDGE_SPLIT" for m in obj.modifiers)
    if not has_split:
        sp = obj.modifiers.new(name="Glass_EdgeSplit", type="EDGE_SPLIT")
        sp.use_edge_angle = True
        sp.split_angle = 0.610865  # 35 degrees keeps cylinder smooth & rims crisp
    return sol


def make_physical_glass_mat(
    name: str = "Mat_Studio_Glass",
    roughness: float = 0.03,
    ior: float = 1.48,
    tint: Tuple[float, float, float, float] = (0.94, 0.98, 1.0, 1.0),
) -> bpy.types.Material:
    """
    Dual-target crystal-clear laboratory glass for Cycles AND Blender 5.3 EEVEE:
      - CYCLES output: Full refractive Principled BSDF with LightPath shadow-ray
        transparency bypass (so interior objects stay cleanly lit even with
        caustics_refractive=False, with zero black total-internal-reflection bands).
      - EEVEE output : Blended Fresnel Transparent + Glossy BSDF so interior props
        remain 100% visible without screen-space gray occlusion or dither noise.
    """
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    # 1. Cycles physical glass with clean shadow-ray + Fresnel architectural clarity
    out_cyc = nt.nodes.new("ShaderNodeOutputMaterial")
    out_cyc.target = "CYCLES"
    lp_cyc = nt.nodes.new("ShaderNodeLightPath")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = tint
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["IOR"].default_value = min(ior, 1.15)  # optical lab clarity on curved thin tubes
    set_input(bsdf, ["Transmission Weight", "Transmission"], 1.0)
    set_input(bsdf, ["Coat Weight"], 0.25)
    set_input(bsdf, ["Coat Roughness"], 0.02)

    shad_transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    shad_transp.inputs["Color"].default_value = (0.98, 0.99, 1.0, 1.0)
    cyc_mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp_cyc.outputs["Is Shadow Ray"], cyc_mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], cyc_mix.inputs[1])
    nt.links.new(shad_transp.outputs["BSDF"], cyc_mix.inputs[2])
    nt.links.new(cyc_mix.outputs["Shader"], out_cyc.inputs["Surface"])

    # 2. EEVEE blended Fresnel glass output (crystal-clear interior visibility)
    out_eev = nt.nodes.new("ShaderNodeOutputMaterial")
    out_eev.target = "EEVEE"
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.20
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 0.34
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    transp.inputs["Color"].default_value = tint
    gloss = nt.nodes.new("ShaderNodeBsdfGlossy")
    gloss.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)
    gloss.inputs["Roughness"].default_value = max(0.02, roughness)
    mix_sh = nt.nodes.new("ShaderNodeMixShader")

    nt.links.new(lw.outputs["Fresnel"], mul.inputs[0])
    nt.links.new(mul.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(gloss.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out_eev.inputs["Surface"])

    if hasattr(mat, "use_raytrace_refraction"):
        mat.use_raytrace_refraction = False
    if hasattr(mat, "surface_render_method"):
        mat.surface_render_method = "BLENDED"
    return mat


def make_brushed_metal_mat(
    name: str,
    base_color: Tuple[float, float, float, float],
    metallic: float = 0.94,
    roughness: float = 0.24,
    bump_strength: float = 0.04,
) -> bpy.types.Material:
    """Anisotropic-feeling brushed steel/copper shader without external image dependencies."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = base_color
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (4.0, 28.0, 4.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_strength
    bump.inputs["Distance"].default_value = 0.0015
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat
