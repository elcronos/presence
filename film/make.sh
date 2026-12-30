#!/bin/bash
# Rebuilds the film from nothing: downloads CC0 assets, builds the house and garden, traces key pictures,
# and turns them into video with sound.
#
#   film/make.sh setup          Python packages in .venv (Python 3.13); checks for g++ and ffmpeg
#   film/make.sh scene          assets and scene (about 20 minutes, 3 GB of downloads and files)
#   film/make.sh still 12.5     one finished picture at that second of the walk -> film/out/still_12.5.jpg
#   film/make.sh film           everything -> film/out/film.mp4. Stops and resumes safely: finished pictures are kept
#   film/reuse.sh 9.85          after a change to the garden: keeps the finished key pictures up to that second
#
# Settings, with their defaults:
#   VIEW=tour|garden|indoors   W=3840 H=2160   KEYW=4096   SPP=48   SECONDS_=30   STEP=0.8 TURN=12
# The key pictures are the slow part: many hours on a CPU. With a graphics card set GPU=OPTIX, CUDA, HIP or METAL.
set -e
cd "$(dirname "$0")/.."

ROOT=$PWD
PY=${PY:-$ROOT/.venv/bin/python}
VIEW=${VIEW:-tour}
W=${W:-3840}
H=${H:-2160}
KEYW=${KEYW:-4096}
SPP=${SPP:-48}
[ "$VIEW" = tour ] && default_seconds=30 || default_seconds=27
SECONDS_=${SECONDS_:-$default_seconds}

OUT=$ROOT/film/out
KEYS=$ROOT/build/keys_${VIEW}_$KEYW
ROUTE=$ROOT/film/data/view-$VIEW.json
case $VIEW in
  tour) PLAN=$ROOT/tools/tourplan.json ;;
  garden) PLAN=$ROOT/tools/gardenplan.json ;;
  *) PLAN=$ROOT/tools/walkplan.json ;;
esac
export PLAN
mkdir -p "$OUT" build/tex

sorted() { tr , '\n' | sort -n | paste -sd, -; }

setup() {
  python3.13 -m venv .venv
  .venv/bin/pip install -r requirements.txt
  g++ --version | head -1
  ffmpeg -version | head -1
}

scene() {
  cd pipeline/env
  $PY fetch_models.py
  $PY fetch_more.py
  $PY fetch_scans.py
  cp "$ROOT"/film/data/tex/*.png "$ROOT/build/tex/"
  $PY textures.py
  $PY house.py
  $PY garden.py
  $PY dress.py
  mv "$ROOT/build/env2.blend" "$ROOT/build/env.blend"
  $PY scanmix.py
  for seed in 3 8; do $PY drape.py "$ROOT/build/sheer$seed.npz" $seed; done
}

still() { # second [width]
  VIEW=$ROUTE $PY tools/preview.py "$OUT/still" "$1" "${2:-1920}" "$SPP" 1
}

film() {
  export PHOTO=1 HIDE=1
  [ "$VIEW" = indoors ] || export DOOR=2.45
  mkdir -p "$KEYS"

  # When to take key pictures: often enough that neighbours overlap. `back` holds the moments for the layer behind.
  times=$($PY tools/povposes.py "$ROUTE" "$SECONDS_" plan "${STEP:-.8}" "${TURN:-12}")
  # 8.7 s: the view the story video compares; the others: a patch of garden that no other key picture sees
  [ "$VIEW" = tour ] && times=$(echo "$times,5.92,6.04,8.7,21.05" | sorted)
  back=$(echo "$times" | tr , '\n' | awk 'NR%3==2' | paste -sd, -)
  # the slow look at the plant in the corner: its leaves drift when the key pictures lie far apart
  [ "$VIEW" = tour ] && times=$(echo "$times,7.5,7.9,8.3,9.0" | sorted)

  $PY pipeline/env/pov.py keys "$ROUTE" "$KEYS" "$KEYW" 78 "$SPP" "$times"
  $PY pipeline/env/pov.py mask "$ROUTE" "$KEYS" "$KEYW" 78 1 "$times"

  # What stands behind the tree and the furniture. It is seen only through gaps, so few samples do.
  mkdir -p "${KEYS}_back"
  BACK=1 $PY pipeline/env/pov.py keys "$ROUTE" "${KEYS}_back" "$KEYW" 78 6 "$back"
  $PY tools/povposes.py "$ROUTE" "$SECONDS_" back "${KEYS}_back"

  # Rebuild every video frame from the key pictures, add the sound, encode.
  ${CXX:-g++} -O3 -march=native -std=c++20 -pthread tools/pov.cpp -o build/pov
  $PY tools/povposes.py "$ROUTE" "$SECONDS_" poses "$KEYS" > build/poses.txt
  $PY tools/soundmix.py "$ROUTE" build/sound.wav "$SECONDS_" film/data/sound/birds.wav
  BACK="${KEYS}_back" build/pov "$KEYS" "$KEYW" 78 "$W" 70 film/data/lut4750.rgb 0 $((SECONDS_ * 24)) 1 < build/poses.txt |
    ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s "${W}x$H" -r 24 -i - -i build/sound.wav \
      -vf scale=out_color_matrix=bt709:out_range=tv \
      -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p \
      -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
      -c:a aac -b:a 192k -shortest -movflags +faststart "$OUT/film.mp4"
  ls -la "$OUT/film.mp4"
}

case $1 in
  setup | scene | film) "$1" ;;
  still) still "${2:?which second?}" "$3" ;;
  *) sed -n '2,14p' "$0" | cut -c3- ;;
esac
