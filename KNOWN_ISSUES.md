# Known issues
- Real Android SDK/Gradle/USB deployment, scrcpy and GUI layout require local validation; no real device in build workspace.
- Arabic text labels do not provide full bidirectional layout or English language switching.
- GitHub metadata inspection requires an independently authenticated gh; no publishing or auth UI.
- Gradle task uses conventional module directories and standard APK metadata. Customized output paths or split APKs require manual installation; split sets are unsupported.
- Snapshot excludes caches and Git history, preserves symbolic links, and is not an application-consistent live filesystem snapshot. Stop is checked between file chunks.
- UI log may omit lines under heavy load; count is shown on completion.
- Full equivalence to DOT X Studio not established; original archive was incomplete.
