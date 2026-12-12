"""Read-only diagnostics and opt-in non-overwriting project bootstrap. No AI."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))


REQUIRED = ('mise', 'git', 'python', 'skills', 'claude', 'codex', 'agy', 'plannotator')
OPTIONAL = ('uv', 'orca', 'paseo', 'rtk', 'headroom')
# Presence only; never print actual key, URL, or token values.
BILLING_ENV = ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'OPENAI_API_KEY',
               'CODEX_API_KEY', 'GEMINI_API_KEY', 'GOOGLE_API_KEY',
               'GOOGLE_APPLICATION_CREDENTIALS', 'CLAUDE_CODE_USE_BEDROCK',
               'CLAUDE_CODE_USE_VERTEX', 'CLAUDE_CODE_USE_FOUNDRY')
ROUTE_ENV = ('ANTHROPIC_BASE_URL', 'OPENAI_BASE_URL', 'OPENAI_API_BASE',
             'CODEX_BASE_URL', 'HEADROOM_URL', 'HTTPS_PROXY', 'HTTP_PROXY',
             'ALL_PROXY', 'https_proxy', 'http_proxy', 'all_proxy')
AXES = {'human', 'macro', 'micro', 'knowledge', 'tools', 'model'}


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def observe_versions(tools):
    # Keep project bootstrap independent of the control plane's Python version.
    from controlplane.harnesses import observe_versions as inspect
    return inspect(tools)


def doctor():
    tools = {name: shutil.which(name) for name in REQUIRED + OPTIONAL}
    print(json.dumps({
        'tools': tools,
        'harness_versions': observe_versions(tools),
        'missing_required_on_this_path': [name for name in REQUIRED if not tools[name]],
        'billing_environment_variable_names_present': [n for n in BILLING_ENV if os.environ.get(n)],
        'route_environment_variable_names_present': [n for n in ROUTE_ENV if os.environ.get(n)],
        'native_config_overrides_present': [n for n in ('CODEX_HOME','CLAUDE_CONFIG_DIR') if os.environ.get(n)],
        'billing_verified': False,
        'notes': ['Inventory only. No CLI launches, network, auth or configuration changes.',
                  'An absent environment variable does not prove subscription billing.',
                  'Keep required organizational proxies/controls. Verify route with native UI.',
                  'GUI-only macro harnesses may be installed without a CLI on PATH.']
    }, ensure_ascii=False, indent=2))
    return 0


def check(root=ROOT):
    import tomllib
    # Only inspect this kit's declared configuration, not private wiki/run content.
    for path in sorted((root/'config').glob('*.json')) + sorted((root/'config/native').glob('*.json')) + [root/'evals/run-record.template.json']:
        read_json(path)
    for path in (root/'mise.toml', root/'config/native/codex.config.fragment.toml',
                 root/'config/native/mise-agent-clis.toml.example'):
        tomllib.loads(path.read_text(encoding='utf-8'))
    policy = read_json(root/'config/policy.json')
    if policy['mode'] != 'subscription-only' or policy['additional_paid_usage'] or policy['automatic_api_fallback']:
        raise ValueError('Initial policy must not allow paid fallback')
    candidates = read_json(root/'config/candidates.json')['candidates']
    ids = [c['id'] for c in candidates]
    if len(ids) != len(set(ids)) or any(c['axis'] not in AXES for c in candidates):
        raise ValueError('Invalid/duplicate candidate ID or axis')
    if any(c['enabled'] and c['status'] not in ('adopted','conditional') for c in candidates):
        raise ValueError('An enabled candidate needs an adoption decision')
    models = read_json(root/'config/models.json')['profiles']
    if len({m['id'] for m in models}) != len(models):
        raise ValueError('Duplicate model profile')
    for m in models:
        if m['harness'] not in ('claude', 'codex', 'agy'):
            raise ValueError('Unknown harness')
        if m['status'] in ('proposed-default', 'default') and not (m['model'] and m['effort']):
            raise ValueError('Default must be explicit')
    jobs = read_json(root/'config/jobs.json')['jobs']
    if len({j['id'] for j in jobs}) != len(jobs):
        raise ValueError('Duplicate job ID')
    for job in jobs:
        path = (root/job['prompt']).resolve()
        if not path.is_relative_to((root/'jobs').resolve()) or not path.is_file():
            raise ValueError('Invalid job prompt path')
    if not (root/'wiki/index.md').is_file():
        raise ValueError('Missing Global Wiki index')
    print(f'OK: {len(candidates)} candidates, {len(models)} model profiles, {len(jobs)} job definitions. Syntax and local consistency only.')
    return 0


def safe_target(project, rel):
    path = project
    for part in rel.parts:
        if part in ('..', '.'):
            raise ValueError('Invalid relative target')
        path = path/part
        if path.is_symlink():
            raise ValueError(f'Refusing symlink target: {path}')
        if path != project/rel and path.exists() and not path.is_dir():
            raise ValueError(f'Non-directory parent: {path}')
    return path


def init_project(project, apply=False, root=ROOT, *, minimal=False):
    # Human chooses an existing project directory. Do not touch an aliased root.
    project = Path(project).expanduser().absolute()
    if not project.is_dir() or project.resolve() != project or project.is_symlink():
        raise ValueError('Choose an existing, canonical, non-symlink project directory')
    if project == Path.home().resolve() or project == project.parent:
        raise ValueError('Refusing home/root as a project')
    if project == root or root in project.parents or project in root.parents:
        raise ValueError('Choose a separate project, not the kit or its parent/child')
    source = root/'templates/project'
    entries = []
    if minimal:
        # Explicit allowlist: future additions to the full kit stay opt-in.
        for name in ('AGENTS.md', 'CLAUDE.md', 'wiki/index.md', 'wiki/architecture.md',
                     'wiki/decisions.md', 'wiki/lessons.md', 'wiki/log.md'):
            rel = Path(name)
            base = root/'templates/minimal' if name in ('AGENTS.md', 'wiki/index.md') else source
            entries.append((rel, safe_target(base, rel).read_bytes()))
    else:
        for p in sorted(source.rglob('*')):
            if p.is_symlink():
                raise ValueError('Unexpected template symlink')
            if p.is_file():
                entries.append((p.relative_to(source), p.read_bytes()))
        entries.append((Path('.agent-env/local.json'), (json.dumps({
            'global_wiki': str(root/'wiki'),
            'environment_root': str(root),
        }, ensure_ascii=False, indent=2)+'\n').encode('utf-8')))
    plan = []
    for rel, data in entries:
        target = safe_target(project, rel)
        if target.exists() and not target.is_file():
            raise ValueError(f'Unexpected non-file: {target}')
        plan.append((rel, data, 'keep-existing' if target.exists() else 'create'))
    rows = []
    for rel, data, action in plan:
        if apply and action == 'create':
            target = safe_target(project, rel)
            target.parent.mkdir(parents=True, exist_ok=True)
            # exclusive creation: never overwrite even if target appeared after the plan
            with target.open('xb') as f:
                f.write(data)
            action = 'created'
        rows.append({'file':str(rel), 'action':action})
    print(json.dumps({'project':str(project),'apply':apply,'files':rows,
        'next':('Existing instructions are preserved. Check their wiki/index.md reference.'
                if minimal else 'Check existing instructions for the AGENT-ENVIRONMENT.md reference.')},ensure_ascii=False,indent=2))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('doctor')
    sub.add_parser('check')
    p = sub.add_parser('init-project')
    p.add_argument('--project', type=Path, required=True)
    p.add_argument('--apply', action='store_true')
    a = parser.parse_args(argv)
    if a.cmd == 'doctor': return doctor()
    if a.cmd == 'check': return check()
    return init_project(a.project, a.apply)


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'STOP: {exc}', file=sys.stderr)
        raise SystemExit(1)
