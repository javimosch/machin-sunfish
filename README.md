# machin-sunfish

<p align="center"><img src="docs/icon.svg" width="112" alt="sun over waves — machin-sunfish"></p>

A clean-room reimplementation of the [sunfish](https://github.com/thomasahle/sunfish) chess engine (2026 edition) in [MFL](https://github.com/javimosch/machin) (Machin Form Language), competing against the Blood language's sunfish port from [paint2blood](https://github.com/haalp/paint2blood).

## Results: machin beats Blood by ~1.14x, with exact semantic parity

Measured on the same machine (Intel i5-13400T, CT 203), same benchmark, interleaved runs, 10 repetitions each, median nodes/second at `go depth 7`:

| engine | median nps | mean nps |
|---|---|---|
| **machin-sunfish** | **1.674M** | 1.684M |
| Blood's sunfish | 1.448M | 1.458M |

**Ratio: 1.14-1.16x in machin's favor** (repeated measurements: 1.156, 1.139). Both engines report *identical node counts* — the searches are semantically the same, so this is a pure speed comparison.

Round 2 of this competition ended 1.5x in Blood's favor. Round 3 closed the gap entirely and then some, without any compiler changes — the levers were profiling, cache-layout work, and branch elimination in the hot loops (details below).

## Correctness: exact parity, validated by the opponent's own harness

`compare.py` from paint2blood drives both engines over random games and diffs **every probe step**: depth, gamma, score, bestmove, cumulative node count.

- 74 searches / 5 games, 1,536 steps, 255,347 positions: **0 different** (final build)
- This means the transposition-table semantics, MTD-bi bound updates, killer persistence, repetition detection, null-move pruning, futility/LMR reductions and mate scoring are all bit-exact — the strongest correctness contract in the competition.

Against python sunfish on the same machine this port is ~67x faster.

## Build

```
machin build engine2.src -o msun2 --cflags "-O3 -march=native"
```

Exact flags: `-O3 -march=native` (gcc 13.3). PGO (`-fprofile-generate`/`-fprofile-use`, trained on midgame positions different from the benchmark input) and `-flto` were both tried and gave no measurable gain — they are not in the final build. Blood's engine was built by paint2blood's own harness with the Blood 0.0.28 compiler's default optimized native output; its exact backend flags are not published, but both sides are ahead-of-time native x86-64 binaries measured identically.

## UCI dialect

```
position startpos moves e2e4 e7e5
go depth 7 trace 1
```

Outputs `info string <depth> <gamma> <score> <move> <nodes>` per MTD-bi probe and a final `bestmove` — the exact dialect paint2blood's harness expects.

## What made it fast (Round 3 optimization log)

Starting point: ~1.1M nps vs Blood's ~1.5M (0.72x). Each step re-validated 0-diff with compare.py:

1. **Stale-terminating TT probes** — probe chains stop at the first stale-generation entry instead of scanning to virgin slots. Chains became self-limiting, eliminating the periodic full-table memsets entirely.
2. **Cache-sized tables** — transposition table shrunk to 2^17-2^18 slots (~21-42MB) from 335MB; killer table to 2^17 slots from 84MB (with a scan cap for safety).
3. **Rotation touches only real squares** — sunfish's board rotation is a 180-degree pair swap with case inversion; padding bytes are invariant, so 32 pairs suffice instead of 60, with a precomputed swapcase table replacing per-byte branches.
4. **Killed integer division in move encode/decode** — the packing bases are powers of two; `>>`/`&` replaced `/`/`%` in `value()` (called ~30x per node) and friends.
5. **Byte-class table in move generation** — one lookup classifies a square as upper/lower/padding/empty, replacing branch chains in the innermost scan loop; piece direction offsets/counts moved to direct table lookups.
6. **Compressed TT keys** — keys compare/copy only the 64 real squares plus state bytes (invariant padding skipped), cutting probe memory traffic ~40%.
7. **Branchless heavy-piece detection and table-driven PST indexing** — a 1-byte table lookup replaced up to 8 comparisons per rotated square; `piecenum` branch chains in the evaluation became a single precomputed base-offset load. This was the single biggest win (+11%).

Profiling note: `perf` was unavailable (kernel paranoid level 4 on both machines), so profiling used `gprof` (`-pg`), which needs no kernel support.

## Clean-room rules

No Blood source was read at any point. The implementation was written from the public GPL upstream sunfish.py (pinned commit `e396948`), paint2blood's public `rules.py`, and the behavioral contract of `compare.py` itself.

## License

GPLv3 (sunfish is GPLv3; this is a derivative work).
