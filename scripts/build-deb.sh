#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
out="${1:-dist}"
mkdir -p "$out"
out="$(realpath "$out")"
stage="$(mktemp -d)"
chmod 755 "$stage"
trap 'rm -rf -- "$stage"' EXIT
install -d "$stage/DEBIAN" "$stage/usr/bin" "$stage/usr/share/droidforge-studio" "$stage/usr/share/applications" "$stage/usr/share/doc/droidforge-studio"
cat > "$stage/DEBIAN/control" <<'CONTROL'
Package: droidforge-studio
Version: 0.4.0
Architecture: all
Maintainer: DroidForge Studio contributors
Depends: python3 (>= 3.10), python3-gi, gir1.2-gtk-4.0, gir1.2-adw-1, gir1.2-gtksource-5, gir1.2-gdkpixbuf-2.0, librsvg2-common
Recommends: adb, git, scrcpy
Suggests: gh
Section: devel
Priority: optional
Description: Lightweight Android USB development workbench
 Local Gradle builds, trusted update scripts, USB deployment and diagnostics.
CONTROL
install -m 644 engine.py studio.py discovery.py "$stage/usr/share/droidforge-studio/"
install -m 644 packaging/droidforge-studio.desktop "$stage/usr/share/applications/"
install -m 644 LICENSE "$stage/usr/share/doc/droidforge-studio/copyright"
install -m 644 README.md KNOWN_ISSUES.md "$stage/usr/share/doc/droidforge-studio/"
cat > "$stage/usr/bin/droidforge-studio" <<'LAUNCH'
#!/bin/sh
exec /usr/bin/python3 /usr/share/droidforge-studio/studio.py "$@"
LAUNCH
chmod 755 "$stage/usr/bin/droidforge-studio"
dpkg-deb --root-owner-group --build "$stage" "$out/droidforge-studio_0.4.0_all.deb"
