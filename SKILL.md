---
name: studio3d-shorts
description: Use when creating vertical 1080x1920 30fps 3D studio explainer shorts in Blender 5.1+ with synchronized voiceover, karaoke captions, and automated visual/audio QA, or when building bright sky-cyan 3D science and what-if shorts on Windows, macOS, or Linux.
license: MIT
metadata:
  version: "1.0.0"
---

# Studio 3D Explainer Shorts (`studio3d-shorts`)

This skill produces deterministic vertical 3D studio explainer shorts (`1080x1920`, `30 fps`, H.264 High) in Blender 5.1+ with synchronized voiceover, broadcast-loudness audio, and clean karaoke captions.

**Core principle:** Reproducibility comes from code, not adjectives. Every visual constant (sky-cyan backdrop, GI isolation, satin bench, 3-point warm-rim rig, color transform, motion blur, audio loudness, and caption layout) lives inside the bundled Python modules under `templates/`. Import and run those modules instead of writing ad-hoc replacements.

**Violating the letter of a QA gate violates its spirit.** Passing Python execution with exit code 0 never proves a scene looks right or sounds right.

---

## Locked Invariants vs Story Slots

Keep these two columns strictly separated on every project.

| Locked Invariants (Import Verbatim from `templates/`) | Story Slots (Customize Per Video) |
| :--- | :--- |
| Canvas `1080x1920`, `30 fps`, `AgX - Punchy`, motion blur shutter `0.50` | Topic, physical mechanism, and script language (`en` or `id`) |
| `studio_stage.build_sky_cyan_world()` with `Is Camera Ray` GI isolation | Narration voice (ElevenLabs, local WAV, or Edge-TTS) |
| `studio_stage.build_satin_lab_bench()` at exact `Z = 0.000` | Hero 3D models/rigs (real CC0/CC-BY assets or sculpted meshes) |
| `studio_stage.build_three_point_rig()` (5600K Key, 3800K Warm Rim, glossy-off Fill) | Station layout, act timings, and camera moves |
| `rig_and_attach.attach_child_of()` for every attached or held prop | Optional Foley SFX, comedy/meme sound clips, and BGM file |
| `camera_framing.verify_subject_framing()` (`>= 6%` height, inside safe margins) | Optional subtle top-center watermark text (`--watermark`) |
| `master_mix.py` (`atrim` before `atempo`, VO RMS `>= 0.03`, `-12.8 LUFS`) | Active karaoke highlight color (`gold` or `cyan`) |
| `compose_final.py` (Pillow RGBA pipe, cross-OS font resolver, CRF 17 H.264) | Social post 1-line title and hashtags |

---

## Bilingual Output Protocol

Match the user's language automatically (`en` or `id`) unless the user explicitly asks for the other language:
- Keep all filenames, Python code, Blender object names, and CLI flags in clean ASCII English.
- Write the storyboard, narration script, spoken captions, and 1-line post caption natively in the chosen language (`en` or `id`).
- For Indonesian TTS, spell English loanwords phonetically in the TTS input file if needed for natural pronunciation, then map display spellings back in `words_final.json`. Read `references/AUDIO_AND_CAPTIONS.md` before writing scripts.

---

## Production Pipeline (Execute in Order)

Every step ends with a checkable completion criterion. Do not advance until the current criterion passes.

### Step 0: Zero-Friction Onboarding & Auto-Install Check
Trigger this step whenever the user pastes only the repository URL, asks to install/explain the skill, or requests a video without specifying topic, voice source, or render preference. Read `references/ONBOARDING_INTERVIEW.md` before replying.
- **Check the laptop yourself first** before asking technical questions. If Python itself might be missing, run the zero-dependency OS binary probe (`command -v` on macOS/Linux or `Get-Command` on Windows) for `python`/`python3`, `blender`, `ffmpeg`, `ffprobe`, and `uv`.
- If the skill is not installed locally yet or tools are missing, report a short plain-language checklist (ready vs missing) and ask permission before running installers (`install/install.sh`, `install/install.ps1`, `winget`, `brew`, `apt`, or `pip`).
- Run the friendly 4-question guided interview from `references/ONBOARDING_INTERVIEW.md` covering: (1) idea/script or 5 original topic suggestions + language (`en`/`id`), (2) voiceover choice (own MP3/WAV file vs free Edge-TTS vs ElevenLabs), (3) hardware-matched render profile, and (4) optional watermark/highlight color/local SFX.
- **Power-User Fast-Track:** If the user already provided their topic, voice source, and render preference, skip already-answered questions and move directly to Step 1 and Step 2 confirmation.
- **Private local references:** Never bundle or request re-upload of third-party copyrighted videos; if the user wants pacing analysis on private clips, keep them strictly inside a gitignored `local_references/` folder on their machine.
- **Done when:** Missing tools/install permissions are resolved (or confirmed) and the user's 4 intake choices are clear.

