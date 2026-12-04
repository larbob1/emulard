#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf 'Usage: %s [--prefix DIRECTORY] [--upgrade]\n' "${0##*/}"
}

prefix="$HOME/.local"
upgrade=false
while (( $# )); do
  case $1 in
    --help|-h) usage; exit 0 ;;
    --prefix)
      if [[ $# -lt 2 || -z $2 ]]; then
        usage >&2
        exit 2
      fi
      prefix=$2
      shift
      ;;
    --upgrade) upgrade=true ;;
    *) usage >&2; exit 2 ;;
  esac
  shift
done

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
target="$prefix/bin/emulard"
for tool in python3 install; do
  if ! command -v "$tool" >/dev/null; then
    printf 'Required for installation: %s\n' "$tool" >&2
    exit 1
  fi
done
mkdir -p -- "$prefix/bin"
staged=$(mktemp "$prefix/bin/.emulard.XXXXXX")
trap 'rm -f -- "$staged"' EXIT
install -m 755 -- "$source_dir/emulard.py" "$staged"
if ! ln -T -- "$staged" "$target" 2>/dev/null; then
  if [[ -L $target || ! -f $target || ! -x $target ]]; then
    printf 'Choose another --prefix or move the existing file first: %s\n' "$target" >&2
    exit 1
  fi
  if ! cmp -s -- "$staged" "$target"; then
    if ! $upgrade; then
      printf 'For an existing Emulard installation, pass --upgrade to replace %s\n' "$target" >&2
      exit 1
    fi
    mv -T -- "$staged" "$target"
  fi
fi
printf 'Installed Emulard at %s\n' "$target"
printf 'For launch options, run: %q --help\n' "$target"
