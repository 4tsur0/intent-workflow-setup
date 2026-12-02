#!/usr/bin/env python3
"""Human-only local snapshot manifest helper. Integrity check, NOT authorization."""
import argparse, hashlib, json, pathlib, sys
FILES=('spec.md','original-request.md')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def manifest(root): return {'schema':1,'files':{n:digest(root/n) for n in FILES}}
def main():
    a=argparse.ArgumentParser(); a.add_argument('action',choices=['record','verify']); a.add_argument('snapshot',type=pathlib.Path); a.add_argument('manifest',type=pathlib.Path); x=a.parse_args()
    try:
        m=manifest(x.snapshot)
        if x.action=='record':
            if not sys.stdin.isatty(): raise ValueError('Human terminal required; this alone is not a security boundary')
            print(json.dumps(m,indent=2)); print((x.snapshot/'spec.md').read_text(encoding='utf-8'))
            if input('Type APPROVE after checking both files: ')!='APPROVE': raise ValueError('Not approved')
            if manifest(x.snapshot)!=m: raise ValueError('Snapshot changed during approval')
            with x.manifest.open('x',encoding='utf-8') as f: json.dump(m,f,indent=2)
        elif json.loads(x.manifest.read_text(encoding='utf-8'))!=m: raise ValueError('Manifest mismatch')
        print('Integrity check passed (not proof of human authorization)')
    except (OSError,ValueError) as e: print(e,file=sys.stderr); return 1
    return 0
if __name__=='__main__': raise SystemExit(main())
