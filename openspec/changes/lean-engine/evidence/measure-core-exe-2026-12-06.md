REPORT: a Mathlib-free Lean exe is small and fast, and the macOS stamp can be lowered for both exes (omni-rule.md read in full; it binds this task)

Consumers and stakes: Diego (plan shape) and Mac-app users (download size, older macOS).

Setup: macOS 27.0.1, arm64, Lean 4.32.0, Pacioli pin untouched. I ran no lake update and installed nothing. I ran one build at a time. Commands ran in formal/ with PATH=$HOME/.elan/bin:$PATH.

## 1. Core-only executable (no Mathlib, no Pacioli)

Setup: temp files TmpCore.lean and TmpCoreExe.lean plus lakefile stanzas.
- TmpCore.lean has no imports. It holds copies of `plan`, `Outcome`, `accept`, `Problem`, `positiveDrawIsContribution` and `drawNeedsConfirmation`, in `namespace QboSoleClose`, with `ℕ` written as `Nat`.
- TmpCoreExe.lean is the same `main` (argv: `plan RE DRAW CAP`, `accept DRAW|- CAP|- EQUITYCSV RE DRAWBAL CONFIRMED`) with `import TmpCore`.

Build: `lake build tmpcore` → `Build completed successfully (6 jobs).` 6.2 s wall, from nothing.

Outputs, same as the Mathlib exe's:
```
$ tmpcore plan 100 -30 50        → QboSoleClose.Outcome.post 30 0
$ tmpcore plan 100 -300 50       → QboSoleClose.Outcome.insufficient
$ tmpcore plan 100 20 5          → QboSoleClose.Outcome.reclassify 20
$ tmpcore accept 1 2 1,2,3 9 -5 false → QboSoleClose.Problem.ok
$ tmpcore accept 1 2 1,2,3 9 5 false  → QboSoleClose.Problem.unconfirmedPositiveDraw
$ tmpcore accept - 2 1,2,3 9 5 false  → QboSoleClose.Problem.missing
```

Size:
- `ls -l .lake/build/bin/tmpcore` → 2,339,824 bytes (`du -h`: 2.2M).
- After `strip -x`: 1,790,576 bytes.
- `gzip -c | wc -c` → 634,277.
- `ditto -c -k` zip → 634,647.
- For comparison, the Mathlib exe I rebuilt for part 2 (`tmpfull`, importing QboSoleClose): `ls -l` → 110,848,512 bytes. `ditto` zip → 33,068,106 bytes. gzip → 33,067,736.

`otool -L`:
```
/usr/lib/libc++.dylib (compatibility version 1.0.0, current version 1356.0.0 for libSystem)
/usr/lib/libSystem.B.dylib (compatibility version 1.0.0, current version 1356.0.0)
```
The libc++ line is exactly `(compatibility version 1.0.0, current version 1.0.0)`. Only system libs; the exe is statically linked.

`file` → `Mach-O 64-bit executable arm64`. `codesign -dv` → ad-hoc, linker-signed.

Wall time, 20 calls each. Method: `/usr/bin/python3 -I bench.py <exe> <args>`, using subprocess.run and perf_counter, back to back (hot page cache). The script is at /private/tmp/claude-501/-Users-diegoaguilar-canabal-Desktop/9361cfdc-e77f-4aa9-b6d0-4dbb073f2664/scratchpad/bench.py.

| call | median | min | max |
|---|---|---|---|
| `plan 100 -30 50` | 3.5 ms | 3.2 | 4.9 |
| `accept 1 2 1,2,3 9 5 false` | 3.4 ms | 3.2 | 4.4 |
| `/usr/bin/true` (control) | 1.8 ms | 1.5 | 2.8 |

A second pass, after the 13.0 relink in part 2, gave 3.6 ms and 3.5 ms medians. The earlier Mathlib exe measurement was 25.9 and 28.4 ms, so core-only is about 7 to 8 times faster per call. Not measured: cold start after reboot, or Gatekeeper.