### Step 1: Preflight Environment Check
Once Python is available, run the cross-OS environment doctor:
```bash
python3 scripts/env_check.py --json
```
*(On Windows, use `python` if `python3` is not aliased. If Python is not installed yet, complete Step 0 first.)*
- Record `blender_bin`, `fonts.caption_bold`, `gpu.recommended_profile`, `uv_bin`, and `elevenlabs_api_key_set`.
- If `ready` is `false`, summarize the missing items plainly, offer to install them with the exact commands from `install_hints`, and wait for user approval before proceeding.
- **Done when:** `env_check.py` exits `0` with `ready: true`.

### Step 2: Confirm Concept, Assets, Voice & Cost
Before writing scene scripts or spending paid TTS credits, present a brief plan to the user:
1. Story premise (30 to 55 seconds, 4 to 6 beats), target language (`en` or `id`), and optional watermark text.
2. Hero 3D assets plan: list real CC0/CC-BY models (Poly Haven, Sketchfab, Blender Studio) or custom meshes. Never build human or animal characters out of bare Python spheres and cylinders.
3. Render profile (`cycles-gpu` primary, `eevee-calibrated` local fast fallback, or `colab-optix`).
4. Voice provider choice (`elevenlabs`, `local` WAV + `faster-whisper`, or `$0` `edge` TTS + `faster-whisper`). If using ElevenLabs, run `--estimate-only` (or check account usage via MCP) and show the exact character cost first.
- **Done when:** User approves the concept, asset list, render profile, and voice/cost plan.

### Step 3: Lock Voiceover, Word Timestamps & Broadcast Audio Mix
Read `references/AUDIO_AND_CAPTIONS.md` before running this step.
1. Generate or ingest clean narration and millisecond word timestamps via `python3 templates/audio/tts_align.py` (or ElevenLabs MCP + Scribe) producing `audio/vo_raw.wav` and `audio/words_raw.json`.
2. Inspect silence boundaries between acts and create `mix_plan.json` (act slices, tempo, optional Foley/meme drops).
3. Run `python3 templates/audio/master_mix.py --plan mix_plan.json --out-dir audio` to build `audio/master_mix.wav`, `audio/words_final.json`, and `audio/timeline_beats.json`.
- **Done when:** `master_mix.py` exits `0` with `VO RMS >= 0.03`, `audio/words_final.json` matches every spoken word, and `timeline_beats.json` locks `total_frames`.

### Step 4: Build Modular Blender 5.x Scene
Read `references/STYLE_SPEC.md`, `references/CAMERA_AND_PHYSICS.md`, and `references/BLENDER5_GOTCHAS.md` before writing `build_scene.py`.
- Import `configure_render`, `build_sky_cyan_world`, `build_satin_lab_bench`, and `build_three_point_rig` directly from `templates/blender/studio_stage.py`.
- Normalize imported assets with `normalize_imported_asset()` so feet/bases sit flush on `Z = 0.000`.
- Lock every strapped, mounted, or held prop with `attach_child_of()`. Never animate attached props separately by hand.
- Add `Solidify` thickness to every glass cylinder/pane via `ensure_glass_thickness()`.
- Set `visible_shadow = False` on all 2D-in-3D emissive arrows and text diagrams (`templates/blender/diagrams_fx.py`).
- Sync animations and continuous camera glides (`create_studio_camera`, `kf_continuous_creep`, `kf_whip_pan`) directly to `audio/timeline_beats.json`.
- Always invoke headless Blender with `-y` so Python rig drivers stay active:
  ```bash
  "<blender_bin>" -b -y --factory-startup --python-exit-code 1 --python build_scene.py
  ```
- **Done when:** `scene.blend` saves with exit code `0` and `verify_subject_framing()` passes on every act keyframe (`passed: true`, zero frames below 6% height or outside margins).

### Step 5: Mandatory Pre-Render QA (Gate 1 + Gate 2)
Read `references/REVIEW_CHECKLIST.md` before evaluating renders. Full animation rendering is blocked until BOTH gates pass.

1. **Gate 1 (Hero Lookdev + 1:1 Contact Close-Ups):**
   - Render 2 full-res (`1080x1920`) hero lookdev frames plus tight 1:1 close-ups of every physical contact point (straps, hands holding props, feet on bench, glass seams).
   - Inspect every image directly with your vision tool, then send the images to a **fresh-context cold reviewer subagent** using the rubric in `references/REVIEW_CHECKLIST.md`.
   - Fix every reported clipping, floating, glare, tint, or shader defect and re-render until the verdict is `READY`.
2. **Gate 2 (16-Shot Timeline Board):**
   - Render 16 representative keyframes spanning every act and fast whip-pan (at real motion blur settings, never preview-only blur), then tile them with:
     ```bash
     python3 scripts/qa_gate.py sheet --dir qa_frames --out QA_16shot.png --cols 4
     ```
   - Inspect `QA_16shot.png` yourself AND send it to the reviewer subagent.
