"""Public release metadata only. Explicit network opt-in, no credentials or installation."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]


def load_sources(root=ROOT):
    repos = json.loads((root/'config/sources.json').read_text(encoding='utf-8'))['github_repositories']
    if len(set(repos)) != len(repos) or any(not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', r) or '..' in r for r in repos):
        raise ValueError('Invalid repo allowlist')
    return repos


def fetch(repo):
    req = urllib.request.Request(f'https://api.github.com/repos/{repo}/releases/latest', headers={
        'Accept': 'application/vnd.github+json', 'User-Agent': 'agent-environment-local-release-check/0.1',
    })
    with urllib.request.urlopen(req, timeout=12) as response:
        payload = response.read(1_000_001)
    if len(payload) > 1_000_000:
        raise ValueError('Release response too large')
    obj = json.loads(payload)
    result = {k: obj.get(k) for k in ('tag_name','published_at','html_url','id','target_commitish')}
    if not isinstance(result['tag_name'],str) or not result['tag_name']:
        raise ValueError('Release tag unavailable')
    # Do not store release body or any executable instruction.
    return result


def compare(previous, current):
    changed=[]
    for repo, item in current.items():
        old = previous.get(repo)
        if not old or (old.get('tag_name'),old.get('id')) != (item.get('tag_name'),item.get('id')):
            changed.append({'repo':repo,'status':'newly-seen' if not old else 'changed','previous_tag':old.get('tag_name') if old else None,'release':item})
    return changed


def run(root=ROOT, network=False, fetcher=fetch):
    repos = load_sources(root)
    if not network:
        print(json.dumps({'network':False, 'repositories':repos, 'note':'Use --network to query public GitHub API. No AI or installation.'}, indent=2))
        return 0
    state = root/'.state'
    path = state/'releases.json'
    if state.is_symlink() or path.is_symlink():
        raise ValueError('Refusing symlink state')
    previous = json.loads(path.read_text(encoding='utf-8'))['releases'] if path.exists() else {}
    current = {}
    errors = []
    for repo in repos:
        try:
            current[repo] = fetcher(repo)
        except urllib.error.HTTPError as e:
            # 404: repo may have no releases; 403/429: stop rather than hammer API.
            errors.append({'repo':repo,'status':e.code})
            if e.code in (403,429): break
        except (OSError, ValueError, KeyError, TypeError) as e:
            errors.append({'repo':repo,'status':type(e).__name__})
    merged = dict(previous)
    merged.update(current) # never erase previous successful snapshots on partial failure
    state.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=state, delete=False) as f:
        json.dump({'checked_at':datetime.now(timezone.utc).isoformat(),'releases':merged}, f, indent=2)
        temp = Path(f.name)
    temp.replace(path)
    print(json.dumps({'checked':len(current),'total':len(repos),'changes':compare(previous,current),
        'errors':errors,'note':'First observation is not necessarily a new release. Confirm upstream before updating.'},ensure_ascii=False,indent=2))
    return 2 if errors or len(current)!=len(repos) else 0


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--network',action='store_true')
    a=p.parse_args()
    try:
        raise SystemExit(run(network=a.network))
    except (OSError, ValueError, KeyError, TypeError) as e:
        print(f'STOP: {e}',file=sys.stderr); raise SystemExit(1)
