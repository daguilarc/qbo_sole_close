REPORT: compiled Lean executable from formal/QboSoleClose.lean, measured on this Mac (omni-rule.md read in full; it binds this task)

Consumers and stakes: Diego (the plan needs these numbers) and Mac-app/Terminal users (they receive the binary).

Setup: macOS 27.0.1 (`sw_vers`), arm64 (`uname -m`), Lean 4.32.0 (`lake --version` → "Lake version 5.0.0-src+8c9756b (Lean version 4.32.0)"), Pacioli pinned at 06b1e85. I added a temporary `TmpMeasure.lean` and a `[[lean_exe]] name="tmpmeasure" root="TmpMeasure"` stanza to lakefile.toml. It imports QboSoleClose and exposes `plan RE DRAW CAP` and `accept DRAW|- CAP|- EQUITYCSV RE DRAWBAL CONFIRMED`. Outputs were correct and matched the Lean definitions:
- `tmpmeasure plan 100 -30 50` → `QboSoleClose.Outcome.post 30 0`
- `plan 100 -300 50` → `...insufficient`
- `plan 100 20 5` → `...reclassify 20`
- `accept 1 2 1,2,3 9 -5 false` → `...Problem.ok`
- `accept 1 2 1,2,3 9 5 false` → `...unconfirmedPositiveDraw`
- `accept - 2 1,2,3 9 5 false` → `...missing`

Output is Lean `repr` text (e.g. `QboSoleClose.Outcome.post 30 0`). The Python caller would have to parse it, or the exe would have to be changed to print JSON. I did not measure that.

1. Build
- It builds with the pinned toolchain and Pacioli. No lake update, no install.
- Command: `export PATH=$HOME/.elan/bin:$PATH; cd formal; lake build tmpmeasure`
- First build, library already built: `Build completed successfully (1307 jobs).` `lake build tmpmeasure 2.37s user 2.39s system 30% cpu 15.452 total`. This included rebuilding QboSoleClose:c.o (1.6s), probably because the lakefile changed.
- Clean exe-only rebuild: I deleted every `*tmpmeasure*` file under .lake/build (the exe, .hash/.rsp/.trace, the ir/TmpMeasure.c* files, and the lib/lean/TmpMeasure.* files). Then `lake build tmpmeasure` gave `Built TmpMeasure (5.0s)`, `Built TmpMeasure:c.o (336ms)`, `Built tmpmeasure:exe (2.3s)`, `lake build tmpmeasure 2.09s user 1.72s system 42% cpu 8.921 total`. So the clean build is about 9s with the library prebuilt.
- Not measured: a build with the library and Mathlib not already built. Existing .lake is 2.3 GB, with 485 MB of Mathlib build output under .lake/packages/mathlib/.lake.
- Old executables are present in the ignored .lake/build/bin from Nov 15: `cases` (110,832,496 bytes) and `selection-cases` (110,833,184 bytes). Neither is in the current lakefile.toml. Their size matches the new exe.

2. Size and linked libraries
- `ls -l .lake/build/bin/tmpmeasure` → 110,848,480 bytes (`du -h`: 106M). It is huge because the whole Mathlib import closure is linked in (tmpmeasure.rsp lists about 666 object files).
- `strip -x` gives 88,045,672 bytes (about 84 MiB). I confirmed the stripped copy still runs.
- `otool -L`:
  - /usr/lib/libc++.dylib
  - /usr/lib/libSystem.B.dylib
  - Both are system libraries. There are no Lean, gmp or libuv dylibs. The binary is statically linked.
- Not measured: compressed size (zip/dmg), which matters for download size.

3. Architecture, Intel build
- `file` → `Mach-O 64-bit executable arm64`.
- An x86_64 build cannot be made without installing something. The toolchain is arm64-only:
  - `file` on lean and leanc → arm64.
  - `lipo -info` on libleanrt.a and libInit.a → `Non-fat file: ... is architecture: arm64`.
  - The Mathlib and Pacioli objects in .lake are also arm64.
- I tried: `leanc -arch x86_64 -c .lake/build/ir/TmpMeasure.c` produced an x86_64 object. Linking it failed with `ld64.lld: warning: .../libleancpp.a has architecture arm64 which is incompatible with target architecture x86_64`. The same warning appeared for libInit.a, libStd.a, libLean.a, libleanrt.a, libLake.a, libgmp.a and libuv.a, and no output file was produced.
- To build x86_64 you would need an x86_64 Lean 4.32.0 toolchain (the Intel macOS release of the same version, installed via elan on an Intel Mac or a CI runner). You would also need to rebuild Mathlib and Pacioli with it, since the objects are arch-specific. A universal binary would then need `lipo -create` on the two builds. The x86_64 toolchain would also need a stage-by-stage check to confirm it can be installed and used here.
- You cannot run or test an x86_64 binary on this Mac either. `arch -x86_64 /usr/bin/true` → `Bad CPU type in executable`, and /Library/Apple/usr/share/rosetta does not exist, so Rosetta is not installed. Installing it would also count as an install.

