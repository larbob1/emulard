#!/usr/bin/env bash
set -euo pipefail

usage() {
  printf 'Usage: %s [--prefix DIRECTORY]\n' "${0##*/}"
}

prefix="$HOME/.local"
case ${1-} in
  '') ;;
  --help|-h) usage; exit 0 ;;
  --prefix)
    if [[ $# != 2 || -z $2 ]]; then
      usage >&2
      exit 2
    fi
    prefix=$2
    ;;
  *) usage >&2; exit 2 ;;
esac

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
  if [[ -L $target || ! -x $target ]] || ! cmp -s -- "$staged" "$target"; then
    printf 'Choose another --prefix or move the existing file first: %s\n' "$target" >&2
    exit 1
  fi
fi
printf 'Installed Emulard at %s\n' "$target"
printf 'For launch options, run: %q --help\n' "$target"
