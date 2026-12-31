# machin-sunfish

<p align="center"><img src="docs/icon.svg" width="112" alt="sun over waves — machin-sunfish"></p>

A clean-room reimplementation of the [sunfish](https://github.com/thomasahle/sunfish) chess engine (2026 edition) in [MFL](https://github.com/javimosch/machin) (Machin Form Language), competing against the Blood language's sunfish port from [paint2blood](https://github.com/haalp/paint2blood).

## Results: tie at depth 7 / ~8% slower at depth 5 in short bursts; 7-12% faster in sustained play — with exact semantic parity

**Round-4 correction.** The originally published 1.14x win was measured on a binary whose
transposition/killer tables were too small to sustain correct semantics in deep searches:
in long depth-7 games the killer table saturated, the probe scan ran off the table and the
engine could crash (SIGSEGV) or silently diverge. Round-4 verification caught this before
anything was shared widely; the tables are now correctly sized, at a real speed cost in
short-lived processes. This README is the corrected record (the round-3 numbers are in
`bench/VERIFICATION.md` for history).

Measured on the same machine (Intel i5-13400T, CT 203), same benchmark harness for both
engines, `taskset` pinned to one core, strictly alternating runs, `go depth 7` on the
initial position:

| workload (`go depth` shape) | machin | blood-default | blood-best | ratio vs default | ratio vs best |
|---|---|---|---|---|---|
| 7, short bursts (8 searches/process) | 1.405M | 1.417M | 1.395M | **0.992** | **1.007** |
| 7, sustained (32 searches/process) | 1.640M | 1.510M | 1.471M | **1.086** | **1.115** |
| 5, short bursts (8 searches/process) | 1.215M | 1.346M | 1.326M | **0.903** | **0.916** |
| 5, sustained (32 searches/process) | 1.563M | 1.472M | 1.460M | **1.062** | **1.070** |

**In one line: a statistical tie at depth 7 but an 8% loss at depth 5 on the original
short-burst benchmark shape; a 7-12% win in sustained operation** (32 searches/process — a
shape added in round 4), which is how a chess engine is actually used.

blood-default is what paint2blood's own harness builds (`blood build --release`);
blood-best is the strongest configuration the Blood 0.0.28 toolchain exposes
(`--opt 3 --lto full`, `BLOOD_CPU=native`) — it is not faster than the default build.
All engines report *identical node counts* — the searches are semantically the same,
so these are pure speed comparisons. Raw per-run numbers: `bench/verify2-data.json`.

The split personality has a simple cause: exact semantics require big transposition/killer
tables (the reference python dicts are unbounded below 10^6 entries), and a fresh process
pays first-touch page-fault cost spread over its few searches. In sustained play — what a
real chess engine actually does — that cost amortizes away and machin's compute advantage
shows.

## Correctness: exact parity, validated by the opponent's own harness

`compare.py` from paint2blood drives both engines against the reference python sunfish over
random games and diffs **every probe step**: depth, gamma, score, bestmove, cumulative node count.

- depth 4: 74 searches / 5 games, 1,536 steps, 255,347 positions: **0 different** vs python sunfish
- depth 7: 240 searches / 3 random games, 8,639 probe steps: **0 different** vs Blood's engine,
  plus the full 48-search game sequence that crashed the round-3 binary (0 different)
- transposition-table semantics, MTD-bi bound updates, killer persistence, repetition detection,
  null-move pruning, futility/LMR reductions and mate scoring are all bit-exact — the strongest
  correctness contract in the competition.

The one documented theoretical divergence: the reference python caps `tp_move` at 10^6 entries
with FIFO eviction, while this port sizes tables to never saturate below that threshold
(measured worst case in validation games: ~131K unique killers) but does not replicate eviction
beyond it. Validation-scale games never approach the threshold.

Against python sunfish on the same machine this port is ~57-67x faster.

### The round-4 verification story (honest version)

Round 3 published a 1.14x win. Round 4's verification protocol — pinned core, strictly
alternating runs, best-possible Blood build, and a depth-7 step-for-step parity check —
found that the parity check itself crashed the round-3 engine. Root cause, pinned with
AddressSanitizer: the killer table (2^17 slots) saturates in long depth-7 games (measured
130,660 unique positions by search 47 of the crash game), the scan cap returned -1, and the
store wrote 160 bytes before the table — sometimes crashing, sometimes silently corrupting.
A second latent bug of the same family: the transposition table could saturate *within one
large search* and hang the probe scan entirely. Both are fixed: tables now start at 2^19
slots with ring-scan caps and guarded stores, and correctness is revalidated at depths 4 and 7.
The speed cost of correctness is real in short-lived processes; see the results section.
Full details and raw measurements: `bench/VERIFICATION.md`.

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

Starting point: ~1.1M nps vs Blood's ~1.5M (0.72x). Each step re-validated 0-diff with compare.py at depth 4 (which, in hindsight, was not a deep-enough gate for table sizing — see the round-4 section):

1. **Stale-terminating TT probes** — probe chains stop at the first stale-generation entry instead of scanning to virgin slots. Chains became self-limiting, eliminating the periodic full-table memsets entirely.
2. **Cache-sized tables** — transposition table shrunk to 2^17-2^18 slots (~21-42MB) from 335MB; killer table to 2^17 slots from 84MB (with a scan cap for safety). **Round-4 caveat: this one went too far** — the shrunk tables were exact for depth-4 validation but saturated in long depth-7 games, causing the crash/hang documented above. The shipped tables are 2^19 slots for both, and the speed cost of that correction is part of why the final ratio is smaller than round 3 reported.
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