- **Done when:** Both Gate 1 and Gate 2 return `READY` with zero clipping, zero sky GI tinting, zero glossy light-box blobs on glass, and clear phone readability.

### Step 6: Crash-Safe Full Render
- **Local GPU / CPU (`cycles-gpu` or `eevee-calibrated`):** Run strictly **1 dedicated GPU worker** on single-GPU laptops so VRAM never thrashes:
  ```bash
  "<blender_bin>" -b -y scene.blend --python templates/blender/render_resumable.py -- \
      --out-dir frames --start 1 --end <total_frames> --profile <profile>
  ```
- **Google Colab Cloud GPU (`colab-optix`):** Pack external assets first via:
  ```bash
  "<blender_bin>" -b -y --python scripts/pack_for_colab.py -- scene.blend
  ```
  Upload `scene_PACKED.blend` to Drive and run `templates/render/Blender53_Cycles_OptiX_Colab.ipynb`.
- **Done when:** All `1..total_frames` PNG files exist on disk with zero missing or corrupt frames.

### Step 7: Single-Generation Compose & Gate 3 Post-Encode Audit
1. Encode directly from raw PNGs into the final MP4 with Pillow RGBA karaoke captions (never use FFmpeg `libass` or `drawtext`):
   ```bash
   python3 templates/edit/compose_final.py \
       --frames-dir frames --audio audio/master_mix.wav \
       --words audio/words_final.json --out out/FINAL.mp4 \
       --accent gold --watermark "<optional>"
   ```
2. Run **Gate 3 (Automated Post-Encode Audit):**
   ```bash
   python3 scripts/qa_gate.py verify-mp4 --mp4 out/FINAL.mp4 --out-dir out/qa
   ```
3. Inspect `out/qa/QA_Final_MP4_16frame.png` directly with your vision tool AND listen to `out/qa/QA_decoded_audio.mp3` if your harness supports audio input (if your harness cannot play audio, state clearly that human audio playback is required).
4. Deliver `out/FINAL.mp4`, the QA report summary, required CC-BY asset credits, and a 1-line human-sounding caption with 5 relevant hashtags.
- **Done when:** `qa_gate.py verify-mp4` exits `0` (`BLACK=0`, `FROZEN=0`, `-14.5..-11.5 LUFS`, `Peak <= -0.5 dBFS`), visual inspection confirms clean captions and framing, and the honest sign-off note for 1x real-time playback is included.

---

## Discipline Guardrails: Rationalization Table

When under deadline, sunk-cost, or authority pressure, agents invent excuses to skip locked modules or QA gates. Every excuse below is rejected:

| Excuse | Reality |
| :--- | :--- |
| "The user is late for a posting slot; skip Gate 1 and Gate 2 and start rendering all 1,200 frames." | Rendering blind wastes 30 to 90 minutes on a broken video and still misses the slot. Gate 1 + Gate 2 take 3 minutes and catch 95% of defects. |
| "My build script exited with code 0, so the scene is bug-free." | Exit code 0 checks Python syntax, not 3D geometry, clipping, black glass, or camera framing. |
| "I can write a simpler blue gradient world inline instead of importing `studio_stage.py`." | Inline worlds routinely omit `Is Camera Ray` GI isolation and turn skin, fur, and white surfaces blue. Always import `studio_stage.py`. |
| "Two quick start/end stills are enough to check the render." | Start/end stills miss mid-timeline whip-pans, macro contact seams, and motion-blur smears. Gate 1 close-ups + Gate 2 16-shot board are mandatory. |
| "FFmpeg `ass=` or `drawtext` is faster than Pillow." | `libass` and `libfreetype` are missing from many default macOS/Windows FFmpeg builds and fail on paths with spaces. Use `compose_final.py`. |
| "I'll just hand-key the prop position on the character instead of `Child Of`." | Hand-keyed attached props drift and clip between keyframes under spline interpolation. Use `attach_child_of()`. |
| "Loudness passed `-12.8 LUFS`, so the voiceover must be fine." | BGM alone can normalize to `-12.8 LUFS` while VO is completely muted. Both `VO RMS >= 0.03` and decoded MP4 audio verification are required. |

## Red Flags (STOP and Fix Before Proceeding)
- Writing custom world background nodes, lighting colors, or `AgX` boilerplate outside `templates/blender/studio_stage.py`
- Starting a full PNG render before Gate 1 (Lookdev + 1:1 Contacts) and Gate 2 (16-Shot Board + Cold Reviewer) both return `READY`
- Hardcoding personal home directory paths or single-OS font paths
- Passing `afade=t=out` without `st=`, or placing `-ss`/`-t` after `-i` alongside `atempo`
- Claiming full motion approval from still images alone (always note that human 1x playback confirms smooth motion)
