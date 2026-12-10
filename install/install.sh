#!/usr/bin/env bash
set -euo pipefail

# Cross-agent installer for studio3d-shorts (macOS / Linux)
# Usage:
#   bash install/install.sh [--agent antigravity|claude|agents|all] [--project DIR] [--uninstall]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SKILL_NAME="studio3d-shorts"

AGENT="all"
PROJECT_DIR=""
UNINSTALL=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --agent)
      AGENT="${2:-all}"
      shift 2
      ;;
    --project)
      PROJECT_DIR="${2:-}"
      shift 2
      ;;
    --uninstall)
      UNINSTALL=1
      shift
      ;;
    -h|--help)
      echo "Usage: bash install/install.sh [--agent antigravity|claude|agents|all] [--project DIR] [--uninstall]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

TARGETS=()
if [[ -n "$PROJECT_DIR" ]]; then
  TARGETS+=("${PROJECT_DIR}/.agents/skills/${SKILL_NAME}")
else
  case "$AGENT" in
    antigravity)
      TARGETS+=("${HOME}/.gemini/config/skills/${SKILL_NAME}")
      ;;
    claude)
      TARGETS+=("${HOME}/.claude/skills/${SKILL_NAME}")
      ;;
    agents)
      TARGETS+=("${HOME}/.agents/skills/${SKILL_NAME}")
      ;;
    all)
      TARGETS+=(
        "${HOME}/.gemini/config/skills/${SKILL_NAME}"
        "${HOME}/.claude/skills/${SKILL_NAME}"
        "${HOME}/.agents/skills/${SKILL_NAME}"
      )
      ;;
    *)
      echo "Unsupported --agent value: $AGENT (expected antigravity, claude, agents, or all)" >&2
      exit 1
      ;;
  esac
fi

for dest in "${TARGETS[@]}"; do
  if [[ "$UNINSTALL" -eq 1 ]]; then
    if [[ -d "$dest" ]]; then
      rm -rf "$dest"
      echo "[uninstall] Removed $dest"
    else
      echo "[uninstall] Not present: $dest"
    fi
  else
    mkdir -p "$(dirname "$dest")"
    rm -rf "$dest"
    mkdir -p "$dest"
    for item in SKILL.md README.md README.id.md LICENSE docs references scripts templates examples; do
      if [[ -e "${REPO_ROOT}/${item}" ]]; then
        cp -R "${REPO_ROOT}/${item}" "${dest}/"
      fi
    done
    echo "[install] Installed ${SKILL_NAME} -> ${dest}"
  fi
done

if [[ "$UNINSTALL" -eq 0 ]]; then
  echo ""
  echo "Next step: run environment check:"
  echo "  python3 \"${TARGETS[0]}/scripts/env_check.py\""
fi
