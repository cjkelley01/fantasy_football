# Experimental exact native lineup batch

Run from the repository root with Windows CPython 3.12. Install wheels to the
ignored experimental directory, then run the synthetic measurements.

```powershell
New-Item -ItemType Directory -Force .pytest_cache/native-deps | Out-Null
python -m pip install --only-binary=:all: --target .pytest_cache/native-deps -r benchmarks/native_lineups/requirements.txt
$env:PYTHONPATH='src;.;.pytest_cache/native-deps'
python benchmarks/native_lineups/measure.py --python-only
python benchmarks/native_lineups/measure.py
```

The batch consumes contiguous signed integer vectors containing offsets, slot
counts, digit widths, normalized score units and eligibility masks. Each lineup
is independent. Descending subset iteration prevents reusing a player within
one solve. The Python adapter restores exact original score units and player
IDs in input order. It checks each arithmetic and layout bound before dispatch.
The 12-slot and 64-candidate limits bound state and representation size.
The signed sum guard reserves the minimum signed integer as the unreachable
sentinel. The supported solver matches the existing unlimited-player objective.
Out-of-envelope inputs run through Python.

The harness checks both Python implementations against all 124 frozen jobs,
192 nine-slot jobs and 69 adversarial jobs. It exercises exact ties, empty
lineups, FLEX competition, negative projections, signed zero and finite
extremes. Five warm samples alternate call order. Times cover prepared solver
jobs through exact assignment return.

| Batch | Python median | Pack | Compiled solve | Decode | Python fallback | Native total median |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Frozen, 124 | 0.444 ms | 0.422 ms | 0.010 ms | 0.104 ms | none | 0.540 ms |
| Nine-slot, 192 | 50.186 ms | 2.823 ms | 1.288 ms | 0.319 ms | 5.278 ms, 20 jobs | 9.660 ms |

Three adversarial jobs used fallback. Cold native imports took 0.229 seconds
and the first JIT call 0.622 seconds in the final measurement. Sampled process
peak RSS was 126.5 MiB versus 47.2 MiB in the Python-only control. The native
process includes LLVM compilation, instrumentation and independent-oracle
checks. The memory figure is a process envelope. This feasibility measurement
covers a solver stage. Application startup, solver-cache hit rates, season
throughput and durable job lifecycle require separate integration evidence.


## Actual full-horizon valuation misses

The separate harness installs an opt-in experiment inside a disposable Windows
spawn worker. The application uses its ordinary indexed fixture path and
foreground runner configuration is untouched. The Python control invokes the
same existing full-horizon valuation and exact Python solver with counters.

On a full-horizon miss with at least seven starter slots, the native arm uses
private copies of the lineup and projection-profile LRUs to discover true
solver misses in week order. Placeholders stay in those copies. Authoritative
replay uses the real LRUs and verifies each candidate vector before returning
its exact result. Batches with fewer than two misses stay with Python. After
retention, the harness compares all replayed native answers with the independent
reference solver. The outer comparison checks ordered analytical results,
full per-path state and ledger digests, request identity and retained provenance.

```powershell
$env:PYTHONPATH='src;.;benchmarks/native_lineups;.pytest_cache/native-deps'
python benchmarks/native_lineups/measure_valuation.py .pytest_cache/valuation-pairs 45beaacf217739a14ba37539454885c16504a731
```

Pass a new ignored output directory for each execution. Four jobs use 32 paths
each, a single isolated spawn worker, one final precision look and production
caches. The frozen control precedes its native-mode partner. The nine-slot pair
runs in reverse order. The harness requests cancellation on its 75-second job
or 1 GiB sampled RSS limit and checks that the coordinator closes and the worker
exits. The native call and its first JIT are synchronous within a valuation.
Normal path-boundary cancellation applies. Mid-call interruption and a native
thread scheduler remain outside this experiment.

| Fixture and mode | Horizon valuations | Exact-key hits / profile hits / solver misses | Solver candidates | Complete valuation | Engine | Submit to retained | Peak tree RSS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Frozen, Python | 2 | 2 / 4 / 2 | 8 | 0.106 ms | 1.080 s | 1.123 s | 144.0 MiB |
| Frozen, native selected | 2 | 2 / 4 / 2 | 8 | 0.106 ms | 1.045 s | 1.087 s | 143.7 MiB |
| Nine-slot, Python | 4 | 4 / 0 / 12 | 132 | 2.421 ms | 1.183 s | 1.225 s | 146.5 MiB |
| Nine-slot, native selected | 4 | 4 / 0 / 12 | 132 | 931.181 ms | 2.252 s | 2.291 s | 223.3 MiB |

All valuations missed the full-horizon cache in these runs. Frozen jobs had
two starter slots and selected Python before native import. Nine-slot jobs
formed four batches of three solves, with zero fallbacks. Native-mode
valuation spent 294.5 ms on import, 635.3 ms on first compilation and its solve,
0.427 ms on discovery, 0.240 ms on packing, 0.074 ms on later compiled calls,
0.066 ms on decoding and 0.005 ms on the fallback dispatch loop. Worker
initializer time was 1.1 to 3.5 ms, excluding process launch. Complete engine
timings include process launch, execution and cleanup. RSS is sampled over the
process tree. Each fixture has one instrumented pair, so it cannot establish
p95 or steady-state throughput.

**Disposition:** Reject this valuation-only dispatch for promotion. The
whole-job loss on the nine-slot fixture was about 1.07 seconds. Eliminating
all 2.421 ms of Python horizon valuation would save at most about 0.2% of that
control's engine time. Preserve the prototype and exactness evidence. Evaluate
an ahead-of-time, coarse Rust/PyO3 boundary only after measuring a larger
candidate or typed season-state stage on representative workloads. Prepare
one snapshot-bound batch or persistent state so repeated packing and worker
startup can be measured separately from the solver.
