# Verified Blender 5.1 to 5.3 API Gotchas (`BLENDER5_GOTCHAS.md`)

Every item below caused real render failures or silent visual bugs in Blender 5.x production runs and is already handled inside `templates/blender/`. Consult this list whenever extending custom scene scripts.

## 1. Headless Rig Drivers Require `-y`
Running `blender -b scene.blend` without `-y` silently disables Python drivers on CloudRig / Rigify rigs (freezing facial expressions and constraints). Always pass `-b -y`.

## 2. Render Engine Name Is `BLENDER_EEVEE`
`BLENDER_EEVEE_NEXT` was removed in Blender 5.x. Always set `scene.render.engine = "BLENDER_EEVEE"` for the calibrated EEVEE profile.

## 3. Slotted Actions F-Curves
Blender 5.x stores keyframes inside slotted Actions: `action.layers -> layer.strips -> strip.channelbags -> bag.fcurves` (with `action.fcurves` only as a legacy fallback). Use `diagrams_fx.kf()` instead of indexing `action.fcurves` directly, and always set `interp = "CONSTANT"` on `hide_render` and `hide_viewport` keys.

## 4. `ShaderNodeMix` RGBA Socket Trap
When `node.data_type = "RGBA"`, `ShaderNodeMix` exposes multiple inputs named `"A"` and `"B"` (Float, Vector, RGBA). Accessing `node.inputs["A"]` binds the Float socket and silently breaks color mixing. Always use `diagrams_fx.mix_rgba_node()` to pick sockets where `s.type == "RGBA"`.

## 5. Denoiser Portability (`OPENIMAGEDENOISE`, Never OptiX Denoiser Weights)
Cloud GPU containers (such as Google Colab T4) often lack `/usr/share/nvidia/nvoptix.bin`, causing `Failed to create OptiX denoiser` crashes at sample 48/48. Setting `scene.cycles.denoiser = "OPENIMAGEDENOISE"` with `denoising_input_passes = "RGB_ALBEDO_NORMAL"` runs cleanly across NVIDIA RTX, Apple Metal, AMD HIP, CPU, and Colab while keeping OptiX raytracing active for path tracing.

## 6. World Sky Shader & Nishita Removal
The legacy `'NISHITA'` sky type is removed in Blender 5.3, and animated world values live on `world.node_tree.animation_data` (not `world.animation_data`). `studio_stage.build_sky_cyan_world()` builds a pure procedural gradient and clears both animation blocks so the sky never shifts mid-video.

## 7. Single-Worker GPU Rule on Shared-VRAM Laptops
Launching 2 or more concurrent Blender GPU render workers on one Apple Silicon or 8 GB laptop GPU causes VRAM thrashing and slows total throughput by 3x to 4x. Run strictly 1 worker per GPU with `use_overwrite = False` and `use_placeholder = False`.

## 8. Blender 5.x Compositor & VSE Color Space
- Compositor trees moved from `scene.node_tree` to `scene.compositing_node_group` (`CompositorNodeTree`).
- If ever loading already-AgX-rendered PNG sequences into Blender VSE, set `scene.view_settings.view_transform = "Standard"`, `look = "None"`, and `sequencer_colorspace_settings.name = "sRGB"` so AgX is not applied twice.

## 9. Safe Bevels, Flat Mirrors & Glass Thickness
- Clamp procedural bevels to `min(bevel, min(dimensions) * 0.24)` with `clamp_overlap = True`.
- Build flat mirror panes with `bevel = 0.0` (beveled edges bend vertex normals across the quad and create funhouse distortion).
- Apply `Solidify` (`0.006 to 0.010 m`) on every hollow glass cylinder or window (`rig_and_attach.ensure_glass_thickness()`).

## 10. Dual Material Output Nodes on Imported Rigs & Glass
Some studio character rigs (such as Blender Studio's Snow hair material) contain two `ShaderNodeOutputMaterial` nodes (one targeting `CYCLES`, one targeting `EEVEE`) attached to two separate `Principled BSDF` nodes. When recoloring imported materials by script, iterate over all `BSDF_PRINCIPLED` nodes in the tree rather than stopping at the first match. For transparent cylinders, `rig_and_attach.make_physical_glass_mat()` intentionally uses dual `CYCLES` + `EEVEE` (`BLENDED` Fresnel) outputs so interior objects stay visible in EEVEE without screen-space gray occlusion.

## 11. Blender 5.3 Apple Silicon Cycles Metal + Motion Blur Hang
On Blender 5.3.0 macOS Apple Silicon, enabling `scene.render.use_motion_blur = True` under Cycles `METAL` can hang indefinitely during kernel load (`77 / 80 render kernels loaded`). `studio_stage.configure_render()` automatically disables Cycles Metal motion blur on macOS unless explicitly overridden with `motion_blur=True`. For native `0.50` shutter motion blur on Apple Silicon, use `profile="eevee-calibrated"` locally or render Cycles OptiX on an NVIDIA RTX GPU / Google Colab L4.
