# Pre-Render & Post-Encode Review Checklist (`REVIEW_CHECKLIST.md`)

Use this checklist at Gate 1 (Lookdev + 1:1 Contacts), Gate 2 (16-Shot Timeline Board), and Gate 3 (Final MP4 Audit).

## 1. Cold Independent Reviewer Subagent Protocol
Do not rely solely on self-review in the same conversation thread where you wrote the code. When your agent harness supports subagents, dispatch a **fresh-context reviewer subagent** with ONLY the rendered images, target style rules, and beat descriptions (withhold your own claim that "it looks good").

### Reviewer Prompt Template
```text
You are a strict senior 3D lookdev and animation art director reviewing work-in-progress frames for a vertical (1080x1920, 30 fps) bright sky-cyan studio 3D explainer short.
Judge ONLY what is visibly rendered in the attached images. Be blunt and specific. Do not edit files.

Target standard:
- Clean radial sky-cyan studio background (#6cd6ff center to #1496e8 edge) with ZERO blue tint contaminating warm skin, fur, bread, copper, or white surfaces.
- Satin metallic-gray tabletop at Z=0 with soft contact reflections.
- Crisp 3-point lighting with warm rim separation and ZERO rectangular white light-box reflections on glass.
- Physical thickness on glass, realistic PBR metals, zero primitive-looking humans/animals.
- Zero floating props, zero clipping/interpenetration at contact seams, hero subject >= 6% of frame height and never cropped awkwardly or buried behind lower-third captions (bottom 24%).

Beats shown in these frames: [paste beat list with frame numbers]
Files to inspect: [paste absolute image paths]

Return strictly:
1. Verdict: READY, NEEDS FIXES, or NOT ACCEPTABLE
2. Numbered defects (most severe first): frame number, exact visual flaw, concrete fix
3. What works well and must stay unchanged
```

If the verdict is `NEEDS FIXES` or `NOT ACCEPTABLE`, fix every item, re-render the affected frames/board, and send the updated board back to the reviewer until the verdict is `READY`.

## 2. Readability & Zero-Bug Defect Catalog (Check Every Gate)

### Gate 1: Hero Lookdev & 1:1 Contact Close-Ups
- [ ] **No blue GI cast:** Neutral white, tan, skin, or warm fur surfaces show clean warm-neutral tones, not cyan shadows.
- [ ] **Warm rim present:** Subject silhouette separates cleanly from the cyan background with a warm rim highlight.
- [ ] **Clean glass:** Glass cylinders/panes have visible wall thickness (`Solidify`), crisp refraction, and zero harsh white area-light rectangles reflected on them.
- [ ] **1:1 Contact seams:** Straps hug the body without gaps or mesh sinking; feet/bases sit flush on `Z = 0.000` with clean contact shadow; hands grip props accurately via `Child Of`.
- [ ] **No primitive slop:** Characters and animals have real anatomical shapes, eyes with glossy corneas, and believable shading.

### Gate 2: 16-Shot Timeline Board
- [ ] **Framing math passed:** `verify_subject_framing()` returned `passed: true` on every act keyframe.
- [ ] **Phone readability:** Hero subject occupies `>= 6%` of frame height everywhere; small props (coins, dials, labels) are angled `30 to 45 deg` so rim and detail catch light.
- [ ] **No bad tangents:** No vertical poles, struts, or bench seams line up directly behind a character's head.
- [ ] **Clean 2D-in-3D diagrams:** Emissive arrows and numbers cast zero shadows (`visible_shadow = False`) and do not overlap captions.
- [ ] **Fast frames verified with real motion blur:** Whip-pans and high-RPM spins were inspected in a real render (`shutter = 0.50`), not low-sample viewport previews.

### Gate 3: Final MP4 Audit (`scripts/qa_gate.py verify-mp4`)
- [ ] `ffprobe` confirms `1080x1920`, `30 fps`, `yuv420p`, `h264`, `aac 48000 Hz stereo`.
- [ ] `black_spans == 0` and `freeze_spans == 0`.
- [ ] `integrated_lufs` in `[-14.5, -11.5]` LUFS (target `-12.8`) and `true_peak_dbfs <= -0.5 dBFS`.
- [ ] Inspected `QA_Final_MP4_16frame.png`: crisp bold white captions with active highlight, zero text clipping past margins, zero overlap with hero subject, subtle watermark legible if enabled.
- [ ] Audited `QA_decoded_audio.mp3` (full VO audible, zero clipped syllables, clean BGM ducking, punchy meme/Foley sync).

## 3. Honest Sign-Off Boundary
Still contact sheets prove framing, lighting, shading, contact alignment, and caption placement, and automated FFmpeg checks prove loudness and zero black/frozen spans. Still images **cannot** verify 30 fps fluid motion pacing. Always state clearly when delivering the final MP4 that a quick 1x real-time playback check by the user is the final motion sign-off.