4. Wall-clock per call
- Method: /usr/bin/python3 -I with subprocess.run and perf_counter, 20 runs each. The script is at /private/tmp/claude-501/-Users-diegoaguilar-canabal-Desktop/9361cfdc-e77f-4aa9-b6d0-4dbb073f2664/scratchpad/bench.py.
- `plan 100 -30 50`: median 25.9 ms (min 24.8, max 28.7, first run 26.7).
- `accept 1 2 1,2,3 9 5 false`: median 28.4 ms (min 25.2, max 31.1, first 26.1).
- Control, `/usr/bin/true`: median 1.9 ms.
- Not measured: an app-cold start after reboot or first launch, Gatekeeper or notarisation overhead, a machine under load.
- Caveat: the 20 runs were back to back, so the 110 MB file was already in the page cache for all of them. The "first" figures above are from that same hot sequence, not from a true cold start.

5. Runs without a Lean toolchain
- I copied the exe to .../scratchpad/cleanrun/qbo, outside the repo.
- `env -i ./qbo plan 100 -30 50` → `QboSoleClose.Outcome.post 30 0`, exit 0. `env -i ./qbo accept 1 2 1,2,3 9 5 false` → exit 0. The stripped copy also worked.
- I also ran it under `sandbox-exec` denying file-read on ~/.elan and on the repo. The result was still `Outcome.post 30 0`, exit 0. The control `cat ~/.elan/bin/lean` under the same profile gave `Operation not permitted`, so the denial was effective.
- `strings -a qbo | grep -c -E "\.elan|qbo-closing-entry|/Desktop/"` → 0, so no embedded toolchain or repo paths.
- `DYLD_PRINT_LIBRARIES` shows only the exe plus /usr/lib libc++, libc++abi and libSystem, with its system subdylibs.
- Bad input exits 2 with a message (`bad ints`, `usage`), a behaviour of my test source only.
- This test does NOT cover:
  - A different Mac or an older macOS. The Mach-O `LC_BUILD_VERSION` says platform 1, `minos 99.0`, `sdk 99.0`. It ran fine here on macOS 27.0.1, but I cannot test whether older macOS versions refuse it or only warn.
  - An Intel Mac (see section 3).
  - Gatekeeper, quarantine or notarisation. The binary carries only an ad-hoc linker signature (`codesign -dv`: `flags=0x20002(adhoc,linker-signed)`, `Identifier=tmpmeasure`) and has no quarantine xattr, since it was copied locally. A downloaded or bundled binary is not tested. Shipping inside a Mac app normally needs signing and notarisation with a Developer ID, which was not tested.
  - Another user account's filesystem state, and Mac App Store sandboxing.

6. Cleanup
- I removed TmpMeasure.lean and restored lakefile.toml from a byte copy, then deleted the tmpmeasure build artifacts (`find .lake -iname '*tmpmeasure*' | wc -l` → 0).
- `cd formal && git status --short .` printed nothing (empty), and `git diff --stat -- .` printed nothing. formal/ contains only QboSoleClose.lean, lake-manifest.json, lakefile.toml and lean-toolchain. I made no commit and ran no lake update. The toolchain and the Pacioli pin are unchanged.

Failures Diego or a Mac-app user would hit, from these numbers
1. Bundle size: the executable is about 106 MB (about 84 MiB stripped) because it statically links all of Mathlib's closure. That is a heavy addition to an app download or update. Compressed size is unmeasured.
2. Intel Macs: the toolchain, libs and prebuilt Mathlib are arm64-only, and an Intel user would get a `Bad CPU type` failure. Supporting them needs an x86_64 toolchain and a Mathlib rebuild on Intel hardware or CI, then `lipo` for a universal binary. It cannot be done here without installing something.
3. Call latency: about 26 to 28 ms per call, versus about 2 ms for a trivial process. That is fine for one close, but about 0.5 s if a loop spawns the binary 20 times, and the first-launch cost from disk or after Gatekeeper scanning was not measured.
4. Distribution trust: a downloaded or bundled binary with only an ad-hoc signature would likely be blocked or warned about by Gatekeeper until it is Developer-ID signed and notarised. This was not tested.
5. Older macOS: minos 99.0 is a risk for users on macOS versions older than this one. It ran on macOS 27.0.1 here, and nothing older was tested.
6. Build dependence: someone must build with the pinned toolchain and the 2.3 GB .lake tree (about 9 s for the exe alone, but the library and Mathlib build time was not measured). Terminal users without Lean need the prebuilt binary, which is one more artifact to keep in sync with formal/QboSoleClose.lean.
7. Interface: output is Lean `repr` text, so the Python caller needs a parser or the exe needs a JSON printer. Also, `accept` takes an `Option` and an equity list, so argv encoding choices (`-` for none, comma-separated list) would have to be settled in the plan.
