#!/usr/bin/env python3
"""
Locked deterministic studio stage & render setup for studio3d-shorts (Blender 5.1-5.3+).

Import and call these functions verbatim instead of improvising world shaders,
lighting ratios, or color management from scratch. That keeps output brightness,
color cast, reflections, and motion blur consistent across machines and agents.
"""
from __future__ import annotations

import math
from typing import Iterable, Tuple

import bmesh
import bpy
from mathutils import Vector

# Locked visual tokens (linear RGB where Blender expects shader inputs)
RESOLUTION_W = 1080
RESOLUTION_H = 1920
DEFAULT_FPS = 30
MOTION_BLUR_SHUTTER = 0.50

SKY_CENTER_RGB = (0.14, 0.64, 1.0, 1.0)
SKY_MID_RGB = (0.045, 0.44, 0.90, 1.0)
SKY_EDGE_RGB = (0.012, 0.28, 0.78, 1.0)
SKY_CAM_STRENGTH = 1.42
SKY_GI_RGB = (0.72, 0.86, 1.0, 1.0)
SKY_GI_STRENGTH = 0.24

BENCH_BASE_RGB = (0.30, 0.36, 0.42, 1.0)
BENCH_METALLIC = 0.34
BENCH_ROUGHNESS = 0.17
BENCH_COAT_WEIGHT = 0.35
BENCH_COAT_ROUGHNESS = 0.12


def set_input(node, names: str | Iterable[str], value) -> bool:
    """Safely assign a shader node input across minor Blender 5.x naming changes."""
    if isinstance(names, str):
        names = [names]
    for name in names:
        if name in node.inputs:
            node.inputs[name].default_value = value
            return True
    return False


