# Round-4 independent verification (2026-12-30/31, CT 203, pinned core 5)

This document is the authoritative record of the round-4 verification. It corrects the
round-3 published claim. Raw per-run numbers: `verify-data.json` (round-3 binary, fixed
protocol) and `verify2-data.json` (corrected binary, two workload shapes).

## Verdict in one paragraph

The round-3 win (1.14x) was real **for the binary that was measured**, but that binary was
not correct: its tables were too small to sustain exact semantics in long/deep games, and
the failure mode was a memory-corrupting crash or silent divergence. Once correctness is
fixed — tables large enough for validation-scale workloads, scan caps, guarded stores —
the honest speed picture is: **short-burst processes: statistical tie at depth 7 (1.007)
but ~8% slower at depth 5 (0.916); sustained play: machin 7-12% faster (1.070-1.115)** —
the sustained shape (32 searches/process) was added in round 4. Exact semantic parity now
holds at depth 4 (python, 255K positions) AND depth 7 (Blood, step-for-step across random
games including the game sequence that crashed the round-3 binary).

## The bugs verification caught

### Bug 1: killer-table saturation → heap corruption / SIGSEGV

compare7.py (depth-7 step-for-step diff vs Blood across random games) died mid-game-1 with
the engine producing EOF. Reproduced interactively: reproducible SIGSEGV at the exact same
search — but never under gdb, never with batch input. AddressSanitizer pinned it exactly:

```
WRITE of size 4, 148 bytes before the 20MB tm region — slot index -1
in mfl_bound (the killer-store poke)
```

Mechanism: python sunfish's `tp_move` is an unbounded dict below TABLE_SIZE=10^6. The port
used a 2^17-slot open-addressing table. Long depth-7 games exceed it — measured 130,660
unique killer positions by search 47 of the crash game — at which point the capped ring scan
returns -1 and the store writes at `tm - 160`. Depending on heap layout (ASLR): unmapped
memory (SIGSEGV) or adjacent heap (silent corruption — worse). Note this was a *correctness*
hole even when nothing crashed: ordering diverged from python beyond 131K killers.

### Bug 2: transposition-table saturation mid-search → infinite probe scan (hang)

A depth-7 search on a large position (311K nodes cumulative) inserts more entries than the
2^17 ts table holds. `tsprobeh` had no ring-scan cap (the scan terminates only at a stale or
virgin slot), so a full ring means the probe never returns. The engine hangs silently at 0%
CPU… actually 100% — the diagnostic signature was a stalled compare7 with the engine busy.
Fixed identically: 2^19 slots + ring-scan cap + guarded store.

### The fixes

- Both tables now **2^19 slots** (524288 × 160B = 80MB each): comfortably above validation-scale
  working sets (measured max ~131K killers in the longest validation game; per-search ts inserts
  ~250K worst-case at depth 7) yet bounded.
- Ring-scan caps on every probe path; stores and lookups guard -1 returns.
- One documented theoretical divergence remains: python evicts FIFO beyond 10^6 killer entries;
  this port neither evicts nor diverges below its own capacity, and validation workloads come
  nowhere near either threshold.

### Explored and rejected: resize-on-load tables

A python-faithful growable-table design (start small, double at 50% load, rehash live entries,
epoch-checked re-probe at stores) was implemented and validated exact (0-diff depth 4, exact
nodes on the heavy position). It is semantically the cleanest — never saturates — but measured
**0.79-0.81x vs Blood** because rehashing churns on the short-process benchmark shape. Sources
preserved in the git history of this repo (branch/tag if present) for future work; the shipped
binary uses fixed 2^19 tables.

## Speed measurements

### Round-3 binary (correct tables, buggy) — pinned verification protocol

Strict alternation, pinned core, 20 runs each, depths 5 and 7:

- depth 7: machin 1.687M vs blood-default 1.481M / blood-best 1.461M → **1.139 / 1.155**
- depth 5: machin 1.610M vs 1.418M / 1.408M → **1.135 / 1.143**

These are the numbers round 3 published. They are true of that binary — which crashes in
real games. They are kept here for the historical record, not as the claim.

### Corrected binary (fixed tables) — two workload shapes

Strict alternation, pinned core 5, 16 rounds (short) / 8 rounds (sustained), node counts identical across all engines in every shape:

| shape | machin | blood-default | blood-best | ratio vs default | ratio vs best |
|---|---|---|---|---|---|
| depth 7, 8 searches/process | 1.405M | 1.417M | 1.395M | 0.992 | 1.007 |
| depth 7, 32 searches/process | 1.640M | 1.510M | 1.471M | 1.086 | 1.115 |
| depth 5, 8 searches/process | 1.215M | 1.346M | 1.326M | 0.903 | 0.916 |
| depth 5, 32 searches/process | 1.563M | 1.472M | 1.460M | 1.062 | 1.070 |

Interpretation: the corrected engine pays first-touch page-fault cost on its large exact tables in
every fresh process, which dominates short bursts (worst at depth 5, where searches are shortest).
In sustained operation that cost amortizes and the compute advantage shows through. The round-3
claim shape (short bursts) is a **tie at depth 7, an 8% loss at depth 5**; sustained play
(a shape added in round 4) is a **7-12% machin win**.

### Why round-2's Blood numbers (1.64-1.71M) were higher than round-3's (1.45M)

Not a binary difference. Strict-alternation data shows both engines moving together ±15%
with machine state (frequency drift, host load). Round 2's looser protocol caught Blood in
fast conditions; rounds 3-4 pinned medians for the identical binary agree within noise.
`BLOOD_CPU=native --opt 3 --lto full` is *slightly slower* than the harness default build —
round-3's comparison was already against the best available Blood build.

## Depth-7 exactness

- `compare7.py` step-for-step vs blood-best, 3 random games: **240 searches, 8,639 steps, 0 different**
- Targeted replay of the exact 48-search sequence that crashed the round-3 binary: **0 different**
- Depth-4 python contract re-validated after the fix: **74 searches / 5 games / 255,347 positions, 0 different**

## The stale-binary cautionary tale

An early round-4 measurement appeared to reverse the win (0.78 ratio) because the verify script
pointed at `msun2` — the first round-3 build, before the optimizations — instead of `msun-r3f`.
Binaries are hash-pinned in this directory now.
