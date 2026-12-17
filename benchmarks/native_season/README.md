# Experimental native fixed-roster season kernel

This isolated WR-008 prototype uses the ranking and season contracts in
[METHODOLOGY](../../docs/METHODOLOGY.md) and
[TECHNICAL_REFERENCE](../../docs/TECHNICAL_REFERENCE.md). It has no service
dispatch or dependency in the application installation. The Python deterministic
season simulator remains the reference and the available executor for all
application requests.

## Build on Windows

Use a locally approved x64 Rust 1.85.1 or newer toolchain, the matching Windows
SDK and MSVC Build Tools for the MSVC target, and x64 CPython. In the appropriate
Developer PowerShell, from the repository root:

```powershell
python -m venv benchmarks/native_season/.venv
$nativePython = 'benchmarks/native_season/.venv/Scripts/python.exe'
& $nativePython -m pip install maturin==1.8.3 pytest
$env:VIRTUAL_ENV = (Resolve-Path 'benchmarks/native_season/.venv').Path
$env:PYO3_PYTHON = (Resolve-Path $nativePython).Path
Push-Location benchmarks/native_season
try { & ./.venv/Scripts/maturin.exe develop --release } finally { Pop-Location }
$env:PYTHONPATH = 'src;.'
& $nativePython -m pytest -q benchmarks/native_season/test_adapter.py
```

The Python package and crate metadata live here. The supported change is source
only until a native build and test run succeed. Keep wheel outputs and toolchain
files local. This workspace's Windows Application Control blocked the official
rustup bootstrap, so no wheel was built, compiled parity did not run and there
are no native timing or memory results.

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

Cancellation is cooperative at the Python packing and batch boundaries.
Returning after cancellation discards that batch. The offline adapter exercises
ordered split/resume inputs but does not perform application checkpoint writes
or retain results. A native execution error propagates. The application has only
the existing Python route. A future integration must establish identical
retained payloads and cancellation behavior before adding opt-in service
dispatch. Obtain end-to-end measurements through that dispatch, rather than
treating an offline scorer timing as submit-to-retained evidence.
