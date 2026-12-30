#!/bin/bash
# Renders the film on a Mac with an Apple chip, on its graphics cores. Run from anywhere:
#   film/mac.sh setup      Python packages in .venv, and a check that Metal is found
#   film/mac.sh test       two key pictures, timed: the first run also compiles the shaders, which takes minutes
#   film/mac.sh film       everything -> film/out/film.mp4; may be stopped and started again, finished pictures are kept
# Run film/make.sh scene between setup and test. Keep the Mac plugged in, with the lid open.
set -e
cd "$(dirname "$0")/.."
export GPU=METAL PY=$PWD/.venv/bin/python CXX=clang++
export KEYW=${KEYW:-4096} SPP=${SPP:-48} W=${W:-3840} H=${H:-2160}

setup() {
  if command -v python3.13 >/dev/null; then
    python3.13 -m venv .venv
  elif command -v uv >/dev/null; then
    uv venv --seed -p 3.13 .venv
  else
    echo "needs Python 3.13 or uv"
    exit 1
  fi
  .venv/bin/pip install -q -r requirements.txt imageio-ffmpeg
  clang++ --version | head -1
  $PY - <<'P'
import bpy
p = bpy.context.preferences.addons["cycles"].preferences
p.compute_device_type = "METAL"
p.get_devices()
found = [d.name for d in p.devices if d.type == "METAL"]
print("METAL", found)
assert found, "no Metal device found"
P
}

test_keys() {
  mkdir -p build/keys_test
  rm -f build/keys_test/*
  time PHOTO=1 HIDE=1 DOOR=2.45 PLAN=$PWD/tools/tourplan.json caffeinate -i \
    "$PY" pipeline/env/pov.py keys film/data/view-tour.json build/keys_test "$KEYW" 78 "$SPP" "${1:-8.7,15.0}" |
    grep "KEY\|rror"
}

film() {
  # use the ffmpeg from imageio-ffmpeg if the Mac has none
  if ! command -v ffmpeg >/dev/null; then
    mkdir -p build/bin
    ln -sf "$($PY -c 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())')" build/bin/ffmpeg
    export PATH=$PWD/build/bin:$PATH
  fi
  caffeinate -i bash film/make.sh film
}

case $1 in
  setup | film) "$1" ;;
  test) test_keys "$2" ;;
  *) sed -n '2,6p' "$0" | cut -c3- ;;
esac