def clear_scene() -> bpy.types.Scene:
    """Reset the active Blender file cleanly without touching user preferences."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def detect_cycles_gpu_backend() -> Tuple[str | None, list[str]]:
    """
    Probe Cycles compute devices in strict speed priority:
    OPTIX -> CUDA -> METAL -> HIP -> ONEAPI.
    Returns (backend_type, active_device_names) or (None, []).
    """
    addon = bpy.context.preferences.addons.get("cycles")
    if addon is None:
        return None, []
    prefs = addon.preferences
    for backend in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
        except Exception:
            continue
        matched = [d for d in prefs.devices if d.type == backend]
        if matched:
            for d in prefs.devices:
                d.use = (d.type == backend)
            return backend, [d.name for d in matched]
    return None, []


def configure_render(
    scene: bpy.types.Scene,
    profile: str = "auto",
    samples: int | None = None,
    total_frames: int = 1200,
    fps: int = DEFAULT_FPS,
    width: int = RESOLUTION_W,
    height: int = RESOLUTION_H,
    motion_blur: bool | None = None,
) -> dict:
    """
    Configure Blender 5.1-5.3+ render, color management, motion blur, and resume safety.

    Profiles:
      - "auto": Uses Cycles GPU (OPTIX/CUDA/METAL/HIP/ONEAPI) if detected,
        otherwise switches to "eevee-calibrated" so laptops without a strong GPU
        still render fast with matching studio colors.
      - "cycles-gpu": Cycles GPU (falls back to Cycles CPU if no GPU exists).
      - "eevee-calibrated": Blender 5.3 EEVEE Raytracing tuned to match the Cycles look.
    """
    if profile not in ("auto", "cycles-gpu", "eevee-calibrated"):
        raise ValueError(f"Unsupported profile '{profile}'. Use auto, cycles-gpu, or eevee-calibrated.")

    resolved_profile = profile
    backend_name = None
    gpu_devices: list[str] = []

    if profile in ("auto", "cycles-gpu"):
        backend_name, gpu_devices = detect_cycles_gpu_backend()
        if profile == "auto" and not gpu_devices:
            resolved_profile = "eevee-calibrated"

    # Common vertical broadcast settings (identical across all profiles)
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.frame_start = 1
    scene.frame_end = max(1, int(total_frames))

    # Blender 5.3 Apple Silicon Cycles Metal can hang compiling motion-blur kernels;
    # keep native 0.50 motion blur on OptiX/CUDA/HIP/CPU/EEVEE and disable safely on Metal unless overridden.
    if motion_blur is None:
        use_mb = not (resolved_profile != "eevee-calibrated" and backend_name == "METAL")
        if not use_mb:
            print(
                "[studio_stage] Cycles METAL detected: disabling Cycles motion blur to avoid "
                "Blender 5.3 Metal motion-kernel hang (use eevee-calibrated or OptiX/Colab for native 0.50 blur).",
                flush=True,
            )
    else:
        use_mb = bool(motion_blur)

    scene.render.use_motion_blur = use_mb
    scene.render.motion_blur_shutter = MOTION_BLUR_SHUTTER
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.use_overwrite = False
    scene.render.use_placeholder = False

    # AgX Punchy color transform (locked)
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Punchy"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.gamma = 1.0

    if resolved_profile == "eevee-calibrated":
        scene.render.engine = "BLENDER_EEVEE"
        scene.view_settings.exposure = -0.10
        ee = scene.eevee
        ee.taa_render_samples = samples if samples is not None else 24
        if hasattr(ee, "use_raytracing"):
            ee.use_raytracing = True
        if hasattr(ee, "use_fast_gi"):
            ee.use_fast_gi = True
        if hasattr(ee, "ray_tracing_options"):
            try:
                ee.ray_tracing_options.resolution_scale = "2"
                ee.ray_tracing_options.use_denoise = True
            except Exception:
                pass
        if hasattr(ee, "use_shadows"):
            ee.use_shadows = True
        if hasattr(ee, "shadow_resolution_scale"):
            ee.shadow_resolution_scale = 1.0
        if hasattr(ee, "motion_blur_steps"):
            ee.motion_blur_steps = 2
        effective_samples = ee.taa_render_samples
    else:
        scene.render.engine = "CYCLES"
        scene.view_settings.exposure = -0.18
        scene.cycles.device = "GPU" if gpu_devices else "CPU"
        scene.cycles.samples = samples if samples is not None else 48
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.02
        # Always use OPENIMAGEDENOISE (portable across NVIDIA, Apple Metal, AMD, and Colab T4)
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        scene.cycles.max_bounces = 8
        scene.cycles.diffuse_bounces = 4
        scene.cycles.glossy_bounces = 4
        scene.cycles.transmission_bounces = 6
        scene.cycles.transparent_max_bounces = 8
        scene.cycles.caustics_reflective = False
        scene.cycles.caustics_refractive = False
        if hasattr(scene, "cycles_curves"):
            try:
                scene.cycles_curves.shape = "RIBBONS"
                scene.cycles_curves.subdivisions = 2
            except Exception:
                pass
        effective_samples = scene.cycles.samples

    return {
        "profile": resolved_profile,
        "engine": scene.render.engine,
        "backend": backend_name or ("EEVEE_GPU" if resolved_profile == "eevee-calibrated" else "CPU"),
        "gpu_devices": gpu_devices,
        "samples": effective_samples,
        "resolution": [width, height],
        "fps": fps,
        "total_frames": scene.frame_end,
    }


def build_sky_cyan_world(scene: bpy.types.Scene, name: str = "World_Studio_SkyCyan") -> bpy.types.World:
    """
    Build the locked radial sky-cyan studio world shader.

    Critical invariant: Camera rays see the bright sky-cyan radial gradient while
    GI rays see a neutral-cool fill via ShaderNodeLightPath (Is Camera Ray).
    This prevents blue color contamination on skin, fur, white plastic, and metal.
    """
    world = bpy.data.worlds.get(name) or bpy.data.worlds.new(name)
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    lp = nt.nodes.new("ShaderNodeLightPath")
    tc = nt.nodes.new("ShaderNodeTexCoord")

    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (-0.50, -0.50, 0.0)
    mp.inputs["Scale"].default_value = (1.15, 0.85, 1.0)
    nt.links.new(tc.outputs["Window"], mp.inputs["Vector"])

    vlen = nt.nodes.new("ShaderNodeVectorMath")
    vlen.operation = "LENGTH"
    nt.links.new(mp.outputs["Vector"], vlen.inputs[0])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.02
    ramp.color_ramp.elements[0].color = SKY_CENTER_RGB
    mid_el = ramp.color_ramp.elements.new(0.45)
    mid_el.color = SKY_MID_RGB
    ramp.color_ramp.elements[-1].position = 0.88
    ramp.color_ramp.elements[-1].color = SKY_EDGE_RGB
    nt.links.new(vlen.outputs["Value"], ramp.inputs["Fac"])

    bg_cam = nt.nodes.new("ShaderNodeBackground")
    bg_cam.inputs["Strength"].default_value = SKY_CAM_STRENGTH
    nt.links.new(ramp.outputs["Color"], bg_cam.inputs["Color"])

    bg_gi = nt.nodes.new("ShaderNodeBackground")
    bg_gi.inputs["Color"].default_value = SKY_GI_RGB
    bg_gi.inputs["Strength"].default_value = SKY_GI_STRENGTH

    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix_sh.inputs["Fac"])
    nt.links.new(bg_gi.outputs["Background"], mix_sh.inputs[1])
    nt.links.new(bg_cam.outputs["Background"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])

    # Guarantee static constant sky across every frame (no accidental world keyframes)
    if world.node_tree.animation_data:
        world.node_tree.animation_data_clear()
    if world.animation_data:
        world.animation_data_clear()
    return world


def build_satin_lab_bench(
    scene: bpy.types.Scene,
    length_x: float = 20.0,
    depth_y: float = 5.6,
    thickness_z: float = 0.30,
    center_x: float = 0.0,
    name: str = "Studio_Lab_Bench",
) -> bpy.types.Object:
    """
    Create the locked satin metallic-gray studio bench with top surface at exact Z = 0.000.
    Produces soft grounded contact reflections under props and glass.
    """
    mat_name = "Mat_Studio_SatinBench"
    mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = BENCH_BASE_RGB
    bsdf.inputs["Metallic"].default_value = BENCH_METALLIC
    bsdf.inputs["Roughness"].default_value = BENCH_ROUGHNESS
    set_input(bsdf, ["Coat Weight"], BENCH_COAT_WEIGHT)
    set_input(bsdf, ["Coat Roughness"], BENCH_COAT_ROUGHNESS)

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (2.0, 18.0, 1.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 14.0
    noise.inputs["Detail"].default_value = 6.0
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.03
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(length_x, depth_y, thickness_z), verts=bm.verts)
    safe_bev = min(0.010, min(length_x, depth_y, thickness_z) * 0.24)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=safe_bev, segments=3, affect="EDGES", clamp_overlap=True)
    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    obj = bpy.data.objects.new(name, mesh)
    obj.location = (center_x, 0.0, -thickness_z * 0.5)
    obj.data.materials.append(mat)
    scene.collection.objects.link(obj)
    return obj


def _add_area_light(
    scene: bpy.types.Scene,
    name: str,
    location: Tuple[float, float, float],
    target: Tuple[float, float, float],
    energy: float,
    color: Tuple[float, float, float],
    size_x: float,
    size_y: float,
    spread_deg: float = 80.0,
    glossy: bool = True,
) -> bpy.types.Object:
    ld = bpy.data.lights.new(name, type="AREA")
    ld.shape = "RECTANGLE"
    ld.size = size_x
    ld.size_y = size_y
    ld.energy = energy
    ld.color = color
    ld.spread = math.radians(spread_deg)
    if not glossy and hasattr(ld, "specular_factor"):
        ld.specular_factor = 0.0

    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = Vector(location)
    lo.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    lo.visible_glossy = glossy
    return lo


def build_three_point_rig(
    scene: bpy.types.Scene,
    center_x: float = 0.0,
    target_z: float = 0.28,
    scale: float = 1.0,
    prefix: str = "StudioLight",
) -> dict[str, bpy.types.Object]:
    """
    Build the locked 3-point tactile studio light rig for one station:
      - Key: 5600K softbox front-left 45 deg
      - Warm Rim: 3800K strong back-right separation (signature edge pop on fur/glass/metal)
      - Cool Fill: soft front-right fill with visible_glossy=False (zero white-box reflections)
    """
    tgt = (center_x, 0.0, target_z)
    energy_scale = scale * scale

    key = _add_area_light(
        scene,
        f"{prefix}_Key",
        (center_x - 2.05 * scale, -1.55 * scale, 2.15 * scale),
        tgt,
        energy=155.0 * energy_scale,
        color=(1.0, 0.97, 0.93),
        size_x=1.40 * scale,
        size_y=1.05 * scale,
        spread_deg=74.0,
        glossy=False,
    )
    rim = _add_area_light(
        scene,
        f"{prefix}_WarmRim",
        (center_x + 1.25 * scale, 1.65 * scale, 1.55 * scale),
        tgt,
        energy=210.0 * energy_scale,
        color=(1.0, 0.80, 0.56),
        size_x=1.10 * scale,
        size_y=0.85 * scale,
        spread_deg=62.0,
        glossy=True,
    )
    fill = _add_area_light(
        scene,
        f"{prefix}_CoolFill",
        (center_x + 1.95 * scale, -1.45 * scale, 1.10 * scale),
        tgt,
        energy=55.0 * energy_scale,
        color=(0.76, 0.90, 1.0),
        size_x=2.20 * scale,
        size_y=1.40 * scale,
        spread_deg=95.0,
        glossy=False,
    )
    return {"key": key, "rim": rim, "fill": fill}
