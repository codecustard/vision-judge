#!/usr/bin/env python3
"""Score the frontier judge's answers on its test subset; also score the CLIP probe on the same frames."""
import json, glob, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from baselines import acc, wilson
D = os.path.join(os.path.dirname(__file__), '..')
rows = {r['id']: r for r in map(json.loads, open(f'{D}/data/labels.jsonl'))}
ans = {}
for f in sorted(glob.glob(f'{D}/judge/out/*.jsonl')):
    for l in open(f):
        if l.strip(): a = json.loads(l); ans[a['id']] = a
ids = json.load(open(f'{D}/judge/subset_ids.json'))
missing = [i for i in ids if i not in ans]
def rep(pred):
    yp = [rows[i]['place'] for i in ids]; yv = [rows[i]['visitors'] for i in ids]
    pp = [pred[i]['place'] for i in ids]; pv = [pred[i]['visitors'] for i in ids]
    k = sum(a == b and c == d for a, b, c, d in zip(yp, pp, yv, pv))
    out = {'place': acc(yp, pp), 'visitors': acc(yv, pv), 'visitors_binary': acc([v == 'ok' for v in yv], [v == 'ok' for v in pv]),
           'both': {'acc': round(k / len(ids), 3), 'k': k, 'n': len(ids), 'ci95': wilson(k, len(ids))}}
    out['by_game'] = {g: {c: acc([rows[i][c] for i in ids if rows[i]['game'] == g], [pred[i][c] for i in ids if rows[i]['game'] == g]) for c in ('place', 'visitors')} for g in ['pixel-hop', 'godot-tiny-mmo', 'mp3d']}
    out['visitors_by_label'] = {c: acc([c for i in ids if rows[i]['visitors'] == c], [pred[i]['visitors'] for i in ids if rows[i]['visitors'] == c]) for c in ['ok', 'missing', 'misplaced']}
    out['place_by_fault'] = {str(f): acc([rows[i]['place'] for i in ids if rows[i]['place_fault'] == f], [pred[i]['place'] for i in ids if rows[i]['place_fault'] == f]) for f in [None, 'setting', 'light']}
    return out
res = {'n_answered': len(ids) - len(missing), 'frontier': rep(ans)}
if os.path.exists(f'{D}/data/clip_test_preds.json'):
    cp = json.load(open(f'{D}/data/clip_test_preds.json'))
    res['clip_same_frames'] = rep(cp)
    res['clip_vs_frontier_agree'] = {c: round(sum(cp[i][c] == ans[i][c] for i in ids) / len(ids), 3) for c in ('place', 'visitors')}
json.dump(res, open(f'{D}/data/judge_scores.json', 'w'), indent=1)
print(json.dumps({k: v for k, v in res['frontier'].items()}, indent=0)[:2500])
