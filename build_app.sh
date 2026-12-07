#!/bin/sh
# Build "QBO Sole Close.app" with the qbo_rule program inside it, and zip it.
#
#   cd formal && lake build qbo_rule && cd ..     # the Apple-silicon program
#   ./build_app.sh [path/to/x86_64/qbo_rule]
#
# With the Intel program (the "qbo_rule-macos-x86_64" artifact of the CI job
# "qbo_rule on Intel macOS"), the two are joined into one program and the app
# is universal2. Without it the app is arm64 only and will not open on an Intel Mac.
# Needs .venv-build (Python with pyinstaller and certifi). Result: dist/QBO Sole Close.zip
set -eu
cd "$(dirname "$0")"
ARM=formal/.lake/build/bin/qbo_rule
[ -f "$ARM" ] || { echo "Build $ARM first: cd formal && lake build qbo_rule" >&2; exit 1; }
lipo "$ARM" -verify_arch arm64 || { echo "$ARM is not an arm64 program" >&2; exit 1; }

rm -rf build dist
mkdir -p build/program
if [ $# -ge 1 ]; then
  lipo "$1" -verify_arch x86_64 || { echo "$1 is not an x86_64 program" >&2; exit 1; }
  lipo -create "$ARM" "$1" -output build/program/qbo_rule
  ARCH=universal2
else
  cp "$ARM" build/program/qbo_rule
  ARCH=arm64
fi
chmod 755 build/program/qbo_rule

.venv-build/bin/pyinstaller --noconfirm --windowed --name "QBO Sole Close" \
  --target-arch "$ARCH" --add-binary "build/program/qbo_rule:." app.py
ditto -c -k --keepParent "dist/QBO Sole Close.app" "dist/QBO Sole Close.zip"
echo "Built dist/QBO Sole Close.zip ($ARCH)"
