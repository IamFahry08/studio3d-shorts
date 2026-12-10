# Locked Visual & Render Specification (`STYLE_SPEC.md`)

All numeric parameters below are implemented in `templates/blender/studio_stage.py` and `templates/blender/rig_and_attach.py`. Do not re-type or alter them unless the user explicitly asks for a different visual theme.

## 1. Format & Color Management
- **Canvas:** `1080x1920` (9:16 vertical), `30 fps`, `100%` resolution scale.
- **Target Runtime:** `35 to 55` seconds (`1,050 to 1,650` frames).
- **View Transform:** `AgX`, Look `AgX - Punchy` (graceful fallback `"None"` on builds missing the look).
- **Exposure:** `-0.18` for Cycles, `-0.10` for Calibrated EEVEE 5.3.
- **Motion Blur:** `use_motion_blur = True`, `motion_blur_shutter = 0.50` (`motion_blur_steps = 2` in EEVEE).

## 2. Sky-Cyan Studio World (GI Isolated)
Direct blue backgrounds contaminate global illumination and tint neutral materials blue. `build_sky_cyan_world()` splits camera rays from GI rays using `ShaderNodeLightPath.Is Camera Ray`:
- **Camera Ray Gradient (`Window` space radial length):**
  - Center (`0.02`): linear `(0.14, 0.64, 1.0)` (approx `#6cd6ff`)
  - Mid (`0.45`): linear `(0.045, 0.44, 0.90)`
  - Edge (`0.88`): linear `(0.012, 0.28, 0.78)` (approx `#1496e8`)
  - Background Strength: `1.42`
- **GI Ray Fill:** Flat soft sky tint `(0.72, 0.86, 1.0)` at Strength `0.24`.
- **Static World Rule:** Never keyframe world nodes (`world.node_tree.animation_data` stays `None`).

## 3. Satin Metallic Studio Bench
`build_satin_lab_bench()` builds a continuous tabletop with its top face at exact `Z = 0.000`:
- `Base Color`: `(0.30, 0.36, 0.42, 1.0)`
- `Metallic`: `0.34`, `Roughness`: `0.17`
- `Coat Weight`: `0.35`, `Coat Roughness`: `0.12`
- Micro brushed normal bump (`Noise Scale 14`, stretched `(2, 18, 1)`, `Bump Strength 0.03`).

## 4. Three-Point Tactile Light Rig
`build_three_point_rig()` places three rectangular `AREA` lights per station:
- **Key Light (5600K):** Front-left 45 deg, high, color `(1.0, 0.97, 0.93)`, energy `135 W * scale^2`, spread `78 deg`.
- **Warm Rim Light (3800K):** Back-right separation light, color `(1.0, 0.80, 0.56)`, energy `190 W * scale^2`, spread `65 deg`. This warm rim pops hair, fur, glass edges, and metal bevels off the cool cyan backdrop.
- **Cool Fill Light:** Front-right soft fill, color `(0.76, 0.90, 1.0)`, energy `48 W * scale^2`, spread `95 deg`, **`visible_glossy = False` and `specular_factor = 0.0`** so no harsh white rectangle reflects in glass or glossy props.

## 5. Physical Material Standards
- **Laboratory Glass (`make_physical_glass_mat`):** Requires `Solidify` thickness (`0.006 to 0.010 m`), `Transmission Weight = 1.0`, `IOR = 1.48`, `Roughness = 0.03`, `Coat Weight = 0.25`. Never use a single zero-thickness face.
- **Dark Anodized Steel:** `Base Color (0.14, 0.16, 0.19)`, `Metallic = 0.92`, `Roughness = 0.28`.
- **Brushed Copper Coils:** `Base Color (0.92, 0.44, 0.18)`, `Metallic = 0.98`, `Roughness = 0.20`.
- **Furry Animals:** Real anatomical mesh + layered Hair Curves / Particle Hair (`Principled Hair BSDF`) + curved glossy cornea (`IOR 1.40`). Never approximate animals or humans with stacked primitive spheres/capsules.
- **2D-in-3D Diagrams (`diagrams_fx.py`):** Pure `ShaderNodeEmission` (`Strength = 2.6`) with `obj.visible_shadow = False` so floating arrows and measurements never cast fake shadows onto the bench.

## 6. Tiered Render Profiles

| Profile | Backend | Samples | Denoiser | When to Use |
| :--- | :--- | :---: | :--- | :--- |
| `cycles-gpu` | Cycles `OPTIX` / `CUDA` / `METAL` / `HIP` | `48` (adaptive `0.02`) | `OPENIMAGEDENOISE` (`RGB_ALBEDO_NORMAL`) | Primary Gold Standard on RTX, Apple Silicon, or AMD GPU |
| `eevee-calibrated` | `BLENDER_EEVEE` + Raytracing + Fast GI | `24` TAA (`16` QA) | EEVEE Raytrace Denoise | Fast local fallback on laptops without strong Cycles GPU |
| `colab-optix` | Colab L4 / T4 via `Blender53_Cycles_OptiX_Colab.ipynb` | `48` (adaptive `0.02`) | `OPENIMAGEDENOISE` (`RGB_ALBEDO_NORMAL`) | Cloud Cycles quality from any lightweight laptop |

Bounce limits in Cycles are locked at `max=8, diffuse=4, glossy=4, transmission=6, transparent=8` (`caustics=False`) so thick glass cylinders never turn black while rendering fast.
