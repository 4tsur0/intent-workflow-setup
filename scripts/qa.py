#!/usr/bin/env python3
"""Manual QA runner. Does not start repair or declare overall completion."""
import argparse, pathlib, subprocess, os, sys
from review_route import environment

def main():
    a=argparse.ArgumentParser(); a.add_argument('evidence',type=pathlib.Path); a.add_argument('reference',type=pathlib.Path); a.add_argument('--direct-home',type=pathlib.Path,required=True); x=a.parse_args()
    if not x.evidence.is_file() or not x.reference.is_file(): return 1
    if os.environ.get('OPENAI_API_KEY') or os.environ.get('ANTHROPIC_API_KEY'):
        print('API key present; verify billing and remove from this session if using subscription auth.',file=sys.stderr); return 1
    try: env=environment(x.direct_home,pathlib.Path.cwd())
    except (ValueError,OSError) as e: print('STOP:',e,file=sys.stderr); return 1
    env['OUROBOROS_LLM_BACKEND']='codex'
    r=subprocess.run(['ouroboros','qa',str(x.evidence.resolve()),'--reference',str(x.reference.resolve()),'--artifact-type','custom','--pass-threshold','0.90','--quality-bar','Check every mandatory acceptance criterion, original intent, constraints and non-goals using actual evidence. Missing evidence must not pass.'],env=env)
    print({0:'QA pass only; independently verify every mandatory criterion.',1:'QA error; stop.',2:'QA non-pass; repair or request reapproval.'}.get(r.returncode,'Unexpected exit; stop.'))
    return r.returncode
if __name__=='__main__': raise SystemExit(main())
