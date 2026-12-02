"""Use a human-provisioned evaluation environment; never alter security routing."""
import os, pathlib, json, tomllib

def environment(home, project):
    home=pathlib.Path(home).resolve(); project=pathlib.Path(project).resolve()
    if home==pathlib.Path(os.environ.get('CODEX_HOME',str(pathlib.Path.home()/'.codex'))).resolve():
        raise ValueError('Use a separately provisioned review home')
    record=json.loads((home/'intent-review-route.json').read_text())
    if any(record.get(k) is not True for k in ('approved_native_route','equivalent_controls_verified','no_shared_memory_verified')):
        raise ValueError('Human route verification missing')
    for f in (home/'config.toml', project/'.codex/config.toml'):
        if not f.exists():
            if f==home/'config.toml': raise ValueError('Review config missing')
            continue
        raw=f.read_text(); cfg=tomllib.loads(raw)
        if cfg.get('model_provider','openai')!='openai' or cfg.get('openai_base_url') or 'headroom' in raw.lower():
            raise ValueError('Review config contains custom route; human review required')
    if any(os.environ.get(k) for k in ('OPENAI_API_KEY','ANTHROPIC_API_KEY','OPENAI_BASE_URL','OPENAI_API_BASE','CODEX_BASE_URL')):
        raise ValueError('Custom billing or routing environment; human review required')
    # No removal of environment, hooks, proxy or security settings.
    return dict(os.environ,CODEX_HOME=str(home))
