# Bilingual Script, Voiceover, Audio Mix & Captions (`AUDIO_AND_CAPTIONS.md`)

## 1. Script Structure & Bilingual Pacing
Write punchy, concrete spoken scripts targeting **35 to 55 seconds** (`95 to 155` words at `1.10x to 1.18x` energetic explainer pace):
1. **Hook (0 to 6s):** Open immediately on a vivid physical "what-if" question while showing the exact object in motion.
   - English example: *"What happens if you strap buttered toast to a cat's back and drop it?"*
   - Indonesian example: *"Woi, apa jadinya kalau roti mentega kamu ikat ke punggung kucing lalu dijatuhkan?"*
2. **Rule #1 (6 to 14s):** Demonstrate the first physical law clearly with a clean visual vector.
3. **Rule #2 / Twist (14 to 22s):** Introduce the competing force or absurd constraint.
4. **Collision / Paradox (22 to 34s):** Combine both mechanisms in real time (macro close-up + continuous spin/escalation).
5. **Climax Machine / Payoff (34 to 45s):** Push the premise to its physical extreme (turbine, structural failure, thermal glow).
6. **Dry Punchline Outro (45 to 52s):** One short relatable punchline. Never end with generic AI filler like "Follow for more amazing science facts!".

### Bilingual Pronunciation Tips
- **Indonesian (`id`):** Spell foreign tech/slang words phonetically in `script_tts.txt` if a neural voice mispronounces them (for example `te-es-la`, `er-pe-em`, `gref-i-ti`), then restore clean spelling (`Tesla`, `RPM`, `gravity`) in `words_final.json` before rendering captions.
- **English (`en`):** Write spoken numbers cleanly (`nine thousand volts` in TTS if needed, normalized to `9,000V` in display captions).

## 2. Three Modular Voice Providers (`templates/audio/tts_align.py`)
Every provider outputs the exact same `audio/vo_raw.wav` (`48 kHz` stereo) and `audio/words_raw.json`:
1. **ElevenLabs (`--provider elevenlabs` or ElevenLabs MCP):** Best acting and voice texture. Always run `--estimate-only` (or check account balance) before generating paid audio. Read `ELEVENLABS_API_KEY` from the environment; never commit keys.
2. **Bring-Your-Own-Voice (`--provider local --audio my_vo.wav`):** Zero API cost. Record clean speech without music, then align word timestamps automatically via `uv run --with faster-whisper`.
3. **Free Neural TTS (`--provider edge --lang en|id`):** Zero API cost via `uv run --with edge-tts` + `faster-whisper`. Great for prototyping or global users without paid API keys.

## 3. Broadcast Audio Mixing Rules (`templates/audio/master_mix.py`)
Create `mix_plan.json` pointing to `vo_raw.wav`, `words_raw.json`, act slices (`raw_start`, `raw_end`, `gap_after`, `meme_drop`), and optional `sfx_events`:
- **Never use `-ss`/`-t` after `-i` alongside `atempo`:** `master_mix.py` enforces sample-accurate `atrim=start=...:end=...,asetpts=PTS-STARTPTS` strictly before `atempo`.
- **Never pass `afade=t=out` without `st=`:** Without `st=`, FFmpeg defaults to `st=0.0` and mutes the clip after 25 ms. `master_mix.py` handles all clip fades in NumPy.
- **Mandatory VO RMS Guard:** `master_mix.py` aborts with `RuntimeError` if `VO RMS < 0.03`, preventing silent-voiceover bugs from ever reaching encode.
- **Comedy / Meme Timing Rule:** When placing an optional comedy SFX or meme clip in a beat gap (`meme_drop: true`), `master_mix.py` automatically dips BGM by `-24 dB` inside that pocket and leaves ~0.15s breathing room so the punchline lands cleanly. (Users supply their own royalty-free/local SFX clips; no copyrighted audio is bundled in this repository.)
- **Broadcast Target:** 2-pass linear FFmpeg `loudnorm` to **`-12.8 LUFS`**, True Peak **`-1.0 dBTP`**, `LRA 3 to 5 LU`.

## 4. Clean Karaoke Captions & Watermark (`templates/edit/compose_final.py`)
- **Cross-OS Stability:** Captions render via Pillow into cached `1080x300` RGBA strips piped over `stdin` to FFmpeg `overlay`. Zero dependency on FFmpeg `libass`, `drawtext`, or macOS `swiftc`.
- **Typography:** Bold sans/rounded bold (`76 px` base, `84 px` active word pop, auto-scaled to fit `<= 940 px`), white fill with `7 px` dark outline (`#0c1018`) and soft blurred drop shadow, **no opaque dark box**.
- **Active Highlight:** `--accent gold` (`#ffe526`, default) or `--accent cyan` (`#2de8ff`).
- **Position:** Centered at `y = 1470` (`76.5%` vertical height, cleanly above platform caption bars).
- **Optional Watermark:** Pass `--watermark "YourHandle"` for subtle white `34 px` text at `30%` opacity centered at `y = 250`. Leave empty for no watermark.

## 5. Social Post Caption Format (Anti-AI)
Deliver one concise, human-sounding single line plus 5 relevant hashtags (no emojis, no promotional filler):
- English pattern: `Strapping Buttered Toast to a Cat for Free Electricity?! #science #physics #3danimation #shorts #whatif`
- Indonesian pattern: `Ikat Roti Mentega ke Punggung Kucing Biar Listrik Gratis?! #faktaunik #faktamenarik #sains #animasi3d #fyp`
