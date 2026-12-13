#!/usr/bin/env python3
"""Frame-quality gate: every frame must pass before any number is computed. Exit code 1 if any frame fails.

Checks (screen fractions of a 960x540 frame):
  black     frame mean luminance >= 15
  visible   every drawn visitor's figure stands out: grey std >= 8 in a box around it (60x80 px, or sized to a big 2D figure)
  tag       name tag centred over its figure: |dx| <= 0.06 and just above it (2D: within 0.25 of its centre;
            3D: above the head by at most 0.6 of the figure's on-screen height)   (rig v2 logs only)
  void      tiny-mmo: <= 8% of pixels are the empty-map grey (77,77,77); godot-isometric: the map covers >= 95% of the view
  clear     no other figure ("(you)" player from feet to name tag, game NPC) within 0.15 of any spot the note names (the label tolerance)
  inside    drawn visitors within 0.02..0.98 of the frame

  python3 scripts/gate.py [--games mp3d,...] [--out data/gate.json]
"""
import argparse, json, os, sys, collections
import cv2, numpy as np

D = os.path.join(os.path.dirname(__file__), '..', 'data')
W, H = 960, 540


def seg_dist(x, y, sx, feet_y, top_y):
    """distance from (x, y) to the vertical segment x = sx, top_y <= y <= feet_y"""
    cy = min(max(y, top_y), feet_y)
    return ((x - sx) ** 2 + (y - cy) ** 2) ** 0.5


def check(note, job, log, img):
    fails = []
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if g.mean() < 15: fails.append('black')
    vis = [d for d in log['drawn'] if d['name'] != '(you)']
    for d in vis:
        fx, fy = d.get('figure', [d['sx'], d['sy'] - (0.04 if note['game'] == 'pixel-hop' else 0)])
        x, y = int(fx * W), int(fy * H)
        # box around the figure: 60x80 px, or bigger for big 2D figures (feet logged below the figure's centre),
        # so it reaches the figure's outline and not just its flat-coloured middle
        fh = 2 * (d['sy'] - fy) * H if 'figure' in d and 'head' not in d else 0
        bh, bw = int(max(40, 0.6 * fh)), int(max(30, 0.45 * fh))
        box = g[max(0, y - bh):y + bh, max(0, x - bw):x + bw]
        if box.size == 0 or box.std() < 8: fails.append('visible')
        if not (0.02 <= d['sx'] <= 0.98 and 0.02 <= d['sy'] <= 0.98): fails.append('inside')
        if 'tag' in d:
            tx, ty = d['tag']
            if 'head' in d:  # 3D: the tag must sit just above the figure's head (perspective scales the gap)
                hy = d['head'][1]; fig_h = max(0.02, d['sy'] - hy)
                if abs(tx - fx) > 0.06 or not (-0.02 <= hy - ty <= max(0.08, 0.6 * fig_h)): fails.append('tag')
            elif abs(tx - fx) > 0.06 or not (-0.04 < fy - ty <= 0.25): fails.append('tag')
    if note['game'] == 'godot-tiny-mmo':
        void = np.all(img[::4, ::4] == (77, 77, 77), axis=2).mean()
        if void > 0.08: fails.append('void')
    if note['game'] == 'godot-isometric' and log.get('coverage', 0) < 0.95: fails.append('void')
    # other figures, each as a vertical segment from its feet up to its name tag (a near-camera "(you)" is tall:
    # its body and tag can cover a spot even when its feet are far from it)
    others = []
    for d in log['drawn']:
        if d['name'] != '(you)': continue
        top = d.get('tag', d.get('head', d.get('figure', [d['sx'], d['sy']])))
        others.append((d['sx'], d['sy'], min(d['sy'], top[1])))
    if 'me' in log: others.append((log['me'], 0.79, 0.79))
    elif note['game'] == 'pixel-hop':  # v1 logs: recompute where our player stood
        meX = min(max(job['me'] * log['W'], 40), log['W'] - 40)
        others.append(((meX - log['camX']) / 320, 0.79, 0.79))
    others += [(n['sx'], n['sy'], n['sy']) for n in log.get('npcs', [])]
    for v in note['visitors']:
        if any(seg_dist(v['x'], v['y'], a, b, t) < 0.15 for a, b, t in others):
            fails.append('clear'); break
    return sorted(set(fails))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--games', default='pixel-hop,godot-tiny-mmo,mp3d,kenney-platformer,godot-isometric')
    ap.add_argument('--out', default=os.path.join(D, 'gate.json'))
    a = ap.parse_args()
    res, summary = {}, {}
    excluded = json.load(open(os.path.join(D, 'excluded.json'))) if os.path.exists(os.path.join(D, 'excluded.json')) else {}
    for game in a.games.split(','):
        notes = {n['id']: n for n in map(json.loads, open(f'{D}/jobs/{game}.notes.jsonl'))}
        jobs = {j['id']: j for j in map(json.loads, open(f'{D}/jobs/{game}.jobs.jsonl'))}
        logs = {l['id']: l for l in map(json.loads, open(f'{D}/logs/{game}.log.jsonl'))}
        c = collections.Counter(); bad = 0
        tag_logged = any('tag' in d for l in logs.values() for d in l['drawn'])
        npc_logged = any('npcs' in l for l in logs.values())
        for i, n in notes.items():
            if i in excluded: c['excluded'] += 1; continue
            if i not in logs: res[i] = ['no-frame']; c['no-frame'] += 1; bad += 1; continue
            img = cv2.imread(jobs[i]['out'])
            if img is None: res[i] = ['no-frame']; c['no-frame'] += 1; bad += 1; continue
            if img.shape[1] != W: img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
            f = check(n, jobs[i], logs[i], img); res[i] = f
            bad += bool(f); c.update(f)
        summary[game] = {'frames': len(notes) - c.get('excluded', 0), 'excluded': c.pop('excluded', 0), 'rejected': bad, 'by_check': dict(c),
                         'tag_check_logged': tag_logged, 'npc_positions_logged': npc_logged}
        print(game, summary[game], flush=True)
    json.dump({'summary': summary, 'frames': res}, open(a.out, 'w'))
    sys.exit(1 if any(s['rejected'] for s in summary.values()) else 0)


if __name__ == '__main__':
    main()
