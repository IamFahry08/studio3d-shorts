# Determinism Architecture (`ARCHITECTURE.md`)

`studio3d-shorts` is designed around one engineering goal: two different users running two different AI coding agents on different operating systems should arrive at the same visual look, framing safety, loudness profile, and caption clarity when producing shorts with this skill.

## Why prose-only video skills drift

During baseline testing without locked templates, capable coding agents repeatedly produced five classes of drift:

1. **Global illumination color bleed:** Building a blue gradient sky directly into `ShaderNodeBackground` floods the scene with blue ambient bounce, turning skin, fur, and white surfaces cyan.
2. **Inverted studio lighting and light-box glare:** Agents pick inconsistent key/rim color temperatures and leave `visible_glossy = True` on soft fill lights, stamping bright white rectangles across glass cylinders.
3. **Black glass and single-OS GPU assumptions:** Lowering Cycles bounces to `max=4, glossy=2` turns refractive glass dark, and hardcoding `METAL` vs `OPTIX` crashes on AMD, Linux CUDA, or integrated-GPU laptops.
4. **Fragile subtitle and audio filters:** Relying on FFmpeg `libass` or `drawtext` breaks on standard macOS/Windows FFmpeg builds, while passing `afade=t=out` without `st=` silently mutes narration tracks.
5. **Unverified renders under deadline pressure:** Treating Python exit code 0 as visual correctness sends broken clipping or off-frame shots straight into a 45-minute full render.

## The five determinism layers

### Layer 1: Preflight Environment Contract (`scripts/env_check.py`)
Before any creative or build code runs, `env_check.py --json` resolves OS paths, Blender 5.1+ binary, Python dependencies, FFmpeg encoder/filter support, system bold font paths, and GPU compute tier (`cycles-gpu` vs `eevee-calibrated` vs `colab-optix`). No downstream script guesses OS paths.

### Layer 2: Audio-First Timeline Lock (`templates/audio/`)
`tts_align.py` normalizes three interchangeable voice backends (ElevenLabs, local WAV + `faster-whisper`, and free Edge-TTS + `faster-whisper`) into one JSON schema (`words_raw.json`). `master_mix.py` slices speech with sample-accurate `atrim` before `atempo`, handles fades in NumPy, asserts `VO RMS >= 0.03`, applies RMS sidechain ducking and `-24 dB` comedy drop pockets, masters to `-12.8 LUFS`, and writes `timeline_beats.json` so Blender animates to exact locked frame numbers.

### Layer 3: Locked Studio Modules (`templates/blender/`)
Visual constants live as importable functions:
- `studio_stage.py`: `configure_render()`, `build_sky_cyan_world()` (`Is Camera Ray` separation), `build_satin_lab_bench()` (`Z = 0.000`), `build_three_point_rig()` (5600K Key, 3800K Warm Rim, glossy-off Fill).
- `rig_and_attach.py`: `attach_child_of()` mathematical sockets, `normalize_imported_asset()`, `ensure_glass_thickness()`, physical glass and brushed metal shaders.
- `camera_framing.py`: continuous DoF camera rig plus `verify_subject_framing()` (`world_to_camera_view` check verifying `>= 6%` hero height and safe margins).
- `diagrams_fx.py`: Blender 5.x slotted Action keyframe helper, `CONSTANT` off-camera range hiding, and shadowless emissive vector arrows.

### Layer 4: Three Mandatory QA Gates (`scripts/qa_gate.py`, `references/REVIEW_CHECKLIST.md`)
- **Gate 1 (Hero Lookdev + 1:1 Contact Close-Ups):** Verifies material response, warm rim separation, clean glass, and zero clipping at every contact seam.
- **Gate 2 (16-Shot Timeline Board):** Verifies continuity, phone readability, and real motion blur across every act before starting full rendering. Both Gate 1 and Gate 2 use a fresh-context cold reviewer subagent when available.
- **Gate 3 (Post-Encode MP4 Verification):** Runs `ffprobe`, `blackdetect`, `freezedetect`, and `ebur128` on the encoded MP4, then builds a 16-frame MP4 contact sheet and extracts `QA_decoded_audio.mp3` for direct visual and audio inspection.

### Layer 5: Cross-OS Single-Generation Compositor (`templates/edit/compose_final.py`)
Raw PNG sequences go straight into one H.264 High (`CRF 17`, `yuv420p`, `bt709`) encode while cached `1080x300` Pillow RGBA karaoke strips pipe over `stdin` into FFmpeg's `overlay` filter. That eliminates double compression and works identically across Windows, macOS, and Linux.
