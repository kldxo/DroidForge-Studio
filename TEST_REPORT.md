# Verification report — 0.3.0
- Original ZIP integrity: passed.
- Baseline: 5 tests passed.
- Updated: 20 tests passed, including actual subprocess success/failure/timeout/cancellation and filesystem snapshots. ADB, Gradle and gh workflow tests use mocks, not real devices or remote requests.
- Python compileall: passed.
- Debian package construction and payload inspection: see build verification.
- GUI rendering, real Android SDK/Gradle/USB, scrcpy and live authenticated GitHub checks: not tested.
- No original DOT X Studio or iDotx code was included or modified. Review was limited to supplied independent DroidForge files.

- Package root permissions 0755; extracted launcher and packaged Python imports verified.
- Secret scan of source: no common credential patterns detected; heuristic, not a formal audit.
