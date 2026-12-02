#!/usr/bin/env python3
"""Human-run, idempotent append-only instruction installer; no package install."""
import argparse, pathlib, shutil, os, tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
START='<!-- intent-workflow:begin -->'; END='<!-- intent-workflow:end -->'
def merge(old, body):
    if START in old or END in old:
        if old.count(START)!=1 or old.count(END)!=1 or old.index(START)>old.index(END): raise ValueError('Invalid existing markers; inspect manually')
        a,b=old.index(START),old.index(END)+len(END)
        return old[:a]+START+'\n'+body.strip()+'\n'+END+old[b:]
    return old.rstrip()+'\n\n'+START+'\n'+body.strip()+'\n'+END+'\n'
def atomic(path, content):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink(): raise ValueError(f'Refusing symlink: {path}')
    if path.exists():
        backup=path.with_name(path.name+'.intent-workflow.bak')
        if not backup.exists(): shutil.copy2(path,backup)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
        f.write(content); tmp=pathlib.Path(f.name)
    if path.exists(): shutil.copymode(path,tmp)
    os.replace(tmp,path)
def main():
    a=argparse.ArgumentParser(); a.add_argument('--apply',action='store_true'); a.add_argument('--skill',action='store_true'); a.add_argument('--home',type=pathlib.Path,default=pathlib.Path.home()); x=a.parse_args()
    targets=[(x.home/'.claude/CLAUDE.md',ROOT/'config/CLAUDE.md'),(pathlib.Path(os.environ.get('CODEX_HOME',str(x.home/'.codex')))/'AGENTS.md',ROOT/'config/AGENTS.md')]
    for dst,src in targets:
        old=dst.read_text(encoding='utf-8') if dst.exists() else ''
        new=merge(old,src.read_text(encoding='utf-8'))
        print(('APPLY' if x.apply else 'PREVIEW'),dst, 'unchanged' if new==old else 'update')
        if x.apply and new!=old: atomic(dst,new)
    if x.skill:
        dst=x.home/'.claude/skills/unified-workflow/SKILL.md'; src=ROOT/'skills/unified-workflow/SKILL.md'; print('Skill:',dst)
        if x.apply:
            if dst.exists() and dst.read_bytes()!=src.read_bytes(): raise SystemExit('Existing different skill; merge manually')
            if not dst.exists(): atomic(dst,src.read_text(encoding='utf-8'))
    if x.skill:
        for name in ('handoff.py','qa.py','review.py','review_route.py'):
            dst=x.home/'.config/intent-workflow/scripts'/name; src=ROOT/'scripts'/name
            print('Helper:',dst)
            if x.apply:
                if dst.exists() and dst.read_bytes()!=src.read_bytes(): raise SystemExit('Existing different helper; inspect and update manually')
                if not dst.exists(): atomic(dst,src.read_text(encoding='utf-8'))
    if x.skill:
        for name in ('config/review-policy.json', 'templates/reviews/intent.md', 'templates/reviews/spec.md', 'templates/reviews/adversarial.md', 'templates/reviews/behavior.md'):
            dst=x.home/'.config/intent-workflow'/name; src=ROOT/name
            print('Review resource:',dst)
            if x.apply:
                if dst.exists() and dst.read_bytes()!=src.read_bytes(): raise SystemExit('Existing different review resource; inspect and update manually')
                if not dst.exists(): atomic(dst,src.read_text(encoding='utf-8'))
if __name__=='__main__': main()
