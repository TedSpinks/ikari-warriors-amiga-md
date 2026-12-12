#!/bin/bash
# Build Ikari Warriors for the Mega Drive on Ubuntu/Debian (also works inside Windows WSL).
#   bash build_linux.sh [YOUR_DISK.adf] [--arcade ikari.zip] [--sega ROM_OR_ZIP] [--out ikari.md] [--mdplus] [--mame PATH]
# Files you do not name are looked for in this folder and recognised by checksum.
# Uses the Python 3 (with numpy, scipy and pillow), Java JDK and MAME (only for --mdplus) already installed. If something is
# missing, it lists the Ubuntu packages and asks before installing them with sudo apt. Nothing is installed without your yes.
# Inside WSL, when this folder is on a Windows drive (/mnt/c/...), the build runs in a copy in
# ~/ikari-build (much faster) and the results are copied back into this folder.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"

mdplus=0; out=ikari.md; mame=""; prev=""
for a in ${1+"$@"}; do
  if [ "$a" = "--mdplus" ]; then mdplus=1; fi
  if [ "$prev" = "--out" ]; then out="$a"; fi
  if [ "$prev" = "--mame" ]; then mame="$a"; fi
  prev="$a"
done
export PATH="/usr/games:$PATH"

pkgs=""
if ! command -v python3 >/dev/null 2>&1; then pkgs="$pkgs python3"
elif ! python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
  echo "Python 3.9 or newer is needed; python3 here is $(python3 -V 2>&1). Ubuntu 22.04 and newer have it." >&2; exit 1
fi
for m in numpy:python3-numpy scipy:python3-scipy PIL:python3-pil; do
  if ! python3 -c "import ${m%%:*}" >/dev/null 2>&1; then pkgs="$pkgs ${m#*:}"; fi
done
if ! command -v javac >/dev/null 2>&1; then pkgs="$pkgs default-jdk-headless"; fi
if [ "$mdplus" = 1 ] && [ -z "$mame" ] && ! command -v mame >/dev/null 2>&1; then pkgs="$pkgs mame"; fi
if [ -n "$pkgs" ]; then
  echo "Missing:$pkgs (Ubuntu packages)"
  echo "  Command: sudo apt-get install --no-install-recommends$pkgs"
  a=""
  if [ -t 0 ]; then read -r -p "Run this command now? [y/N] " a || true; fi
  case "$a" in
    [yY]*) sudo apt-get update; sudo apt-get install --no-install-recommends $pkgs ;;
    *) echo "Nothing was installed. Run the command above yourself, then run this script again."; exit 1 ;;
  esac
fi

case "$SRC" in
  /mnt/*)
    WORK="$HOME/ikari-build"
    echo "copying the folder to $WORK (faster than building on a Windows drive) ..."
    mkdir -p "$WORK"
    cp -a "$SRC"/. "$WORK"/
    ;;
  *) WORK="$SRC" ;;
esac
cd "$WORK"

extra=""
if [ "$mdplus" = 1 ] && [ -z "$mame" ]; then extra="--mame $(command -v mame)"; fi
# shellcheck disable=SC2086
IKARI_WRAPPED=1 python3 byo/build_ikari.py ${1+"$@"} $extra

if [ "$WORK" != "$SRC" ]; then
  d="$(dirname "$out")"
  cp -f "$WORK/$out" "$SRC/$out"
  if [ -f "$WORK/${out%.md}.cue" ]; then cp -f "$WORK/$d"/ikari_mdplus_0*.wav "$WORK/${out%.md}.cue" "$SRC/$d/"; fi
  echo "results copied to $SRC"
fi
echo "---"
cd "$SRC"
d="$(dirname "$out")"
cue="$d/$(basename "${out%.md}").cue"
if [ -f "$cue" ]; then   # the arcade music was made (with --mdplus, or by answering yes to the question)
  ls -l "$d/$(basename "$out")" "$cue" "$d"/ikari_mdplus_0*.wav
else
  ls -l "$d/$(basename "$out")"
fi