**Can a Mathlib-free module still be imported by QboSoleClose.lean for its proofs? Yes, shown by building it.**
- I made TmpSole.lean as a byte-copy of QboSoleClose.lean with the six definitions above deleted (`diff` shows only `import TmpCore` added and those definitions removed). The theorems are untouched, in the same `namespace QboSoleClose`, importing both Pacioli and TmpCore.
- `lake build TmpSole` → `Built TmpSole (6.1s)`, `Build completed successfully (662 jobs).`
- `grep -c sorry TmpSole.lean` → 0.
- Axioms from `lake env lean` with `#print axioms`:
  - `plan_meets_spec`: [propext, Classical.choice, Quot.sound]
  - `accept_meets_spec`: [propext, Quot.sound]
  - `equity_unchanged`: [propext, Quot.sound]
- Red run: I changed `-draw > re ∧` to `-draw < re ∧` in TmpCore.lean only. `lake build TmpSole` then failed with `error: TmpSole.lean:168:26: Invalid ⟨...⟩ notation ...`, `omega could not prove the goal` (lines 168, 177) and `build failed`. After restoring TmpCore, the build passed again. So the proofs really are about the imported definitions, not copies.
- The proofs state facts about the core definitions, so the exe's code is exactly what is proved, with no copy to drift. This is a structural change to QboSoleClose.lean: the six definitions move out into a Lean-core-only module that it imports. The core-only versions need `Nat` in place of `ℕ`, because the `ℕ` notation comes from Mathlib. I did not measure the other direction (an exe that imports the proof file but only reaches the core definitions). The earlier 106 MB result says importing QboSoleClose links the whole Mathlib closure.

## 2. Minimum-macOS stamp: it can be lowered for both executables

Cause:
- Lake sets `MACOSX_DEPLOYMENT_TARGET=99.0` at link time unless the variable is already set. The verbose link line shows `MACOSX_DEPLOYMENT_TARGET=99.0 .../bin/clang -o .../tmpcore @.../tmpcore.rsp`.
- The toolchain source says so: `src/lean/Leanc.lean:33` and `src/lean/lake/Lake/Build/Actions.lean:146` set it only when it is not already set.
- The default is deliberate there, to silence ld64.lld "newer than target minimum" warnings.

Method A, environment variable (core exe). Command: `MACOSX_DEPLOYMENT_TARGET=<V> lake build tmpcore`, with the exe deleted first. `otool -l tmpcore | grep -A4 LC_BUILD_VERSION`:

| V | LC_BUILD_VERSION | runs? | ld64.lld warnings |
|---|---|---|---|
| 13.0 | platform 1, minos 13.0, sdk 13.0 | yes (`Outcome.post 30 0`) | 193 (191 gmp objects "has version 15.0.0", 2 Lean-compiled objects "28.0.0") |
| 11.0 | minos 11.0, sdk 11.0 | yes | 193, same |
| 26.0 | minos 26.0, sdk 26.0 | yes | 2 |
| 28.0 | minos 28.0, sdk 28.0 | yes | 0 |

With the env var set, a clean recompile of the c.o files (deleting `ir/TmpCore*.c.o.export*`) gave `minos 13.0` on both objects. The warnings then fell to 191, all libgmp.a objects stamped 15.0.

Method B, a lakefile link argument, with no env var (`env -u MACOSX_DEPLOYMENT_TARGET`). Stanza:
```
[[lean_exe]]
name = "tmpcore"
root = "TmpCoreExe"
moreLinkArgs = ["-mmacosx-version-min=13.0"]
```
Result: `otool -l` → `cmd LC_BUILD_VERSION / cmdsize 32 / platform 1 / minos 13.0 / sdk 13.0`. The exe runs (`QboSoleClose.Outcome.post 30 0`). Lake's 99.0 env does not override the flag.

