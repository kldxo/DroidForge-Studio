# DroidForge Studio 0.4.0 (release candidate)
A native GTK4 / Libadwaita Linux Android workbench with GtkSourceView Bash editor, bilingual Arabic/English interface, and the original USB-only deployment engine.

## Install / run
Ubuntu 24.04 or Debian with GTK4, Libadwaita and GtkSourceView 5:
```sh
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-gtksource-5 gir1.2-gdkpixbuf-2.0 librsvg2-common adb git scrcpy
bash run.sh
```
Build a .deb via `bash scripts/build-deb.sh`; install with `sudo apt install ./dist/droidforge-studio_0.4.0_all.deb`.
Android SDK, JDK, Gradle and optional gh require separate installation.

## Features
- Native Arabic RTL / English LTR, original SVG icons, dark theme and grouped tools.
- Bounded discovery of Gradle projects in Projects, Downloads, Documents and working directory; select a single result. No Gradle execution during discovery.
- USB and installed tools detection. Exactly one authorized physical USB phone for deployment.
- Bash script syntax highlighting, line numbers; build, deploy, install APK, mirror, Logcat.
- Private cancellable backups, restore to a separate directory, local Git inspection, optional GitHub metadata via gh.
- Build without phone; reject stale or ambiguous APK output. No simulator.

## Security
Bash and Gradle are NOT sandboxed: only use trusted projects and scripts. Backup contents remain local and may include secrets. Device and Git operations are user initiated; initial launch only checks tools and ADB. MIT license; external libraries remain under their own licenses and are not bundled.

## Validation
```sh
/usr/bin/python3 -m unittest discover -s tests -v
xvfb-run -a dbus-run-session -- /usr/bin/python3 smoke_ui.py
bash scripts/build-deb.sh
```
Do not publish a release until the runtime smoke test and package gates pass.
