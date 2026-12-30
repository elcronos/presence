#!/bin/bash
# Builds the simulation natively (tests) and to WASM (web/sim). Usage: sim/build.sh [native|wasm]
set -e
cd "$(dirname "$0")"; mkdir -p build ../web/sim
python3 -I tools/gen_bones.py
W="-std=c++17 -Wall -Wno-missing-braces -Wno-unused-variable -ffp-contract=off"
if [ "$1" != wasm ]; then clang++ $W -O2 test/test.cpp -o build/test; clang++ $W -O2 test/dump.cpp -o build/dump; ./build/dump layout > ../web/sim/layout.json; fi
if [ "$1" != native ]; then
  command -v em++ >/dev/null || { echo "em++ not found: install Emscripten and source emsdk_env.sh"; exit 1; }
  em++ $W -O3 -msimd128 src/sim.cpp -o ../web/sim/presence_sim.js -sMODULARIZE=1 -sEXPORT_ES6=1 -sEXPORT_NAME=createPresenceSim -sENVIRONMENT=web,worker,node -sFILESYSTEM=0 -sINITIAL_MEMORY=16777216 -sSTACK_SIZE=1048576 -sEXPORTED_FUNCTIONS=_malloc,_free -sEXPORTED_RUNTIME_METHODS=HEAPU8,HEAPF32,HEAPU32,HEAP32 
fi
