#!/bin/sh
# Start the real Electron app on a virtual screen (Linux VM test setup).
# Usage: tools/run-linux-headless.sh [prepare]
# The needed libraries are extracted to /tmp/omni-root by tools/setup-linux-test.sh.
set -e
ROOT=/tmp/omni-root
PROJ="$(cd "$(dirname "$0")/.." && pwd)"
export LD_LIBRARY_PATH="$ROOT/usr/lib/x86_64-linux-gnu:$ROOT/lib/x86_64-linux-gnu:$ROOT/usr/lib/x86_64-linux-gnu/dri"
export XDG_DATA_DIRS="$ROOT/usr/share:/usr/share"
export FONTCONFIG_FILE=/tmp/omni-fonts.conf
export OMNI_USER_DATA="$PROJ/.test-profile"
export DISPLAY=:99
export HOME=/tmp/omni-home
mkdir -p "$HOME" "$OMNI_USER_DATA" /tmp/.X11-unix

cat > /tmp/omni-fonts.conf <<EOF
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <dir>$ROOT/usr/share/fonts</dir>
  <cachedir>/tmp/omni-fontcache</cachedir>
  <include ignore_missing="yes">$ROOT/etc/fonts/conf.d</include>
</fontconfig>
EOF

is_running() {
  p=$(pgrep -x "$1" | head -1)
  [ -n "$p" ] || return 1
  [ "$(ps -o stat= -p "$p" 2>/dev/null | cut -c1)" != "Z" ]
}

if ! is_running Xvfb; then
  rm -f /tmp/.X11-unix/X99
  "$ROOT/usr/bin/Xvfb" :99 -screen 0 1200x800x24 -nolisten tcp -xkbdir "$ROOT/usr/share/X11/xkb" > /tmp/omni-xvfb.log 2>&1 &
  sleep 2
fi

if ! is_running x11vnc; then
  "$ROOT/usr/bin/x11vnc" -display :99 -forever -shared -rfbport 5900 -nopw -localhost -quiet > /tmp/omni-vnc.log 2>&1 &
  sleep 1
fi

if [ "$1" = "prepare" ]; then
  echo "virtual screen ready"
  exit 0
fi

exec "$PROJ/node_modules/electron/dist/electron" "$PROJ" \
  --no-sandbox --disable-gpu --remote-debugging-port=9222 \
  --disable-dev-shm-usage > /tmp/omni-app.log 2>&1
