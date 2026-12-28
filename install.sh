#!/usr/bin/env bash
# Arch Linux / generic Linux installer for daily-driver-suite
# Sets up a dedicated venv, installs hyprdeck, commute-brief, and recomp-lp,
# symlinks CLIs to ~/.local/bin, installs Fish completions, and optionally
# enables the 06:45 AM IST commute-brief systemd user timer.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="${REPO_DIR}/.venv"
LOCAL_BIN="${HOME}/.local/bin"
FISH_COMP_DIR="${HOME}/.config/fish/completions"
SYSTEMD_USER_DIR="${HOME}/.config/systemd/user"

ENABLE_TIMER=false
SKIP_PWA=false

for arg in "$@"; do
  case "$arg" in
    --enable-timer) ENABLE_TIMER=true ;;
    --skip-pwa) SKIP_PWA=true ;;
    -h|--help)
      echo "Usage: ./install.sh [--enable-timer] [--skip-pwa]"
      echo "  --enable-timer  Install & enable 06:45 AM commute-brief systemd user timer"
      echo "  --skip-pwa      Skip npm install & build for recomp-planner PWA"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 1
      ;;
  esac
done

echo "==> [1/4] Setting up Python virtual environment in ${VENV_DIR}"
if [ ! -d "${VENV_DIR}" ]; then
  python3 -m venv "${VENV_DIR}"
fi
"${VENV_DIR}/bin/pip" install --upgrade pip >/dev/null
"${VENV_DIR}/bin/pip" install -e "${REPO_DIR}/hyprdeck" -e "${REPO_DIR}/commute-brief" -e "${REPO_DIR}/recomp-planner/python_solver"

echo "==> [2/4] Linking CLIs into ${LOCAL_BIN}"
mkdir -p "${LOCAL_BIN}"
for bin in hyprdeck commute-brief recomp-lp; do
  ln -sf "${VENV_DIR}/bin/${bin}" "${LOCAL_BIN}/${bin}"
  echo "    linked ${LOCAL_BIN}/${bin}"
done

if [ -f "${REPO_DIR}/hyprdeck/completions/hyprdeck.fish" ]; then
  mkdir -p "${FISH_COMP_DIR}"
  cp "${REPO_DIR}/hyprdeck/completions/hyprdeck.fish" "${FISH_COMP_DIR}/hyprdeck.fish"
  echo "    installed Fish completions to ${FISH_COMP_DIR}/hyprdeck.fish"
fi

if [ "${ENABLE_TIMER}" = true ]; then
  echo "==> [3/4] Installing systemd --user timer for 06:45 AM commute-brief"
  mkdir -p "${SYSTEMD_USER_DIR}"
  sed "s|%h/daily-driver-suite|${REPO_DIR}|g" \
    "${REPO_DIR}/commute-brief/systemd/commute-brief.service" \
    > "${SYSTEMD_USER_DIR}/commute-brief.service"
  cp "${REPO_DIR}/commute-brief/systemd/commute-brief.timer" "${SYSTEMD_USER_DIR}/commute-brief.timer"
  if command -v systemctl >/dev/null 2>&1; then
    systemctl --user daemon-reload || true
    systemctl --user enable --now commute-brief.timer || true
    echo "    enabled commute-brief.timer (06:45 AM daily)"
  fi
else
  echo "==> [3/4] Skipping systemd timer (pass --enable-timer to install 06:45 AM schedule)"
fi

if [ "${SKIP_PWA}" = false ] && command -v npm >/dev/null 2>&1; then
  echo "==> [4/4] Building recomp-planner PWA"
  (cd "${REPO_DIR}/recomp-planner" && npm install && npm run build)
else
  echo "==> [4/4] Skipping recomp-planner PWA build"
fi

echo ""
echo "Done! Make sure ${LOCAL_BIN} is in your PATH (in Fish: fish_add_path ~/.local/bin)."
echo "Try:"
echo "  hyprdeck --dry-run"
echo "  commute-brief generate --out-dir ~/commute-reads"
echo "  recomp-lp --day wednesday"
