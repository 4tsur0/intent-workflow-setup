#!/usr/bin/env python3
"""Explicit human-run routing setup via upstream CLI; never invoked by an agent."""
import argparse, os, pathlib, subprocess, sys, shutil, datetime

def command(scope, port, target):
    return ['headroom','init'] + (['-g'] if scope == 'global' else []) + ['--port',str(port),target]

def main():
    p=argparse.ArgumentParser(); p.add_argument('--scope',choices=['global','project'],default='global'); p.add_argument('--port',type=int,default=8787); p.add_argument('--target',choices=['codex','claude'],default='codex'); p.add_argument('--project',type=pathlib.Path,default=pathlib.Path.cwd()); p.add_argument('--apply',action='store_true'); a=p.parse_args()
    if not 1<=a.port<=65535: p.error('invalid port')
    root=a.project.resolve(); cmd=command(a.scope,a.port,a.target); print('Command:',cmd)
    if not a.apply:return 0
    if not sys.stdin.isatty():p.error('Run only from human terminal')
    if not shutil.which('headroom'):p.error('Headroom not installed')
    if a.scope=='project' and not root.is_dir():p.error('Project does not exist')
    subprocess.run(['headroom','doctor','--port',str(a.port)],cwd=root,check=True)
    if input('Verify approved existing proxy, billing, and route. Type ROUTE: ')!='ROUTE':return 1
    home=pathlib.Path.home(); ch=pathlib.Path(os.environ.get('CODEX_HOME',str(home/'.codex')))
    paths=([ch/'config.toml',ch/'hooks.json'] if a.target=='codex' else [home/'.claude/settings.json']) if a.scope=='global' else ([root/'.codex/config.toml',root/'.codex/hooks.json'] if a.target=='codex' else [root/'.claude/settings.local.json'])
    suffix='.intent-workflow-'+datetime.datetime.now().strftime('%Y%m%d%H%M%S')+'.bak'
    for f in paths:
        if f.is_symlink():p.error('Symlink config: inspect manually')
        if f.is_file():shutil.copy2(f,f.with_name(f.name+suffix))
    subprocess.run(cmd,cwd=root,check=True)
    print('Review config/hooks diff, verify auth and effective routing; no automatic rollback or restart.')
    return 0
if __name__=='__main__':raise SystemExit(main())
