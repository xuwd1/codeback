#!/usr/bin/env bash
set -euo pipefail

TAP_NAME="local/codeback"
FORMULA_NAME="${TAP_NAME}/codeback"
SSHD_CONF="/etc/ssh/sshd_config.d/99-codeback.conf"

if brew list --formula "${FORMULA_NAME}" >/dev/null 2>&1 || brew list --formula codeback >/dev/null 2>&1; then
  HOMEBREW_NO_AUTO_UPDATE=1 brew uninstall codeback
fi

if brew tap | grep -qx "${TAP_NAME}"; then
  HOMEBREW_NO_AUTO_UPDATE=1 brew cleanup -s "${FORMULA_NAME}" >/dev/null 2>&1 || true
  HOMEBREW_NO_AUTO_UPDATE=1 brew untap "${TAP_NAME}"
fi

CACHE_DIR="$(brew --cache)/codeback--git"
if [[ -e "${CACHE_DIR}" ]]; then
  rm -rf "${CACHE_DIR}"
fi

if [[ -e "${SSHD_CONF}" ]]; then
  echo "Note: ${SSHD_CONF} was not removed automatically. Remove it manually if no longer needed:"
  echo "  sudo rm -f ${SSHD_CONF}"
fi
