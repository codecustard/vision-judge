#!/usr/bin/env python3
"""Baselines: majority, color histogram + logistic regression, CLIP linear probe. Writes data/baselines.json.

Place check: predict what is drawn (setting, light) from the whole frame, then compare with the note.
Visitor check: per expected visitor, is a figure on its spot (crop probe)? All yes -> ok. Otherwise missing vs
misplaced from the whole frame plus how many visitors were expected (a figure was moved, or one is gone).
Splits: in-game test (70/15/15 per game) and leave-one-game-out (train on two games, test on the third).
"""
import json, math, os
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

D = os.path.join(os.path.dirname(__file__), '..', 'data')
GAMES = ['pixel-hop', 'godot-tiny-mmo', 'mp3d', 'kenney-platformer', 'godot-isometric']
SETS = ['outdoor', 'indoor', 'underground', 'water']


def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round((c - h) / d, 3), round((c + h) / d, 3))


def acc(y, p):
    k = int(sum(a == b for a, b in zip(y, p))); n = len(y)
    return {'acc': round(k / n, 3) if n else None, 'k': k, 'n': n, 'ci95': wilson(k, n)}


def fit(X, y, Xv, yv):
    best = None
    for C in [0.01, 0.1, 1, 10]:
        m = make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=3000)).fit(X, y)
        s = (m.predict(Xv) == yv).mean() if len(yv) else 0
        if best is None or s > best[0]: best = (s, C, m)
    return best[2]


def run(rows, F, CF, CI, tr, va, te):
    """Train on rows tr (pick C on va), return predictions for te."""
    R = np.array([r['drawn_setting'] for r in rows]); L = np.array([r['drawn_light'] for r in rows])
    ms = fit(F[tr], R[tr], F[va], R[va]); ml = fit(F[tr], L[tr], F[va], L[va])
    ps, pl = ms.predict(F[te]), ml.predict(F[te])
    place = ['ok' if (s == rows[i]['note']['setting'] and l == rows[i]['note']['light']) else 'wrong' for i, s, l in zip(te, ps, pl)]
    # crops: present on its spot?
    frame_of = CI[:, 0]
    present = np.array([rows[i]['visitor_each'][k] == 'ok' for i, k in CI])
    ctr, cva = np.isin(frame_of, tr), np.isin(frame_of, va)
    mc = fit(CF[ctr], present[ctr], CF[cva], present[cva])
    pc = mc.predict(CF)
    # missing vs misplaced, on frames that are not ok
    kk = np.array([len(r['note']['visitors']) for r in rows])
    X2 = np.hstack([F, np.eye(4)[kk]])
    V = np.array([r['visitors'] for r in rows])
    bad_tr = [i for i in tr if V[i] != 'ok']; bad_va = [i for i in va if V[i] != 'ok']
    m2 = fit(X2[bad_tr], V[bad_tr], X2[bad_va], V[bad_va])
    vis = []
    for i in te:
        allp = all(pc[frame_of == i])
        vis.append('ok' if allp else m2.predict(X2[i:i + 1])[0])
    return place, vis, list(ps), list(pl)


def score(rows, te, place, vis):
    yp = [rows[i]['place'] for i in te]; yv = [rows[i]['visitors'] for i in te]
    both = [a == b and c == d for a, b, c, d in zip(yp, place, yv, vis)]
    k = sum(both)
    return {'place': acc(yp, place), 'visitors': acc(yv, vis),
            'visitors_binary': acc([v == 'ok' for v in yv], [v == 'ok' for v in vis]),
            'both': {'acc': round(k / len(te), 3), 'k': k, 'n': len(te), 'ci95': wilson(k, len(te))},
            'by_game': {g: {'place': acc([rows[i]['place'] for i in te if rows[i]['game'] == g], [p for i, p in zip(te, place) if rows[i]['game'] == g]),
                            'visitors': acc([rows[i]['visitors'] for i in te if rows[i]['game'] == g], [p for i, p in zip(te, vis) if rows[i]['game'] == g])}
                        for g in GAMES if any(rows[i]['game'] == g for i in te)},
            'visitors_by_label': {c: acc([rows[i]['visitors'] for i in te if rows[i]['visitors'] == c], [p for i, p in zip(te, vis) if rows[i]['visitors'] == c]) for c in ['ok', 'missing', 'misplaced']},
            'place_by_fault': {f or 'none': acc([rows[i]['place'] for i in te if rows[i]['place_fault'] == f], [p for i, p in zip(te, place) if rows[i]['place_fault'] == f]) for f in [None, 'setting', 'light']}}


def main():
    rows = [json.loads(l) for l in open(f'{D}/labels.jsonl')]
    z = np.load(f'{D}/features.npz')
    assert list(z['ids']) == [r['id'] for r in rows]
    feats = {'histogram': (z['GH'], z['CH']), 'clip': (z['G'], z['C'])}
    CI = z['CI']
    idx = lambda f: [i for i, r in enumerate(rows) if f(r)]
    folds = {'in-game test': (idx(lambda r: r['split'] == 'train'), idx(lambda r: r['split'] == 'val'), idx(lambda r: r['split'] == 'test'))}
    for g in GAMES:
        folds[f'held-out {g}'] = (idx(lambda r: r['game'] != g and r['split'] == 'train'), idx(lambda r: r['game'] != g and r['split'] == 'val'), idx(lambda r: r['game'] == g))
    res = {}
    for fold, (tr, va, te) in folds.items():
        yp = [rows[i]['place'] for i in te]; yv = [rows[i]['visitors'] for i in te]
        maj_p = max(set(yp), key=yp.count); maj_v = max(set(yv), key=yv.count)
        res[fold] = {'majority': score(rows, te, [maj_p] * len(te), [maj_v] * len(te))}
        for name, (F, CF) in feats.items():
            place, vis, ps, pl = run(rows, F, CF, CI, tr, va, te)
            res[fold][name] = score(rows, te, place, vis)
            res[fold][name]['drawn_setting'] = acc([rows[i]['drawn_setting'] for i in te], ps)
            res[fold][name]['drawn_light'] = acc([rows[i]['drawn_light'] for i in te], pl)
            if fold == 'in-game test' and name == 'clip':
                json.dump({rows[i]['id']: {'place': p, 'visitors': v} for i, p, v in zip(te, place, vis)}, open(f'{D}/clip_test_preds.json', 'w'))
        print(fold, {k: (v['place']['acc'], v['visitors']['acc'], v['both']['acc']) for k, v in res[fold].items()}, flush=True)
    res['clip_sec_per_image_here'] = float(z['sec_per_img'])
    json.dump(res, open(f'{D}/baselines.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
