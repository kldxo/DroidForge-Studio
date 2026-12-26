# 0.4.0 release candidate
- Baseline source: all 15 files matched GitHub main 8f2c5f40e1e3f55d2be8485b56c657f274a49745.
- Core engine unchanged. 24 automated unit/regression/discovery tests passed locally.
- GTK4, Libadwaita and GtkSourceView are absent from the build workspace; GUI smoke is NOT yet verified locally. CI gate must pass before release.
- Android USB, Gradle, real device and visual acceptance require local validation.

- Local Debian build and package inventory passed; common credential pattern scan passed.
