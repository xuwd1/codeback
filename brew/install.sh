#!/usr/bin/env bash
set -euo pipefail

BREW_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${BREW_DIR}/.." && pwd)"
TAP_NAME="local/codeback"
BREW_REPO="$(brew --repository)"
TAP_FORMULA_DIR="${BREW_REPO}/Library/Taps/local/homebrew-codeback/Formula"
TARGET_FORMULA="${TAP_FORMULA_DIR}/codeback.rb"

if [[ ! -d "${TAP_FORMULA_DIR}" ]]; then
  HOMEBREW_NO_AUTO_UPDATE=1 brew tap-new --no-git "${TAP_NAME}"
  brew developer off >/dev/null 2>&1 || true
fi

BRANCH="$(git -C "${REPO_ROOT}" rev-parse --abbrev-ref HEAD)"
if [[ "${BRANCH}" == "HEAD" ]]; then
  LOCAL_URL_LINE="  url \"file://${REPO_ROOT}\", using: :git"
else
  LOCAL_URL_LINE="  url \"file://${REPO_ROOT}\", using: :git, branch: \"${BRANCH}\""
fi

REPO_ROOT="${REPO_ROOT}" LOCAL_URL_LINE="${LOCAL_URL_LINE}" python3 - "${BREW_DIR}/codeback.rb" "${TARGET_FORMULA}" <<'PY'
import os
import pathlib
import sys

src = pathlib.Path(sys.argv[1]).read_text()
dst = pathlib.Path(sys.argv[2])
lines = src.splitlines()
out = []
replaced = False
for line in lines:
    if not replaced and line.lstrip().startswith("url "):
        out.append(os.environ["LOCAL_URL_LINE"])
        replaced = True
    else:
        out.append(line)
dst.write_text("\n".join(out) + "\n")
PY

if brew list --formula "${TAP_NAME}/codeback" >/dev/null 2>&1; then
  HOMEBREW_NO_AUTO_UPDATE=1 brew reinstall "${TAP_NAME}/codeback"
else
  HOMEBREW_NO_AUTO_UPDATE=1 brew install "${TAP_NAME}/codeback"
fi
