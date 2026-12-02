#!/usr/bin/env python3
"""Human-signed handoff. Not a sandbox; never bypass native permissions."""
import argparse, hashlib, json, os, pathlib, shutil, subprocess, sys
FILES=('spec.md','original-request.md','criteria.json')
HOME=pathlib.Path.home()/'.config/intent-workflow'
def snapshot(root):
    folder=root/'.workflow/approved'
    if folder.resolve()!=folder or any((folder/n).is_symlink() for n in FILES):
        raise ValueError('Symlink in approved snapshot')
    return {'version':1,'project':str(root),'workflow_config_sha256':hashlib.sha256((root/'.workflow/config.json').read_bytes()).hexdigest(),'files':{n:hashlib.sha256((folder/n).read_bytes()).hexdigest() for n in FILES}}
def settings(root):
    return json.loads((root/'.workflow/config.json').read_text())
def check(root,key):
    f=root/'.workflow/approval.json'; sig=root/'.workflow/approval.json.minisig'
    if not key.is_file(): raise ValueError('Trusted public key missing')
    subprocess.run(['minisign','-Vm',str(f),'-x',str(sig),'-p',str(key)],check=True)
    if json.loads(f.read_text())!=snapshot(root): raise ValueError('Approved files changed; reapproval required')
def command(root,cfg):
    if cfg.get('leader_effort') not in ('low','medium','high','xhigh'): raise ValueError('Invalid effort')
    model=cfg.get('leader_model')
    if not isinstance(model,str) or not model or not all(c.isalnum() or c in '.-_' for c in model): raise ValueError('Invalid model')
    prompt='$ultragoal Execute the approved specification in .workflow/approved/spec.md and original-request.md in that directory. Do not re-interview or modify approved requirements. Use strict final review gates if supported, Team for independent work, UltraQA for repair; use Ponytail only for simplification. Follow project AGENTS.md and .workflow/config.json. Verify each mandatory criterion with actual evidence. Run the approved review tier using review.py and configured independent QA before final completion; stop on security denial or specification conflict. Do not bypass native restrictions.'
    return ['omx','-m',model,'-c','model_reasoning_effort="'+cfg['leader_effort']+'"',prompt]
def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','verify','launch']);p.add_argument('--project',type=pathlib.Path,default=pathlib.Path.cwd()); a=p.parse_args(); root=a.project.resolve(); f=root/'.workflow/approval.json'; key=HOME/'approval.pub'
    try:
        if a.action=='prepare':
            if not sys.stdin.isatty(): raise ValueError('Prepare from human terminal')
            for n in FILES: print('\n--- '+n+' ---\n'+(root/'.workflow/approved'/n).read_text())
            if input('Create unsigned manifest? Type PREPARE: ')!='PREPARE': raise ValueError('Cancelled')
            with f.open('x',encoding='utf-8') as h: json.dump(snapshot(root),h,indent=2)
            print('Sign this manifest using the separate human-controlled key; see README.')
            return 0
        check(root,key)
        if a.action=='verify': print('Signature and snapshot match'); return 0
        cfg=settings(root)
        if cfg.get('review_tier') not in ('small','standard','complex'): raise ValueError('Invalid review tier')
        if cfg.get('auto_launch') is not True: raise ValueError('Automatic launch not enabled by project owner')
        for executable in ('omx','tmux'):
            if not shutil.which(executable): raise ValueError(executable+' not found')
        cmd=command(root,cfg)
        # Do not relax permissions or change auth, proxy, sandbox, or CODEX_HOME.
        env=dict(os.environ,OMX_LAUNCH_POLICY='detached-tmux',OMX_AUTO_UPDATE='0')
        lock=root/'.workflow/launch.receipt.json'
        with lock.open('x',encoding='utf-8') as h: json.dump({'state':'launch-requested','approval_sha256':hashlib.sha256(f.read_bytes()).hexdigest()},h)
        check(root,key)
        result=subprocess.run(cmd,cwd=root,env=env,check=False)
        print('OMX launch command exited:',result.returncode,'; verify tmux session and actual execution. Receipt prevents duplicate launch. No automatic retry.')
        return result.returncode
    except (OSError,ValueError,subprocess.SubprocessError) as e: print('STOP:',e,file=sys.stderr);return 1
if __name__=='__main__': raise SystemExit(main())
