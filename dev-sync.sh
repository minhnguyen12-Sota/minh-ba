#!/usr/bin/env bash
set -euo pipefail
# Sync local changes to ~/.claude/ for testing — same paths as release tar.gz
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.claude"
echo "Syncing to $DEST ..."
for dir in skills agents rules templates; do
  [ -d "$ROOT_DIR/$dir" ] && cp -R "$ROOT_DIR/$dir"/. "$DEST/$dir/" 2>/dev/null || true
done
cp "$ROOT_DIR/scripts/hooks/"*.sh "$DEST/hooks/" 2>/dev/null || true
for dir in core scripts docs; do
  [ -d "$ROOT_DIR/$dir" ] && cp -R "$ROOT_DIR/$dir"/. "$DEST/ba-kit/$dir/" 2>/dev/null || true
done
rm -rf "$DEST/ba-kit/scripts/hooks" "$DEST/ba-kit/scripts/ba-kit" 2>/dev/null || true
cp "$ROOT_DIR/scripts/ba-kit" "$HOME/.local/bin/ba-kit" 2>/dev/null || true
chmod +x "$HOME/.local/bin/ba-kit" 2>/dev/null || true
echo "Done."