The Mathlib exe (`tmpfull`, `root = "TmpFullExe"`, `import QboSoleClose`), same stanza with `moreLinkArgs`:
- `lake build tmpfull` → `Build completed successfully (1307 jobs).` Took 8.9 s because the libraries were already built.
- `otool -l` → `platform 1, minos 13.0, sdk 13.0`.
- Output of `plan 100 -30 50` → `QboSoleClose.Outcome.post 30 0`, and `accept 1 2 1,2,3 9 5 false` → `Problem.unconfirmedPositiveDraw`.
- `otool -L` → libc++ and libSystem only.
- The link gave 842 warnings: 645 objects (the prebuilt Mathlib, Pacioli and QboSoleClose objects) "has version 28.0.0" and 197 libgmp objects "has version 15.0.0". The build still exited 0.

What was not tested:
- The stamp says 13.0, but I only ran the exes on macOS 27.0.1. No older macOS exists here, so whether they actually run on macOS 13 to 26 is untested.
- The linked objects declare newer versions than the stamp says: libgmp.a objects are stamped 15.0 (not changeable without a new toolchain), and the prebuilt Mathlib objects are stamped 28.0 because they were compiled with this machine's default target.
- The core exe's own objects can be recompiled for 13.0 (shown above). The Mathlib exe's cannot, short of rebuilding Mathlib with `MACOSX_DEPLOYMENT_TARGET` set. I did not do that, as it is a heavy build.
- So the honest lowest floor with the pinned toolchain's libgmp is 15.0, and the lowest the linker accepts without objecting is 28.0 for the prebuilt Mathlib exe. 13.0 is a label, not verified.
- Intel was not measured. Last report: the toolchain is arm64 only.

## Cleanup

Temporary files removed: TmpCore.lean, TmpCoreExe.lean, TmpSole.lean, TmpFullExe.lean, and the lakefile restored from a byte copy. `shasum` on lakefile.toml, QboSoleClose.lean and lake-manifest.json is unchanged against the values taken before. Build artifacts matching `*tmpcore*`, `*tmpsole*` or `*tmpfull*` under .lake: 0 left. I did not commit.

```
$ cd /Users/diegoaguilar-canabal/Desktop/qbo-closing-entry && git status --short formal
(empty)
```
Side note: scratch files (copies, bench outputs, extracted .o files) remain in the scratchpad dir .../scratchpad/m5. A stray copy of TmpCore.lean that I wrote into the existing directory /tmp/x was deleted.

## Failures Diego or a Mac-app user would hit, from these numbers

1. A Mathlib-linked exe adds about 33 MB to the zipped download (110.8 MB raw, 33.1 MB zipped). The core-only exe adds about 0.6 MB zipped (2.3 MB raw). The Mathlib-free module removes this failure, and the proofs can still import it (shown, with a red run).
2. Per-call cost is about 26 to 28 ms for the Mathlib exe and about 3.5 ms for the core exe. This only matters if something spawns it in a loop.
3. The old 99.0 stamp is a Lake default, not a property of the code, and `moreLinkArgs = ["-mmacosx-version-min=13.0"]` in each exe stanza overrides it. The 13.0 stamp rests on untested ground: libgmp is stamped 15.0, and (for the Mathlib exe) 645 prebuilt objects are stamped 28.0. A user on macOS 13 to 14 could still hit a refusal or a crash. Nobody has run it on an older macOS.
4. Intel Macs: the toolchain and the .lake objects are arm64 only, as the previous report found. The core exe is the cheap one to build for x86_64, since a Mathlib exe would need a Mathlib rebuild. That x86_64 build was not attempted here, because it needs an Intel toolchain.
5. The core-only exe's `ℕ` becomes `Nat` in the moved definitions. QboSoleClose.lean must use the same definitions through the import (as TmpSole did), or the exe's code and the proved code could drift apart.
6. The exe still prints Lean `repr` text (`QboSoleClose.Outcome.post 30 0`). The earlier report noted Python needs a parser or the exe a JSON printer. This was not touched here.
