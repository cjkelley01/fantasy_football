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
