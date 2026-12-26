# 0.4.0 release gates
1. Run all unit/regression tests.
2. Run GTK smoke with xvfb/DBus: window creation, syntax, language/RTL, worker and clipboard.
3. Build Debian and inspect payload, dependencies and checksums.
4. Review source for secrets and ensure unchanged engine.
5. Only publish Release after gate passes. Real user device acceptance remains separate; document scope.
