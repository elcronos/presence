#!/bin/bash
# film/reuse.sh SECOND : after a change to the garden or to the end of the walk, keeps the finished key pictures
# up to that second. Pictures are matched by their moment, not by their number. The old folders stay beside the
# new ones, with "_before" added.
#   KEYW=4096 film/reuse.sh 9.85
set -e
cd "$(dirname "$0")/.."
until=${1:?up to which second?}
PY=${PY:-.venv/bin/python}
route=film/data/view-tour.json
keys=build/keys_tour_${KEYW:-4096}
[ -e "${keys}_before" ] && { echo "${keys}_before exists already"; exit 1; }

if [ -d "$keys" ]; then mv "$keys" "${keys}_before"; mkdir "$keys"; fi
if [ -d "${keys}_back" ]; then mv "${keys}_back" "${keys}_before_back"; mkdir "${keys}_back"; fi

# the same moments as in film/make.sh
times=$(PLAN=tools/tourplan.json $PY tools/povposes.py "$route" "${SECONDS_:-30}" plan "${STEP:-.8}" "${TURN:-12}" | tail -1)
$PY - "$keys" "$until" "$times,5.92,6.04,8.7,21.05" "$route" <<'P'
import glob, json, os, shutil, sys

keys, until, times, route = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
times = sorted(float(t) for t in times.split(","))
main = sorted(times + [7.5, 7.9, 8.3, 9.0])
back = [t for i, t in enumerate(times, 1) if i % 3 == 2]
frames = [f["t"] for f in json.load(open(route))["frames"] if "bone" in f]

for new, old, moments in ((keys, keys + "_before", main), (keys + "_back", keys + "_before_back", back)):
    done = {round(json.load(open(p))["t"], 4): p[:-5] for p in glob.glob(old + "/k*.json")}
    kept = 0
    for i, t in enumerate(moments):
        at = round(min(frames, key=lambda q: abs(q - t)), 4)
        if t > until or at not in done:
            continue
        for p in glob.glob(done[at] + ".*"):
            shutil.copy2(p, f"{new}/k{i}." + p.rsplit(".", 1)[1])
        kept += 1
    print(new, "kept", kept, "of", len(moments))
P
