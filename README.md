# DroidForge Studio 0.3.0

An independent, lightweight Linux desktop workbench for developers who build Android apps and deploy to a real USB phone. Python 3.10+ / Tkinter. No emulator, bundled Android SDK, or telemetry.

## Install
On Ubuntu/Debian with an appropriate Android SDK, JDK and Gradle installed:
```sh
sudo apt install ./droidforge-studio_0.3.0_all.deb
droidforge-studio
```
For source use: `sudo apt install python3-tk adb git scrcpy`, then `bash run.sh`. Optional GitHub repository inspection uses an installed, separately authenticated GitHub CLI (`gh`).

## Workflow
1. Choose the Gradle project root; enter its assemble task, e.g. `:app:assembleDebug`.
2. Compile without a phone, or connect exactly one authorized physical USB phone and choose build/run.
3. To run a trusted Bash update, paste the script. A private source snapshot is created first. Restore creates a new directory, not an in-place overwrite.
4. Use Logcat, scrcpy, local Git inspection or optional GitHub repository metadata inspection. Stop cancels active commands.
5. APK install uses aapt2 to identify the launch activity and targets the selected USB serial. Automatic build/run requires a single newly generated universal APK.

## Security
Bash and Gradle execute with your user's permissions; they are NOT sandboxed. Only run trusted projects and scripts. Backups exclude build/cache/Git directories but can contain private data and preserve symlinks, so do not share them blindly. No credentials are collected or embedded. GitHub inspection uses the user's existing gh authentication; the app does not publish repositories.
## Build / test
```sh
python3 -m unittest discover -s tests -v
bash scripts/build-deb.sh
```
See TEST_REPORT.md and KNOWN_ISSUES.md for verified scope and limitations.
MIT licensed; no third-party source bundled. Python, Tk, Gradle, Android SDK, Git, gh and scrcpy remain separately installed tools under their own licenses.
