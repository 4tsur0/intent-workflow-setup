"""Descriptive matched-pair summary; never applies a candidate or declares statistical superiority."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import re
import statistics
import sys

AXES={'human','macro','micro','knowledge','tools','model'}
STATES={'PASS','FAIL','UNVERIFIED'}
METRICS=('elapsed_seconds','human_corrections','human_minutes','input_tokens','output_tokens','reasoning_tokens','maintenance_minutes')


def number_or_none(v):
    return v is None or (type(v) in (int,float) and math.isfinite(v) and v >= 0)


def validate(record):
    if not isinstance(record,dict) or record.get('schema_version') != 1:
        raise ValueError('Unsupported record schema')
    for k in ('experiment_id','case_id','pair_id','base_revision'):
        if not isinstance(record.get(k),str) or not record[k].strip():
            raise ValueError(f'Missing {k}')
    for k in ('input_sha256','acceptance_sha256'):
        if not re.fullmatch(r'[0-9a-f]{64}',str(record.get(k,''))):
            raise ValueError(f'Invalid {k}')
    if record.get('arm') not in ('baseline','candidate') or record.get('changed_axis') not in AXES:
        raise ValueError('Invalid arm or axis')
    env=record.get('environment')
    if not isinstance(env,dict) or set(env)!=AXES or any(not isinstance(v,str) or not v.strip() for v in env.values()):
        raise ValueError('Specify all six effective environment axes')
    criteria=record.get('criteria')
    if not isinstance(criteria,dict) or not criteria or any(not isinstance(k,str) or not k.strip() or not isinstance(v,dict) or v.get('status') not in STATES or not isinstance(v.get('evidence'),str) or not v['evidence'].strip() for k,v in criteria.items()):
        raise ValueError('Each criterion requires a status and evidence or a missing-evidence explanation')
    for k in ('billing_verified','extra_charge','controls_preserved'):
        if k not in record or (record[k] is not None and type(record[k]) is not bool):
            raise ValueError(f'Invalid {k}; use true, false or null')
    reg=record.get('regressions')
    if reg is not None and (type(reg) is not int or reg<0):
        raise ValueError('Invalid regressions')
    metrics=record.get('metrics',{})
    if not isinstance(metrics,dict) or any(k not in METRICS or not number_or_none(v) for k,v in metrics.items()):
        raise ValueError('Invalid metrics')
    usage=record.get('usage',{})
    if not isinstance(usage,dict) or not number_or_none(usage.get('delta')):
        raise ValueError('Invalid usage')
    if usage.get('delta') is not None and any(not isinstance(usage.get(k),str) or not usage[k].strip() for k in ('bucket','unit','method')):
        raise ValueError('Usage needs comparable bucket, unit, and method')
    return record


def compatible(b,c):
    keys=('experiment_id','case_id','pair_id','base_revision','input_sha256','acceptance_sha256','changed_axis')
    if any(b[k]!=c[k] for k in keys):
        return False,'initial inputs or axis differ'
    if set(b['criteria'])!=set(c['criteria']):
        return False,'criterion set differs'
    changes={k for k in AXES if b['environment'][k]!=c['environment'][k]}
    if changes!={b['changed_axis']}:
        return False,'exactly the declared axis must differ'
    return True,''


def qualified(r):
    # Even qualified records are only evidence; the tool cannot authenticate observations.
    return (all(v['status']=='PASS' for v in r['criteria'].values()) and r.get('regressions')==0
        and r['billing_verified'] is True and r['extra_charge'] is False and r['controls_preserved'] is True)


def summarize(records):
    groups=defaultdict(dict)
    for r in records:
        validate(r)
        key=tuple(r[k] for k in ('experiment_id','case_id','pair_id'))
        if r['arm'] in groups[key]:
            raise ValueError(f'Duplicate arm in pair {key}')
        groups[key][r['arm']]=r
    valid=defaultdict(list); excluded=[]
    for key,arms in groups.items():
        if set(arms)!={'baseline','candidate'}:
            excluded.append({'pair':list(key),'reason':'missing arm'}); continue
        b,c=arms['baseline'],arms['candidate']
        ok,why=compatible(b,c)
        if not ok:
            excluded.append({'pair':list(key),'reason':why}); continue
        # Don't pool different actual treatments under one experiment ID.
        axis=b['changed_axis']
        group=(key[0],axis,b['environment'][axis],c['environment'][axis])
        valid[group].append((b,c))
    output=[]
    for (exp,axis,b_env,c_env),pairs in sorted(valid.items()):
        metrics={}
        for k in METRICS:
            vals=[]
            for b,c in pairs:
                # Token units differ across model/tokenizers/providers; don't compare them across model/harness change.
                if 'tokens' in k and axis in ('macro','micro','model'): continue
                a,z=b.get('metrics',{}).get(k),c.get('metrics',{}).get(k)
                if a is not None and z is not None: vals.append(z-a)
            if vals: metrics[k]={'pairs':len(vals),'median_candidate_minus_baseline':statistics.median(vals)}
        usage=[]
        for b,c in pairs:
            a,z=b.get('usage',{}),c.get('usage',{})
            if (a.get('delta') is not None and z.get('delta') is not None
                and all(a.get(k)==z.get(k) for k in ('bucket','unit','method'))):
                usage.append((a['bucket'],a['unit'],a['method'],z['delta']-a['delta']))
        usage_groups=defaultdict(list)
        for bucket,unit,method,delta in usage: usage_groups[(bucket,unit,method)].append(delta)
        output.append({'experiment':exp,'axis':axis,'baseline':b_env,'candidate':c_env,
            'matched_pairs':len(pairs),'distinct_cases':len({b['case_id'] for b,c in pairs}),
            'baseline_qualified':sum(qualified(b) for b,c in pairs),'candidate_qualified':sum(qualified(c) for b,c in pairs),
            'baseline_failed_criteria':sum(v['status']=='FAIL' for b,c in pairs for v in b['criteria'].values()),
            'candidate_failed_criteria':sum(v['status']=='FAIL' for b,c in pairs for v in c['criteria'].values()),
            'baseline_unverified_criteria':sum(v['status']=='UNVERIFIED' for b,c in pairs for v in b['criteria'].values()),
            'candidate_unverified_criteria':sum(v['status']=='UNVERIFIED' for b,c in pairs for v in c['criteria'].values()),
            'candidate_lost_qualification':sum(qualified(b) and not qualified(c) for b,c in pairs),
            'candidate_gained_qualification':sum(not qualified(b) and qualified(c) for b,c in pairs),
            'paired_metric_deltas':metrics,
            'usage_deltas':[{'bucket':k[0],'unit':k[1],'method':k[2],'pairs':len(v),'median_candidate_minus_baseline':statistics.median(v)} for k,v in sorted(usage_groups.items())],
            'decision':'human-review-required','pilot_only':len(pairs)<3})
    return {'groups':output,'excluded_pairs':excluded,'note':'Descriptive only. No significance claim or automatic adoption. Review evidence, held-out cases, errors, and security/billing.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('records',nargs='+',type=Path,help='One run JSON per file')
    a=p.parse_args()
    result=summarize([json.loads(path.read_text(encoding='utf-8')) for path in a.records])
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 2 if result['excluded_pairs'] or not result['groups'] else 0


if __name__=='__main__':
    try:
        raise SystemExit(main())
    except (OSError,ValueError,TypeError,KeyError) as e:
        print(f'STOP: {e}',file=sys.stderr); raise SystemExit(1)
