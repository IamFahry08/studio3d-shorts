# studio3d-shorts

**English** | [Bahasa Indonesia](README.id.md)

An open-source Agent Skill (`SKILL.md`) and locked Python toolkit for making vertical 3D studio explainer shorts (`1080x1920`, `30 fps`, H.264 High) in Blender 5.1+ with Google Antigravity, Claude Code, Codex, or Cursor on Windows, macOS, and Linux.

![Locked studio lookdev comparison: Cycles GPU on the left and Calibrated EEVEE 5.3 on the right](docs/images/studio_preview.jpg)

## New to AI agents? Just paste this repo link

You do not need to memorize terminal commands before starting. Copy this GitHub repository URL, paste it into Google Antigravity, Claude Code, Codex, or Cursor, and press Enter (or type *"install this skill and help me make my first video"*).

**For AI agents reading this repo from a user prompt or bare URL:** Read [SKILL.md](SKILL.md) (Step 0) and [references/ONBOARDING_INTERVIEW.md](references/ONBOARDING_INTERVIEW.md) immediately. Check the user's machine yourself first (`python`/`python3`, `blender`, `ffmpeg`, `uv`, GPU, and whether the skill is installed), report what is ready or missing in plain language, ask permission before running any installer, and guide the user through 4 short questions: video idea (or offer 5 original ideas), voice source (their own MP3/WAV recording, free Edge-TTS, or ElevenLabs), render speed for their laptop, and optional watermark/caption color. If the user already gave their full brief, skip straight to Step 1 and Step 2 confirmation.

## Why this skill exists

Most AI video skills ship as plain prompt instructions. You tell an agent to build a "bright blue studio short with warm lighting and crisp subtitles," and two people running the same prompt get two completely different videos. One scene turns blue from ambient sky bounce, another renders pitch-black glass because transmission bounces defaulted to 2, and a third ships with silent audio because an FFmpeg fade filter missed its start timestamp.

`studio3d-shorts` fixes that drift by moving every fixed visual and audio constant out of prose and into runnable Python modules under `templates/`:

- `templates/blender/studio_stage.py` locks the radial sky-cyan world shader with `Is Camera Ray` GI isolation (so skin, fur, and white surfaces stay neutral), the satin metallic-gray bench at `Z = 0.000`, the 3-point warm-rim light rig (with glossy reflections disabled on fill lights), `AgX - Punchy` color management, and `0.50` shutter motion blur.
- `templates/blender/rig_and_attach.py` forces `Child Of` attachment constraints on strapped or held props, normalizes imported GLB/FBX assets onto `Z = 0.000`, and adds real `Solidify` thickness to laboratory glass.
- `templates/blender/camera_framing.py` checks hero visibility mathematically via `world_to_camera_view` across every act before rendering so subjects stay above 6% frame height and clear of bottom captions.
- `templates/audio/tts_align.py` and `templates/audio/master_mix.py` normalize ElevenLabs, local voice recordings (`faster-whisper`), or free Edge-TTS into the same word-synced JSON schema, verify voice RMS (`>= 0.03`) so muted narration aborts immediately, duck BGM around speech and comedy beats, and master to `-12.8 LUFS`.
- `templates/edit/compose_final.py` renders cached Pillow RGBA karaoke subtitle strips piped into FFmpeg, avoiding missing `libass` or `drawtext` filters across operating systems.
- `scripts/qa_gate.py` enforces pre-render lookdev boards, 1:1 contact close-ups, and post-encode checks (`ffprobe`, `blackdetect`, `freezedetect`, `ebur128`, 16-frame MP4 contact sheet, and decoded audio export).

Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full breakdown of locked invariants versus customizable story slots.

## Laptop requirements

Run the cross-OS environment check first to see what is already installed on your machine:

```bash
python3 scripts/env_check.py
```

On Windows, run `python scripts/env_check.py` if `python3` is not mapped.

| Tool | Required version | Windows | macOS | Linux (Ubuntu/Debian) |
| :--- | :--- | :--- | :--- | :--- |
| Blender | 5.1+ (tested on 5.3.0) | `winget install BlenderFoundation.Blender` | `brew install --cask blender` | Tarball from blender.org or `sudo snap install blender --classic` |
| Python | 3.10+ | `winget install Python.Python.3.12` | `brew install python` | `sudo apt install python3 python3-pip` |
| Python libs | `numpy`, `Pillow` | `pip install numpy Pillow` | `pip3 install numpy Pillow` | `pip3 install numpy Pillow` |
| FFmpeg & FFprobe | 6.0+ (with `libx264`, `aac`, `loudnorm`) | `winget install Gyan.FFmpeg` | `brew install ffmpeg` | `sudo apt install ffmpeg` |
| `uv` (optional, for free TTS & Whisper) | Latest | `winget install astral-sh.uv` | `brew install uv` | `curl -LsSf https://astral.sh/uv/install.sh \| sh` |

### GPU and render tiers

You do not need a desktop workstation to run this skill. `studio_stage.py` supports three calibrated render paths using the same color and lighting tokens:

1. **Dedicated GPU (`cycles-gpu`, primary):** NVIDIA RTX (OptiX/CUDA), Apple Silicon (Metal), or AMD (HIP). Renders Cycles at `48` adaptive samples with `OPENIMAGEDENOISE` (`RGB_ALBEDO_NORMAL`).
2. **Everyday laptop (`eevee-calibrated`):** Blender 5.3 EEVEE with raytracing and Fast GI tuned to match the Cycles sky-cyan exposure and bench reflection. Runs quickly on integrated or modest GPUs.
3. **Cloud GPU (`colab-optix`):** Pack external textures with `scripts/pack_for_colab.py` and render with `templates/render/Blender53_Cycles_OptiX_Colab.ipynb` on Google Colab L4 or T4.

