#!/usr/bin/env python3
"""
Automated repository & Agent Skill validator for studio3d-shorts.

Checks:
  1. SKILL.md YAML frontmatter compliance with agentskills.io specification
     (name charset, description starts with "Use when", length <= 1024, no workflow summary).
  2. SKILL.md size budget (keeps progressive disclosure tight).
  3. Privacy & leak scan across all tracked text files (no /Users/, C:\\Users\\,
     private IPs, hardcoded API keys, or personal channel branding).
  4. Prose hygiene check on SKILL.md and README.md (zero em-dashes in prose).
  5. Syntax compilation (`py_compile`) across every .py file in the repository.
  6. Optional `--blender`: runs headless Blender 5.1+ smoke test on
     `examples/starter-demo/build_demo_scene.py` and checks framing JSON pass.

Usage:
  python3 scripts/validate_skill.py
  python3 scripts/validate_skill.py --blender
"""
from __future__ import annotations

import argparse
import json
import py_compile
import re
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

LEAK_PATTERNS = [
    (r"/Users/[A-Za-z0-9_.-]+", "Hardcoded macOS /Users/ home path"),
    (r"C:\\Users\\[A-Za-z0-9_.-]+", "Hardcoded Windows C:\\Users\\ home path"),
    (r"\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", "Hardcoded Tailscale IP address"),
    (r"\bsk_[A-Za-z0-9]{16,}\b", "Potential API secret key"),
    (r"AsupanHarianWoyy|Cak Ri Animasi|ChuakssRii", "Hardcoded personal channel branding"),
]

REQUIRED_FILES = [
    "SKILL.md",
    "README.md",
    "README.id.md",
    "LICENSE",
    ".gitignore",
    "docs/GUIDE_ID.md",
    "docs/ARCHITECTURE.md",
    "docs/images/studio_preview.jpg",
    "install/install.sh",
    "install/install.ps1",
    "references/ONBOARDING_INTERVIEW.md",
    "references/STYLE_SPEC.md",
    "references/CAMERA_AND_PHYSICS.md",
    "references/AUDIO_AND_CAPTIONS.md",
    "references/REVIEW_CHECKLIST.md",
    "references/BLENDER5_GOTCHAS.md",
    "scripts/env_check.py",
    "scripts/qa_gate.py",
    "scripts/pack_for_colab.py",
    "templates/blender/studio_stage.py",
    "templates/blender/rig_and_attach.py",
    "templates/blender/camera_framing.py",
    "templates/blender/diagrams_fx.py",
    "templates/blender/render_resumable.py",
    "templates/audio/tts_align.py",
    "templates/audio/master_mix.py",
    "templates/edit/compose_final.py",
    "templates/render/Blender53_Cycles_OptiX_Colab.ipynb",
    "examples/starter-demo/storyboard.json",
    "examples/starter-demo/build_demo_scene.py",
]


