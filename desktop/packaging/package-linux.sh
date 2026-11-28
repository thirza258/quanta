#!/usr/bin/env bash
set -euo pipefail

BUILD_DIR="${1:-build/ci}"
OUT_DIR="${2:-dist}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TOOLS="${TOOLS_DIR:-$ROOT/build/tools}"
mkdir -p "$TOOLS" "$OUT_DIR"

if [[ ! -x "$TOOLS/linuxdeploy" ]]; then
  curl -fL --retry 3 -o "$TOOLS/linuxdeploy" \
    https://github.com/linuxdeploy/linuxdeploy/releases/download/continuous/linuxdeploy-x86_64.AppImage
  chmod +x "$TOOLS/linuxdeploy"
fi
if [[ ! -x "$TOOLS/linuxdeploy-plugin-qt" ]]; then
  curl -fL --retry 3 -o "$TOOLS/linuxdeploy-plugin-qt" \
    https://github.com/linuxdeploy/linuxdeploy-plugin-qt/releases/download/continuous/linuxdeploy-plugin-qt-x86_64.AppImage
  chmod +x "$TOOLS/linuxdeploy-plugin-qt"
fi

APPDIR="$ROOT/build/AppDir"
rm -rf "$APPDIR"
rm -f "$ROOT"/*.AppImage "$OUT_DIR"/*.AppImage
export APPIMAGE_EXTRACT_AND_RUN=1
export PATH="$TOOLS:$PATH"
export QMAKE="${QMAKE:-$(command -v qmake6 || command -v qmake)}"
export LD_LIBRARY_PATH="${QT_ROOT_DIR:-}/lib:${LD_LIBRARY_PATH:-}"

# linuxdeploy's Qt plugin deploys every SQL driver, including drivers for
# optional third-party client libraries that are not installed on build hosts.
# Only the SQLite driver is used by Quanta; hide the others for the deployment
# run and restore them afterwards.
QT_PREFIX="$(cd "$(dirname "$QMAKE")/.." && pwd)"
SQL_DRIVERS="$QT_PREFIX/plugins/sqldrivers"
HIDDEN="$TOOLS/hidden-sqldrivers"
mkdir -p "$HIDDEN"
restore_sql_drivers() {
  if [[ -d "$HIDDEN" ]]; then
    find "$HIDDEN" -maxdepth 1 -type f -name '*.so' -exec mv {} "$SQL_DRIVERS/" \; 2>/dev/null || true
  fi
}
trap restore_sql_drivers EXIT
if [[ -d "$SQL_DRIVERS" ]]; then
  find "$SQL_DRIVERS" -maxdepth 1 -type f -name '*.so' ! -name 'libqsqlite.so' -exec mv {} "$HIDDEN/" \;
fi

"$TOOLS/linuxdeploy" \
  --appdir "$APPDIR" \
  --executable "$(realpath "$BUILD_DIR/QuantaDesktop")" \
  --desktop-file "$ROOT/packaging/quanta.desktop" \
  --icon-file "$ROOT/packaging/quanta.png" \
  --plugin qt \
  --output appimage

BUILT="$(find "$ROOT" "$OUT_DIR" -maxdepth 2 -name '*.AppImage' -print -quit 2>/dev/null || true)"
if [[ -z "$BUILT" ]]; then
  BUILT="$(find . -maxdepth 2 -name '*.AppImage' -print -quit)"
fi
if [[ -z "$BUILT" ]]; then
  echo "AppImage was not produced" >&2
  exit 1
fi
cp "$BUILT" "$OUT_DIR/Quanta-Linux-x64.AppImage"
chmod +x "$OUT_DIR/Quanta-Linux-x64.AppImage"
echo "Wrote $OUT_DIR/Quanta-Linux-x64.AppImage"
