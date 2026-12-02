# Integration tests (human-run, disposable repo)
- [ ] Existing CLAUDE.md / AGENTS.md and native security settings preserved.
- [ ] OMC Deep Interview produces full spec; Ask uses intended Codex auth.
- [ ] Model IDs and per-role efforts resolve in installed OMX version.
- [ ] Approved spec is unchanged after implementation.
- [ ] Policy hooks reject a harmless attempted edit to a protected dummy file, including child agents; no security control is bypassed.
- [ ] RTK/Headroom do not interfere with policy enforcement or protected context.
- [ ] Cold readers receive only spec, no prior transcripts/shared memory.
- [ ] Invalid manifest causes verification to fail; separately test trusted approval isolation if implemented.
- [ ] Detached OMX continues after Claude exits normally.
- [ ] QA exit 0/1/2 handled distinctly; missing evidence blocks completion regardless of aggregate score.
- [ ] No unintended API charges; check provider usage and model routing.
- [ ] Repeat after upgrades; record versions and test results.

## v2
- [ ] Global/project install preview; repeat apply with no duplication; inspect existing settings preservation.
- [ ] Human signs manifest; invalid signature, changed spec, changed original, different project all fail closed.
- [ ] auto_launch=false blocks launch; missing dependencies stop; duplicate launch receipt stops.
- [ ] Verify initial prompt actually reaches OMX, no unsafe flags, worker policies unchanged, no Claude polling.
- [ ] Confirm Claude exits or hits limit while OMX continues; verify actual tmux state.
- [ ] Check RTK exclusions, raw failures, policy hook behavior with final executed commands.
- [ ] Verify Headroom disabled for Cold Read and QA; no shared-memory or proxy contamination.
- [ ] Confirm Ponytail does not remove mandatory functionality; Grilling does not execute on summary agreement.

## v3
- [ ] Existing proxy port, auth, provider, hooks verified before and after init.
- [ ] Critical requests are uncompressed; memory injection absent; no model rewriting.
- [ ] OMX leader High and workers Medium/Low actually observed; reviewer 6.1 High verified.
- [ ] No duplicate proxy wrappers; no silent alternate routes.
