#!/bin/sh
# Prepare a Linux VM (no root) to run the real Electron app on a virtual screen.
# Downloads the needed Ubuntu libraries and the noVNC web client into /tmp.
# Usage: tools/setup-linux-test.sh
set -e
APT=/tmp/omni-apt
ROOT=/tmp/omni-root
ARCH="$ARCHIVE_DIR_OVERRIDE"
[ -n "$ARCH" ] || ARCH="$APT/cache/archives"

if [ ! -f "$ROOT/usr/bin/Xvfb" ]; then
  mkdir -p "$APT/lists/partial" "$APT/cache/archives/partial" "$APT/etc" "$ROOT"
  cp /etc/apt/sources.list.d/ubuntu.sources "$APT/etc/ubuntu.sources"
  cp /var/lib/dpkg/status "$APT/status"
  cat > "$APT/apt.conf" <<EOF
Dir::State::lists "$APT/lists";
Dir::State::status "$APT/status";
Dir::Cache "$APT/cache";
Dir::Etc::sourcelist "$APT/etc/ubuntu.sources";
Dir::Etc::sourceparts "-";
Debug::NoLocking "1";
APT::Sandbox::User "root";
Acquire::Languages "none";
EOF
  export APT_CONFIG="$APT/apt.conf"
  apt-get update
  PKGS="xvfb x11vnc x11-xkb-utils xkb-data libgtk-3-0t64 libnss3 libnspr4 libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 libdbus-1-3 libgbm1 libasound2t64 libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libxshmfence1 libsecret-1-0 fonts-dejavu-core fonts-noto-core"
  apt-get install --download-only --yes --no-install-recommends $PKGS
  cd "$ARCH"
  for f in *.deb; do dpkg-deb -x "$f" "$ROOT"; done

  # Xvfb looks for xkbcomp in /usr/bin, which is read-only here.
  mkdir -p /tmp/xk
  ln -sf "$ROOT/usr/bin/xkbcomp" /tmp/xk/xkbcomp
  python3 - <<'PY'
p = '/tmp/omni-root/usr/bin/Xvfb'
data = open(p, 'rb').read()
old, new = b'/usr/bin\x00', b'/tmp/xk\x00\x00'
if data.count(old) == 1:
    open(p, 'wb').write(data.replace(old, new))
    print('patched Xvfb bin dir')
PY
  chmod +x "$ROOT/usr/bin/Xvfb"
fi

if [ ! -f /tmp/novnc/vnc.html ]; then
  cd /tmp
  curl -sL -o novnc.tar.gz https://github.com/novnc/noVNC/archive/refs/tags/v1.6.0.tar.gz
  rm -rf /tmp/novnc /tmp/novnc-extract
  mkdir -p /tmp/novnc-extract
  tar -xzf novnc.tar.gz -C /tmp/novnc-extract --strip-components=1
  mv /tmp/novnc-extract /tmp/novnc
fi

chmod +x "$ROOT/usr/bin/Xvfb" "$ROOT/usr/bin/x11vnc" 2>/dev/null || true
echo "Linux test setup ready"
