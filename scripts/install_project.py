#!/usr/bin/env python3
"""Install project overlay without overwriting existing configs."""
import argparse, pathlib
from install_overlays import ROOT, merge, atomic

def main():
 p=argparse.ArgumentParser();p.add_argument('project',type=pathlib.Path);p.add_argument('--apply',action='store_true');a=p.parse_args();root=a.project.resolve()
 if not root.is_dir(): p.error('project directory must exist')
 files={'CLAUDE.md':'CLAUDE.md','AGENTS.md':'AGENTS.md','.gitignore':'gitignore.fragment','.claude/omc.jsonc':'omc.jsonc','.workflow/config.json':'workflow.json'}
 for dst,src in files.items():
  path=root/dst; body=(ROOT/'config/project'/src).read_text(); old=path.read_text() if path.exists() else ''
  if dst=='.gitignore': new=old.rstrip()+'\n'+'\n'.join(x for x in body.splitlines() if x not in old.splitlines())+'\n' if any(x not in old.splitlines() for x in body.splitlines()) else old
  elif dst.endswith('.md'): new=merge(old,body)
  elif path.exists(): print('KEEP existing; manually merge:',path);continue
  else:new=body
  print('APPLY' if a.apply else 'PREVIEW',path)
  if a.apply and new!=old: atomic(path,new)
if __name__=='__main__':main()
