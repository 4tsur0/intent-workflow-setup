# Language-specific checks

| Scope | New project default; retain existing equivalent in established projects | Distinct review checks |
|---|---|---|
| Python | uv + uv.lock, Ruff, existing mypy/Pyright/ty, pytest | validate untyped input at boundaries; avoid blocking I/O in async paths; run installed package smoke, not only import from repo |
| FastAPI | pytest with httpx; compare generated OpenAPI and check lifespan/dependency overrides | compare status code, error body, auth, headers, and middleware order |
| Rust | Rust toolchain + Cargo.lock where applicable; fmt, clippy, cargo test --locked | only boundary conversions; validate Send/Sync, cancellation, memory ownership, panics at FFI |
| axum | Tower ServiceExt/oneshot, cargo test --locked; existing OpenAPI tool | verify router-layer order, request limits, content types, cancellation and extractor rejections |
| PyO3 | maturin and project Python lock; test installed wheel | compare public Python exceptions and typing; validate GIL access, panic propagation, native wheel on each promised platform |
| C++ | CMake presets + CTest, compiler warnings, clang-format/tidy where configured | RAII and ownership; run Debug and Release; ASan/UBSan in dedicated configured lane |
| C# | global.json, lock where configured, dotnet build and dotnet test | public nullability, cancellation propagation, target/packaging differences |
| WPF / WinUI 3 | Use supported SDK/runtime; container can check compatible compile only; native Windows installed-build smoke required | record actual deployed runtime (self-contained builds need republish); dialog ownership, Esc/Enter, focus, DPI, theme, installed app startup |
| TS / React | committed npm/pnpm lock, tsc --noEmit, configured linter, Vitest; Playwright for changed behavior | loading/empty/error states; typed API boundary; browser behavior and keyboard focus |
| HTML / CSS | app's lint/style pipeline; Playwright and configured axe | viewport changes, reduced motion, overflow and contrast; don't assume screenshots prove semantics |