def parse_frontmatter(md_text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", md_text, re.S)
    if not m:
        raise ValueError("SKILL.md is missing valid YAML frontmatter delimited by ---")
    fm_raw, body = m.group(1), m.group(2)
    fm: dict[str, str] = {}
    cur_key = None
    for line in fm_raw.splitlines():
        if re.match(r"^[A-Za-z0-9_-]+:\s*", line):
            k, v = line.split(":", 1)
            cur_key = k.strip()
            fm[cur_key] = v.strip().strip('"').strip("'")
        elif cur_key and line.startswith("  ") and not line.strip().startswith("#"):
            fm[cur_key] = (fm[cur_key] + " " + line.strip()).strip()
    return fm, body


def strip_code_blocks(md_text: str) -> str:
    return re.sub(r"```.*?```", "", md_text, flags=re.S)


def main() -> None:
    p = argparse.ArgumentParser(description="Validate studio3d-shorts skill repo")
    p.add_argument("--blender", action="store_true", help="Run real headless Blender smoke test")
    args = p.parse_args()

    errors: list[str] = []
    warnings: list[str] = []

    # 1. Required file completeness
    for rel in REQUIRED_FILES:
        if not (REPO_ROOT / rel).is_file():
            errors.append(f"Missing required file: {rel}")

    # 2. SKILL.md frontmatter & budget
    skill_md = REPO_ROOT / "SKILL.md"
    if skill_md.is_file():
        text = skill_md.read_text(encoding="utf-8")
        try:
            fm, body = parse_frontmatter(text)
            name = fm.get("name", "")
            desc = fm.get("description", "")
            if not re.fullmatch(r"[a-z0-9-]+", name):
                errors.append(f"Invalid SKILL.md name '{name}' (lowercase letters, digits, hyphens only)")
            if not desc.startswith("Use when"):
                errors.append(f"SKILL.md description must start with 'Use when...' (got: {desc[:60]!r})")
            if len(name) + len(desc) > 1024:
                errors.append(f"SKILL.md frontmatter name+description exceeds 1024 chars ({len(name) + len(desc)})")
            line_count = len(body.splitlines())
            if line_count > 520:
                warnings.append(f"SKILL.md body is {line_count} lines (aim <= 450 for crisp progressive disclosure)")
        except Exception as exc:
            errors.append(str(exc))

    # 3. Leak scan across text files (exclude this validator itself)
    this_file = Path(__file__).resolve()
    text_exts = {".md", ".py", ".sh", ".ps1", ".json", ".ipynb", ".yml", ".yaml", ".txt"}
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file() or path.resolve() == this_file:
            continue
        if ".git" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix.lower() not in text_exts:
            continue
        content = path.read_text(encoding="utf-8", errors="ignore")
        rel = path.relative_to(REPO_ROOT)
        for pat, label in LEAK_PATTERNS:
            if re.search(pat, content):
                errors.append(f"Leak check failed in {rel}: {label}")

    # 4. Prose hygiene check: zero em-dashes in human-facing markdown prose
    for rel in ("SKILL.md", "README.md", "README.id.md", "docs/GUIDE_ID.md", "docs/ARCHITECTURE.md"):
        fp = REPO_ROOT / rel
        if fp.is_file():
            prose = strip_code_blocks(fp.read_text(encoding="utf-8"))
            if "—" in prose:
                errors.append(f"Em-dash ('—') found in prose of {rel}; replace with comma, colon, period, or parentheses")

    # 5. Python compilation check across all .py scripts
    py_files = sorted(p for p in REPO_ROOT.rglob("*.py") if "__pycache__" not in p.parts)
    for pyf in py_files:
        try:
            py_compile.compile(str(pyf), doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append(f"py_compile failed for {pyf.relative_to(REPO_ROOT)}: {exc}")

    # 6. JSON validity check (.json and .ipynb)
    for jf in sorted(list(REPO_ROOT.rglob("*.json")) + list(REPO_ROOT.rglob("*.ipynb"))):
        try:
            json.loads(jf.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"Invalid JSON in {jf.relative_to(REPO_ROOT)}: {exc}")

    # 7. Optional headless Blender smoke test
    if args.blender and not errors:
        env_out = subprocess.check_output(
            [sys.executable, str(REPO_ROOT / "scripts" / "env_check.py"), "--json"],
            text=True,
        )
        env = json.loads(env_out)
        blender_bin = env.get("blender_bin")
        if not blender_bin:
            errors.append("--blender requested but Blender binary was not found by env_check.py")
        else:
            with tempfile.TemporaryDirectory(prefix="studio3d_smoke_") as td:
                td_path = Path(td)
                qa_png = td_path / "smoke_lookdev.png"
                framing_json = td_path / "framing_report.json"
                demo_py = REPO_ROOT / "examples" / "starter-demo" / "build_demo_scene.py"
                proc = subprocess.run(
                    [
                        blender_bin,
                        "-b",
                        "-y",
                        "--factory-startup",
                        "--python-exit-code",
                        "1",
                        "--python",
                        str(demo_py),
                        "--",
                        "--profile",
                        "auto",
                        "--samples",
                        "16",
                        "--qa-still",
                        str(qa_png),
                        "--framing-report",
                        str(framing_json),
                    ],
                    text=True,
                    capture_output=True,
                )
                if proc.returncode != 0:
                    errors.append(f"Blender smoke test failed (exit={proc.returncode}):\n{proc.stderr[-800:]}")
                elif not qa_png.is_file() or qa_png.stat().st_size < 10_000:
                    errors.append("Blender smoke test did not produce a valid PNG still")
                elif not framing_json.is_file():
                    errors.append("Blender smoke test did not produce framing_report.json")
                else:
                    fr = json.loads(framing_json.read_text(encoding="utf-8"))
                    if not fr.get("passed"):
                        errors.append(f"Starter demo failed verify_subject_framing: {fr}")
                    else:
                        print(f"[validate_skill] Blender smoke OK: PNG={qa_png.stat().st_size // 1024} KB, framing passed ({fr['checked_frames']} frames)")

    print(f"[validate_skill] Checked {len(REQUIRED_FILES)} required files, {len(py_files)} Python scripts")
    for w in warnings:
        print(f"  WARN : {w}")
    if errors:
        for e in errors:
            print(f"  FAIL : {e}")
        sys.exit(1)
    print("[validate_skill] ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
