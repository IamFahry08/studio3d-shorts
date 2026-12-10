# Zero-Friction Beginner Onboarding & Guided Interview (`ONBOARDING_INTERVIEW.md`)

Load this file whenever a user pastes only the GitHub repository URL, asks to install or try the skill without giving project details, or seems unfamiliar with Python, Blender, or AI agent workflows.

Goal: make a complete beginner feel guided in plain human language, while never slowing down an experienced user who already supplied their full brief.

## 1. Detect User Mode First

- **Beginner / Bare-Link Mode:** The user pasted only the GitHub URL, said "install this skill and show me how to use it", or asked to make a video without specifying topic, voice source, or render preference. Run **Stage A -> Stage B** below.
- **Power-User Fast-Track:** The user already gave a concrete topic/script, voice choice, and render preference in their first message. Run the laptop check silently, skip any question already answered, confirm only missing choices and paid API estimates, and proceed directly to Step 3.

## 2. Stage A: Automatic Zero-Dependency Laptop Check (Never Quiz Beginners on Tech Specs)

Do **not** ask the user whether they have Python, Blender, or FFmpeg installed. Check the machine yourself first.

### Step A1: Check Core Binaries Without Assuming Python Exists
- **macOS / Linux:**
  ```bash
  command -v python3 python blender ffmpeg ffprobe uv git || true
  ```
- **Windows (PowerShell):**
  ```powershell
  foreach ($cmd in @("python","python3","blender","ffmpeg","ffprobe","uv","git")) {
    $hit = Get-Command $cmd -ErrorAction SilentlyContinue
    Write-Host "$cmd : $(if ($hit) { $hit.Source } else { 'MISSING' })"
  }
  ```

### Step A2: Run Full Environment Doctor When Python Exists
If `python3` or `python` is found (and the skill files exist locally), immediately run:
```bash
python3 scripts/env_check.py --json
```
*(Use `python` on Windows when `python3` is not mapped.)*

### Step A3: Report Plain-Language Status & Ask Permission Before Installing
Translate the result into a short, friendly checklist in the user's language (no raw stack traces, no wall of terminal commands dumped upfront):
- Show what is ready vs missing in one short list (for example: Blender 5.1+, Python + Pillow/numpy, FFmpeg, optional `uv`, GPU profile, and whether `studio3d-shorts` is installed into the agent's skills folder yet).
- **If anything is missing:** Ask one simple question: *"Would you like me to install the missing free tools (and install this skill) for you now, or would you rather see the manual download steps?"* Wait for approval before running any installer (`winget`, `brew`, `apt`, `pip`, `install.sh`, or `install.ps1`).
- **If everything is ready:** Tell the user their laptop is ready in one sentence and note the recommended render speed tier based on their detected GPU.

## 3. Stage B: Friendly 4-Question Guided Interview

Match the user's language (`en` or `id`; if the user only pasted a bare URL with zero words, default to English and mention right away that they can reply in Bahasa Indonesia if they prefer).

If your agent harness supports interactive multiple-choice prompts, use them; otherwise present these 4 plain numbered questions cleanly in one short message:

1. **Video Idea & Language (Ide Dasar & Bahasa):**
   - Already have a specific topic/idea?
   - Already have a finished narration script?
   - Not sure yet and want 5 original absurd-science / what-if ideas first?
   *(Also confirm whether the narration and captions should be in English or Bahasa Indonesia.)*

2. **Voiceover / MP3 Source (Pilihan Suara / MP3):**
   - **Your own MP3 / WAV recording (free):** Record your own voice without background music and send the file.
   - **Free built-in AI voice (`Edge-TTS`, $0):** Ready immediately in English or Indonesian with no account required.
   - **ElevenLabs AI voice:** Most expressive voice acting; requires an ElevenLabs API key or connected MCP (agent always checks exact credit cost before generating).

3. **Render Speed on This Laptop (Mode Render):**
   Tailor the recommended first option directly to what Stage A detected on their machine:
   - If RTX / Apple Silicon GPU was detected: recommend **Local GPU (`cycles-gpu`)**, with fast local **`eevee-calibrated`** as an option.
   - If no dedicated GPU was detected: recommend **Fast Local (`eevee-calibrated`)** or **Cloud GPU (`Google Colab`)** using the bundled notebook.

4. **Finishing Touches (Opsional):**
   - Subtle top-center channel watermark text (or leave clean with no watermark)?
   - Active karaoke word highlight color: **gold** or **cyan**?
   - Optional: do you have your own local SFX or comedy/meme audio clips to include?

## 4. Reference Video Privacy Rule (If Users Ask About Reference Clips)

If a user asks whether copyrighted third-party TikTok/YouTube reference videos are included:
- Explain plainly that third-party videos are not redistributed in this public repository for copyright safety.
- All measured visual, lighting, camera, loudness, and caption rules are already locked inside `templates/` and `references/STYLE_SPEC.md`.
- If the user wants to study their own private reference clips locally on their machine, they can place them inside a project-local `local_references/` folder (ignored by `.gitignore`), and the agent will analyze pacing and framing locally without ever copying scripts, characters, or footage.
