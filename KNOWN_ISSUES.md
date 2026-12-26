# Known issues
- GTK runtime and real phone must be verified before production readiness. UI smoke requires a virtual display and GTK libraries; a physical Android device is not available in cloud.
- Discovery scans bounded conventional folders; manually choose other locations. Tools check reports presence, not SDK/JDK compatibility.
- Build task remains manually specified; custom modules, split APKs and nonstandard output paths are not automatically supported.
- Bash editor supports scripts, not a complete Android code IDE. Backups are not application-consistent filesystem snapshots.
- GitHub integration is read-only repository metadata using separately authenticated gh.
