"""Offline validation of the Markdown Wiki entry points. Never import linked content."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def pages(root, names):
    """Check the kit's inline Markdown file links, including scope and existence."""
    count = 0
    indexed = set()
    for name in names:
        page = root / 'wiki' / name
        if page.resolve() != page or not page.is_file():
            raise ValueError(f'Missing or aliased Wiki page: {name}')
        body = page.read_text(encoding='utf-8')
        if not body.strip():
            raise ValueError(f'Empty Wiki page: {name}')
        for href in re.findall(r'\]\(([^)]+)\)', body):
            url = urlsplit(href)
            if url.scheme in ('https', 'http') or href.startswith('#'):
                continue
            path = Path(unquote(url.path))
            if url.scheme or url.netloc or path.is_absolute():
                raise ValueError(f'Non-relative local link in {name}')
            target = (page.parent / path).resolve()
            if not target.is_relative_to(root) or not target.is_file():
                raise ValueError(f'Broken or out-of-scope link in {name}: {href}')
            if name == 'index.md':
                indexed.add(target)
            count += 1
    for name in names:
        if name != 'index.md' and root / 'wiki' / name not in indexed:
            raise ValueError(f'Page missing from index: {name}')
    return count


def check(projects, root=ROOT):
    counts = [pages(root, ('index.md', 'knowledge-policy.md', 'log.md'))]
    seen = [root]
    for project in projects:
        if any(project.is_relative_to(p) or p.is_relative_to(project) for p in seen):
            raise ValueError('Overlapping Wiki roots')
        seen.append(project)
        local = project / '.agent-env/local.json'
        if local.resolve() != local or not local.is_file():
            raise ValueError('Missing or aliased local configuration')
        data = json.loads(local.read_text(encoding='utf-8'))
        if data.get('global_wiki') != str(root/'wiki') or data.get('environment_root') != str(root):
            raise ValueError('Wrong Global Wiki reference')
        for rel in ('.agent-env/local.json', '.agent-env/runs/probe', 'raw/private/probe'):
            result = subprocess.run(['git', '-C', str(project), 'check-ignore', '-q', '--', rel])
            if result.returncode:
                raise ValueError(f'Not ignored by Git: {rel}')
        counts.append(pages(project, ('index.md', 'architecture.md', 'decisions.md',
                                      'lessons.md', 'log.md')))
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('projects', nargs='*', type=Path)
    args = parser.parse_args()
    try:
        result = check([p.resolve(strict=True) for p in args.projects])
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f'OK: Global + {len(result)-1} Project Wiki(s), {sum(result)} local links')
