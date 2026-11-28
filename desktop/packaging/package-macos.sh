#!/usr/bin/env bash
set -euo pipefail

BUILD_DIR="${1:-build/ci}"
OUT_DIR="${2:-dist}"
ARCH="${3:-arm64}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$OUT_DIR"

APP="$BUILD_DIR/QuantaDesktop.app"
if [[ ! -d "$APP" ]]; then
  APP="$(find "$BUILD_DIR" -maxdepth 2 -name 'QuantaDesktop.app' -type d -print -quit)"
fi
if [[ ! -d "$APP" ]]; then
  echo "QuantaDesktop.app not found" >&2
  exit 1
fi

DEPLOY="$(command -v macdeployqt)"
"$DEPLOY" "$APP" -dmg -no-translations -always-overwrite

DMG="$(find "$(dirname "$APP")" -maxdepth 1 -name '*.dmg' -print -quit)"
if [[ -z "$DMG" ]]; then
  echo "DMG was not produced" >&2
  exit 1
fi
cp "$DMG" "$OUT_DIR/Quanta-macOS-$ARCH.dmg"
echo "Wrote $OUT_DIR/Quanta-macOS-$ARCH.dmg"
