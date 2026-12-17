# Experimental native fixed-roster season kernel

This isolated WR-008 prototype uses the ranking and season contracts in
[METHODOLOGY](../../docs/METHODOLOGY.md) and
[TECHNICAL_REFERENCE](../../docs/TECHNICAL_REFERENCE.md). It has no service
dispatch or dependency in the application installation. The Python deterministic
season simulator remains the reference and the available executor for all
application requests.

## Build on Windows

The [hosted Windows run](https://github.com/cjkelley01/fantasy_football/actions/runs/50077329469)
built and imported a CPython 3.12 x64 release wheel using Rust and Cargo
1.85.1 (x86_64-pc-windows-msvc), CPython 3.12.10, maturin 1.8.3 and
PyO3 0.23.5. For a local reproduction, use an approved installation of that
toolchain with the x64 MSVC build tools and Windows SDK. Run these commands
from the repository root in Developer PowerShell. They follow the hosted
wheel-build procedure.

```powershell
py -3.12-64 -m venv benchmarks/native_season/.venv
$nativePython = (Resolve-Path 'benchmarks/native_season/.venv/Scripts/python.exe').Path
$nativeMaturin = 'benchmarks/native_season/.venv/Scripts/maturin.exe'
$nativeWheels = 'benchmarks/native_season/.venv/wheels'
$env:RUSTUP_TOOLCHAIN = '1.85.1-x86_64-pc-windows-msvc'
& $nativePython -m pip install maturin==1.8.3 pytest==8.4.2 httpx==0.28.1 psutil==7.2.2 '.[app]'
& $nativeMaturin build --release --manifest-path benchmarks/native_season/Cargo.toml --interpreter $nativePython --out $nativeWheels
& $nativePython -m pip install --no-deps (Join-Path $nativeWheels 'fantasyos_native_season-0.1.0-cp312-cp312-win_amd64.whl')
$env:PYTHONPATH = 'src;.'
& $nativePython -c 'import _fantasyos_native_season'
& $nativePython -m pytest -q benchmarks/native_season/test_adapter.py tests/test_season_simulator.py tests/test_postseason.py
```

The wheel build and tests were verified on hosted Windows. Local Windows
Application Control blocked the Rust installer. Local build and deployment
compatibility remain unverified. Keep wheels and the toolchain out of the
production application installation.

## Boundary and verification

Python admits a deeply immutable validated snapshot and a specific fixed policy.
It uses the existing executor once for each weekly roster boundary to establish
that the roster and ledger stay fixed with resolved transaction decisions. It
prepares lineup assignments with the existing solver and builds a topological
bracket program from the supported Python championship and consolation graphs.
Known-unsupported schedules, populated playoff pairings, unsupported rules and
roster-changing decisions are outside the prototype. The adapter validates each
raw scenario using the existing preflight before packing the selected score cells.

The v1 extension owns immutable input arrays. Each call accepts up to 32
strictly increasing absolute indices and independent binary64 score vectors. The
kernel returns the same ordered indices, final W/L/T and PF/PA, weekly score
cells, seeding and final placement. An empty seed and placement result signals
unresolved seeding and is unsuitable for publication. The prototype uses a
binary64 expansion sum for player and multiweek scores, the reference's addition
order for accumulated PF/PA, and integer cross-products for winning percentage.
Postseason ties use original seed. The extension does not generate scenarios or
form public request, checkpoint or retained-result identities.

## Verified scope and performance

The hosted run passed 82 oracle and regression checks without skips. A
separate opt-in comparison passed on four synthetic 24-path jobs through
the application coordinator, spawn executor and disposable SQLite store.
The comparison verified exact ordered path summaries, request and scenario
identities, two in-job precision checkpoints, retained payload and provenance,
and worker cleanup. A separate two-path audit checked the full state and ledger
against Python.

| Matched ordering | Engine, Python to Rust | Submit to retained, Python to Rust | Peak process-tree RSS |
| --- | ---: | ---: | ---: |
| Python first | 575 to 510 ms | 663 to 594 ms | 145.4 to 144.6 MiB |
| Rust first | 553 to 546 ms | 636 to 639 ms | 144.4 to 144.6 MiB |

Time to first task ranged from 436 to 486 ms. One Python run split paths
14/10 between two completing workers. The other three jobs had one
completing worker under the same two-worker configuration. In the ordering
with one completing worker in both arms, a warm ten-path chunk dropped
from 9.1 to 1.6 ms. The sample establishes compiled feasibility. It did
not demonstrate a repeatable submit-to-retained improvement.

Cancellation is cooperative at the Python packing and batch boundaries.
Returning after cancellation discards that batch. Native execution errors
propagate. The service comparison uses the coordinator directly. HTTP
startup and transport, durable checkpoint resume, cancellation within a
Rust call and active transaction histories remain outside the verified scope.
The production application continues to use Python.


## Persistent weekly callback disposition

[PR #295](https://github.com/tdkelley2001/fantasy_football/pull/295) retains
the hybrid prototype as experimental correctness and negative performance
evidence. The [hosted Windows run](https://github.com/cjkelley01/fantasy_football/actions/runs/50084788332)
passed 88 compiled and reference checks and all three service crossover
cases. The full-result tests matched ordered ledgers, evolving states,
scoring histories and placements against the Python reference.

Across the two divergent synthetic 24-path comparisons, engine time rose
from 370 to 396 ms and from 356 to 376 ms. Submit-to-retained time rose
from 479 to 501 ms and from 490 to 504 ms. High-reuse engine time also
increased in both orderings. Worker participation varied. Despite 52
cache hits and 20 misses per divergent native run, every weekly window
crossed into Python, and Python reconstructed the result evidence.
The callback-per-week workstream is closed for performance promotion.
Durable restart, cancellation inside Rust, general fallback and authentic
throughput remain unverified. Production continues to use the Python
executor. The compiled fixed-roster prototype and differential fixtures
remain available for a future coherent native boundary.