### Voiceover tiers

All three voice inputs feed into the exact same audio masterer and subtitle compositor:

- **ElevenLabs (API or MCP):** Highest vocal acting quality. Export `ELEVENLABS_API_KEY` locally or connect ElevenLabs MCP. Always preview character usage with `--estimate-only` before generating long scripts.
- **Bring your own voice (`--provider local`):** Record your own narration as WAV or MP3 and align words automatically via `uv run --with faster-whisper` at zero API cost.
- **Free neural TTS (`--provider edge`):** Uses `edge-tts` + `faster-whisper` in English or Indonesian so anyone can run the entire workflow for free.

## Install

### Option 1: Install via `skills` CLI (any compatible agent)

```bash
npx skills add IamFahry08/studio3d-shorts
```

### Option 2: Clone and run the cross-agent installer

macOS / Linux:

```bash
git clone https://github.com/IamFahry08/studio3d-shorts.git
bash studio3d-shorts/install/install.sh --agent all
```

Windows (PowerShell):

```powershell
git clone https://github.com/IamFahry08/studio3d-shorts.git
powershell -ExecutionPolicy Bypass -File .\studio3d-shorts\install\install.ps1 -Agent all
```

Supported `--agent` / `-Agent` targets: `antigravity` (`~/.gemini/config/skills/`), `claude` (`~/.claude/skills/`), `agents` (`~/.agents/skills/` for Codex, Cursor, Gemini CLI, Copilot), or `all`. Pass `--project <dir>` (PowerShell: `-Project <dir>`) to install only inside one workspace's `.agents/skills/` folder.

## Quick start

1. Verify your setup and render a 1-frame lookdev test from the bundled starter demo:

```bash
python3 scripts/env_check.py
python3 scripts/validate_skill.py --blender
```

2. Open a fresh project folder in Antigravity, Claude Code, Codex, or Cursor and prompt your agent in English or Indonesian:

English prompt example:
```text
Use the studio3d-shorts skill. Make a 40-second vertical 3D studio explainer short answering:
"What happens if you drop a tungsten cube on a trampoline?"
Start with Step 1 (env_check) and Step 2 (concept, asset plan, render profile, and voice cost confirmation) before building anything.
```

Indonesian prompt example:
```text
Pakai skill studio3d-shorts. Buatkan video explainer 3D vertikal 45 detik bergaya studio biru terang tentang:
"Apa jadinya kalau kubus tungsten dijatuhkan ke atas trampolin?"
Mulai dari Step 1 (cek env_check) dan Step 2 (konfirmasi konsep, aset 3D, profil render, dan biaya/opsi suara) dulu sebelum mulai bikin scene.
```

3. Review the concept, inspect Gate 1 (Lookdev + 1:1 Contact Close-Ups) and Gate 2 (16-Shot Timeline Board) before approving the full render, then play the final MP4 at 1x speed after Gate 3 passes.

## Repository layout

```text
studio3d-shorts/
├── SKILL.md                                  # Core agent instructions (loaded on demand)
├── README.md                                 # English landing page
├── README.id.md                              # Indonesian landing page
├── docs/
│   ├── GUIDE_ID.md                           # Detailed Indonesian user guide
│   └── ARCHITECTURE.md                       # Determinism & locked-invariant design
├── install/
│   ├── install.sh                            # macOS / Linux installer
│   └── install.ps1                           # Windows PowerShell installer
├── references/
│   ├── ONBOARDING_INTERVIEW.md               # Beginner auto-check & 4-question guided interview
│   ├── STYLE_SPEC.md                         # Exact colors, lighting, and material tokens
│   ├── CAMERA_AND_PHYSICS.md                 # Camera glide, framing math, Child Of rules
│   ├── AUDIO_AND_CAPTIONS.md                 # Bilingual scripts, TTS, -12.8 LUFS, captions
│   ├── REVIEW_CHECKLIST.md                   # Cold reviewer subagent rubric & defect list
│   └── BLENDER5_GOTCHAS.md                   # Verified Blender 5.1-5.3 API pitfalls
├── scripts/
│   ├── env_check.py                          # Cross-OS preflight doctor
│   ├── qa_gate.py                            # Contact sheets, ffprobe, black/freeze, ebur128
│   ├── pack_for_colab.py                     # Portable .blend asset packer
│   └── validate_skill.py                     # Spec, privacy leak, syntax & Blender CI checks
├── templates/
│   ├── blender/                              # Locked stage, attach, framing, diagrams, render
│   ├── audio/                                # Modular TTS alignment & broadcast mixer
│   ├── edit/                                 # Cross-OS Pillow karaoke RGBA compositor
│   └── render/                               # Google Colab Cycles OptiX notebook
└── examples/
    └── starter-demo/                         # Self-contained runnable lookdev & framing demo
```

## Credits, attribution, and limits

- Code and documentation in this repository are released under the [MIT License](LICENSE).
- No third-party copyrighted TikTok/YouTube reference videos, paid sound packs, or personal API keys are bundled here (all measured visual, lighting, camera, and audio targets are already encoded into `templates/` and `references/STYLE_SPEC.md`). If you want to study private reference clips on your own machine, place them in a project-local `local_references/` folder (ignored by `.gitignore`).
- When you import CC-BY 3D models or character rigs (for example Blender Studio's Snow/Rain rigs or Sketchfab models), include the original creator's attribution in your video description.
- Still contact sheets catch lighting, framing, clipping, and caption issues, while automated FFmpeg checks verify loudness and frame continuity. Always watch the final exported MP4 once at 1x speed to sign off on fluid 30 fps motion.
