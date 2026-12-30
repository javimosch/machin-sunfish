#!/bin/sh
# builds msun2 from the modular sources
set -eu
cat chess.src tt.src pos.src posval.src pstdata.src init.src srch.src drv.src > lib.src
cat lib.src main2.src > engine2.src
machin build engine2.src -o msun2 --cflags "-O3 -march=native"
