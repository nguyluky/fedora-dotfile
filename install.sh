#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_ROOT="${HOME}/.dotfile-backup"
MODE="link"
INSTALL_TOUCHPAD=false
FORCE=false
RUN_ID=""

usage() {
  cat <<'EOF'
Usage: ./install.sh [OPTIONS]

Install dotfiles from this repository into your home directory.

Options:
  --link            Create symbolic links (default)
  --copy            Copy files instead of symlinks
  --with-touchpad   Install resource/x11-touchpad/30-touchpad.conf to /etc/X11/xorg.conf.d/
  --force           Overwrite existing backup file if backup target already exists
  -h, --help        Show this help

Examples:
  ./install.sh
  ./install.sh --copy
  ./install.sh --with-touchpad
EOF
}

log() {
  printf '[INFO] %s\n' "$*"
}

warn() {
  printf '[WARN] %s\n' "$*"
}

err() {
  printf '[ERROR] %s\n' "$*" >&2
}

timestamp() {
  date +"%Y%m%d-%H%M%S"
}

backup_path_for() {
  local target="$1"
  local rel
  rel="${target#${HOME}/}"
  printf '%s/%s/%s' "$BACKUP_ROOT" "$RUN_ID" "$rel"
}

backup_target() {
  local target="$1"
  local backup_path

  [[ -e "$target" || -L "$target" ]] || return 0

  backup_path="$(backup_path_for "$target")"

  if [[ -e "$backup_path" && "$FORCE" == false ]]; then
    err "Backup already exists: $backup_path (use --force to overwrite)"
    exit 1
  fi

  mkdir -p "$(dirname "$backup_path")"

  if [[ -e "$backup_path" || -L "$backup_path" ]]; then
    rm -rf "$backup_path"
  fi

  mv "$target" "$backup_path"
  log "Backed up $target -> $backup_path"
}

install_one() {
  local rel_path="$1"
  local src="$SCRIPT_DIR/$rel_path"
  local dst="$HOME/$rel_path"

  if [[ ! -e "$src" && ! -L "$src" ]]; then
    warn "Skip missing source: $src"
    return
  fi

  mkdir -p "$(dirname "$dst")"

  if [[ "$MODE" == "link" && -L "$dst" ]]; then
    local existing
    existing="$(readlink -f "$dst" || true)"
    if [[ -n "$existing" && "$existing" == "$(readlink -f "$src")" ]]; then
      log "Already linked: $dst"
      return
    fi
  fi

  if [[ "$MODE" == "copy" && -f "$src" && -f "$dst" && ! -L "$dst" ]]; then
    if cmp -s "$src" "$dst" 2>/dev/null; then
      log "Already up to date: $dst"
      return
    fi
  fi

  backup_target "$dst"

  if [[ "$MODE" == "link" ]]; then
    ln -s "$src" "$dst"
    log "Linked $dst -> $src"
  else
    cp -a "$src" "$dst"
    log "Copied $src -> $dst"
  fi
}

install_group() {
  local group="$1"
  local root="$SCRIPT_DIR/$group"

  if [[ ! -d "$root" ]]; then
    warn "Skip missing group: $root"
    return
  fi

  while IFS= read -r entry; do
    install_one "$group/$entry"
  done < <(find "$root" -mindepth 1 -maxdepth 1 -printf '%f\n' | sort)
}

install_touchpad_conf() {
  local src="$SCRIPT_DIR/resource/x11-touchpad/30-touchpad.conf"
  local dst_dir="/etc/X11/xorg.conf.d"
  local dst="$dst_dir/30-touchpad.conf"

  if [[ ! -s "$src" ]]; then
    warn "Touchpad config is missing or empty: $src"
    warn "Skipping touchpad config installation"
    return
  fi

  log "Installing touchpad config to $dst (sudo required)"
  sudo mkdir -p "$dst_dir"
  sudo cp "$src" "$dst"
  log "Installed touchpad config: $dst"
}

main() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      --link)
        MODE="link"
        ;;
      --copy)
        MODE="copy"
        ;;
      --with-touchpad)
        INSTALL_TOUCHPAD=true
        ;;
      --force)
        FORCE=true
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      *)
        err "Unknown argument: $1"
        usage
        exit 1
        ;;
    esac
    shift
  done

  log "Install mode: $MODE"
  log "Repository: $SCRIPT_DIR"
  RUN_ID="$(timestamp)"
  log "Backup run id: $RUN_ID"
  mkdir -p "$BACKUP_ROOT"

  # Install each app subtree under .config and .local.
  install_group ".config"
  install_group ".local"

  if [[ "$INSTALL_TOUCHPAD" == true ]]; then
    install_touchpad_conf
  fi

  log "Done"
}

main "$@"