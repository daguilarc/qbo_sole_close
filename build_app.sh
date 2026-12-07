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
#
# Everything the build needs is checked before the old build and dist folders are deleted.
# After building, the program inside the app is run once; the script stops, without making
# the zip, if it does not answer.
set -eu
cd "$(dirname "$0")"
ARM=formal/.lake/build/bin/qbo_rule
PYI=.venv-build/bin/pyinstaller
APP="dist/QBO Sole Close.app"

for tool in lipo ditto; do
  command -v "$tool" >/dev/null || { echo "$tool not found" >&2; exit 1; }
done
[ -x "$PYI" ] || { echo "$PYI not found: create .venv-build (Python with pyinstaller and certifi)" >&2; exit 1; }
.venv-build/bin/python -c "import certifi" 2>/dev/null || { echo ".venv-build has no certifi module" >&2; exit 1; }
for f in app.py qbo_sole_close.py qbo_keychain.py; do
  [ -f "$f" ] || { echo "$f not found next to build_app.sh" >&2; exit 1; }
done
[ -f "$ARM" ] || { echo "Build $ARM first: cd formal && lake build qbo_rule" >&2; exit 1; }
lipo "$ARM" -verify_arch arm64 || { echo "$ARM is not an arm64 program" >&2; exit 1; }
if [ $# -ge 1 ]; then
  [ -f "$1" ] || { echo "$1 not found" >&2; exit 1; }
  lipo "$1" -verify_arch x86_64 || { echo "$1 is not an x86_64 program" >&2; exit 1; }
fi

rm -rf build dist
mkdir -p build/program
if [ $# -ge 1 ]; then
  lipo -create "$ARM" "$1" -output build/program/qbo_rule
  ARCH=universal2
else
  cp "$ARM" build/program/qbo_rule
  ARCH=arm64
fi
chmod 755 build/program/qbo_rule

"$PYI" --noconfirm --windowed --name "QBO Sole Close" \
  --target-arch "$ARCH" --add-binary "build/program/qbo_rule:." app.py

# The app looks for the program in its Frameworks folder (sys._MEIPASS): run that copy.
ANSWER=$("$APP/Contents/Frameworks/qbo_rule" amount 1.5 2>&1) || ANSWER="(failed) $ANSWER"
case "$ANSWER" in
  *'"cents":150,'*) ;;
  *) echo "The qbo_rule program inside the app did not answer 'amount 1.5' as expected: $ANSWER" >&2; exit 1 ;;
esac

ditto -c -k --keepParent "$APP" "dist/QBO Sole Close.zip"
echo "Built dist/QBO Sole Close.zip ($ARCH); the bundled program answered: $ANSWER"
