#!/bin/bash
# Build Ikari Warriors for the Mega Drive on macOS, without Docker.
#   ./build_mac.sh [YOUR_DISK.adf] [--arcade ikari.zip] [--sega ROM_OR_ZIP] [--out ikari.md] [--mdplus] [--mame PATH]
# Files you do not name are looked for in this folder and recognised by checksum.
# Uses the Python 3, Java JDK and MAME (only for --mdplus) already on this Mac. If one is missing, it tells you where to get it
# and, if you have Homebrew, asks before installing it with brew. Nothing is installed without your yes.
# Python packages (numpy, scipy, pillow): if your Python already has them they are used; otherwise they go into a private
# environment in this folder (.venv), never into your system. No compiler is needed (the game code comes prebuilt in engine/).
set -eu
cd "$(dirname "$0")"

mdplus=0; out=ikari.md; mame=""; prev=""
for a in ${1+"$@"}; do
  if [ "$a" = "--mdplus" ]; then mdplus=1; fi
  if [ "$prev" = "--out" ]; then out="$a"; fi
  if [ "$prev" = "--mame" ]; then mame="$a"; fi
  prev="$a"
done
BP=""; if command -v brew >/dev/null 2>&1; then BP="$(brew --prefix)"; fi

find_python() {
  for c in ${BP:+"$BP/bin/python3"} "$(command -v python3 || true)"; do
    [ -n "$c" ] && [ -x "$c" ] || continue
    # Apple's /usr/bin/python3 only works once the Command Line Tools are installed (otherwise it opens an install dialog)
    if [ "$c" = /usr/bin/python3 ] && ! xcode-select -p >/dev/null 2>&1; then continue; fi
    if "$c" -c 'import sys, venv; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then echo "$c"; return; fi
  done
}
find_javac() {
  if [ -n "$BP" ] && [ -x "$BP/opt/openjdk/bin/javac" ]; then echo "$BP/opt/openjdk/bin/javac"; return; fi
  # /usr/bin/javac is only a stub when no JDK is installed: ask macOS where the JDK is
  if jh="$(/usr/libexec/java_home 2>/dev/null)" && [ -x "$jh/bin/javac" ]; then echo "$jh/bin/javac"; return; fi
}
find_mame() {
  if [ -n "$mame" ]; then [ -x "$mame" ] && echo "$mame"; return; fi
  command -v mame || true
}

py="$(find_python)"; javac="$(find_javac)"; mm=""; if [ "$mdplus" = 1 ]; then mm="$(find_mame)"; fi
need=""; formulae=""
if [ -z "$py" ]; then need="$need\n  Python 3.9 or newer: https://www.python.org/downloads/"; formulae="$formulae python"; fi
if [ -z "$javac" ]; then need="$need\n  a Java JDK, version 8 or newer: https://adoptium.net/"; formulae="$formulae openjdk"; fi
if [ "$mdplus" = 1 ] && [ -z "$mm" ]; then need="$need\n  MAME, tested with 0.261 and 0.289 (only for --mdplus): https://formulae.brew.sh/formula/mame (or give --mame PATH)"; formulae="$formulae mame"; fi
if [ -n "$need" ]; then
  printf "Not found on this Mac:$need\n"
  a=""
  if [ -n "$BP" ]; then
    echo "  Command: brew install$formulae"
    if [ -t 0 ]; then read -r -p "Run this command now? [y/N] " a || true; fi
  fi
  case "$a" in
    [yY]*) brew install $formulae; py="$(find_python)"; javac="$(find_javac)"; if [ "$mdplus" = 1 ]; then mm="$(find_mame)"; fi ;;
    *) echo "Nothing was installed. Run the command above yourself, or install from the links above, then run this script again."; exit 1 ;;
  esac
fi
echo "Python: $py"; echo "Java:   $javac"; if [ "$mdplus" = 1 ]; then echo "MAME:   $mm"; fi
export PATH="$(dirname "$javac"):$PATH"

if "$py" -c "import numpy, scipy, PIL" >/dev/null 2>&1; then
  run_py="$py"
else
  if [ ! -d .venv ]; then "$py" -m venv .venv; fi
  if ! .venv/bin/python -c "import numpy, scipy, PIL" >/dev/null 2>&1; then
    echo "installing numpy, scipy and pillow from PyPI into .venv in this folder ..."
    .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
  fi
  run_py=.venv/bin/python
fi

extra=""
if [ "$mdplus" = 1 ] && [ -z "$mame" ]; then extra="--mame $mm"; fi
# shellcheck disable=SC2086
IKARI_WRAPPED=1 "$run_py" byo/build_ikari.py ${1+"$@"} $extra

echo "---"
d="$(dirname "$out")"
cue="$d/$(basename "${out%.*}").cue"
if [ -f "$cue" ]; then   # the arcade music was made (with --mdplus, or by answering yes to the question)
  ls -l "$d/$(basename "$out")" "$cue" "$d"/ikari_mdplus_0*.wav
else
  ls -l "$d/$(basename "$out")"
fi
