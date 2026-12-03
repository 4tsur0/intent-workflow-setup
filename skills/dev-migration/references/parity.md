# Migration checks

1. Define current inputs/outputs, tolerances, side effects, encoding, error contracts and non-goals. Capture fixtures against the old build. Compare with a CLI/test harness rather than a model.
2. Python → Rust: compare arbitrary precision, NaN/Inf and overflow, Unicode, decimal/time semantics and exception shape. Keep the FFI surface small; CPU-bound performance and correctness are separate gates.
3. Python → C#: compare null and missing attributes, UTC/local time and filesystem behavior, serialization settings and exact exceptions. Do not introduce a UI rewrite in the same patch.
4. WPF → WinUI 3: separate runtime/support change, package model and UI migration. Verify the installed Windows build: dialogs, activation, DPI, clipboard, resources/theme and shortcuts.
5. Make rollout reversible and pin both versions. Save raw per-case comparison, build/commit identifiers and affected failure paths. Keep rollback execution human-controlled.
