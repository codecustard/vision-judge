#!/usr/bin/env python3
"""Re-sample only the render parameters of existing jobs (camera, light level, where our own player stands),
keeping every note, label and split identical. Used to re-render frames the gate rejected.

  python3 scripts/regen.py --game mp3d [--ids data/redo.txt] --attempt 1
"""
import argparse, json, os, random

D = os.path.join(os.path.dirname(__file__), '..', 'data')


def h3d(y):
    # on-screen height of a 3D "(you)" plus its tag, by how close to the camera it stands (measured: ~0.25 at y = 0.93)
    return max(0.08, 0.3 * (y - 0.45) / 0.48)


def far(rng, spots, lo, hi, y=None, ylo=None, yhi=None, gap=0.16, h=0.0):
    """a feet spot whose figure (feet up to h above, tag included) keeps gap from every spot"""
    for _ in range(2000):
        x = rng.uniform(lo, hi); yy = y if y is not None else rng.uniform(ylo, yhi)
        hh = h(yy) if callable(h) else h
        if all(((x - a) ** 2 + (b - min(max(b, yy - hh), yy)) ** 2) ** 0.5 >= gap for a, b in spots):
            return round(x, 3), round(yy, 3)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--game', required=True)
    ap.add_argument('--ids')
    ap.add_argument('--attempt', type=int, default=1)
    a = ap.parse_args()
    jp = f'{D}/jobs/{a.game}.jobs.jsonl'
    jobs = [json.loads(l) for l in open(jp)]
    notes = {n['id']: n for n in map(json.loads, open(f'{D}/jobs/{a.game}.notes.jsonl'))}
    only = set(open(a.ids).read().split()) if a.ids else None
    out = []
    for j in jobs:
        if only is not None and j['id'] not in only: out.append(j); continue
        n = notes[j['id']]
        rng = random.Random(f"{j['id']}-render-{a.attempt}")
        spots = [(v['x'], v['y']) for v in n['visitors']] + [(d['sx'], d['sy']) for d in j['draw'] if d['name'] != '(you)']
        if a.game == 'godot-tiny-mmo':
            dark = n['intended']['drawn_place']['light'] == 'dark'
            j['tint'] = [round(rng.uniform(0.40, 0.48), 3), round(rng.uniform(0.42, 0.50), 3), round(rng.uniform(0.60, 0.70), 3)] if dark else [round(rng.uniform(0.92, 1), 3)] * 3
            j['cam'] = [round(rng.random(), 4), 0]
            j['zoom'] = round(rng.uniform(2.2, 3.0), 2)
            me = far(rng, spots, 0.1, 0.9, ylo=0.25, yhi=0.85, gap=0.17, h=0.12)
            for d in j['draw']:
                if d['name'] == '(you)': d['sx'], d['sy'] = me
            j['clear'] = [list(s) for s in spots]
            if a.attempt >= 3:  # a map too small to fill the view: another map of the same setting
                import sys; sys.path.insert(0, os.path.dirname(__file__)); from gen import TM_MAPS
                j['map'] = 'res://source/common/gameplay/maps/maps/' + rng.choice(TM_MAPS[n['intended']['drawn_place']['setting']])
        elif a.game == 'kenney-platformer':
            j['sun'] = rng.randrange(360)
            j['cx'], j['cz'] = round(rng.uniform(-20, 20), 2), round(rng.uniform(-20, 20), 2)
            j['yaw'] = rng.randrange(360)
            j['dist'] = round(rng.uniform(6.5, 9), 2)
            j['height'] = round(rng.uniform(3.0, 4.2), 2)
            me = far(rng, spots, 0.12, 0.88, ylo=0.55, yhi=0.93, gap=0.17, h=h3d) or far(rng, spots, 0.05, 0.95, ylo=0.5, yhi=0.93, gap=0.155, h=h3d)
            for d in j['draw']:
                if d['name'] == '(you)' and me: d['sx'], d['sy'] = me
        elif a.game == 'godot-isometric':
            j['cam'] = [round(rng.random(), 4), 0]
            j['zoom'] = round(rng.uniform(0.85, 1.1), 2)
            me = far(rng, spots, 0.1, 0.9, ylo=0.4, yhi=0.9, gap=0.17, h=0.33)
            for d in j['draw']:
                if d['name'] == '(you)': d['sx'], d['sy'] = me
        elif a.game == 'mp3d':
            j['sun'] = rng.randrange(360)
            j['cx'], j['cz'] = round(rng.uniform(-25, 25), 2), round(rng.uniform(-25, 25), 2)
            j['yaw'] = rng.randrange(360)
            j['dist'] = round(rng.uniform(7, 10), 2)
            j['height'] = round(rng.uniform(3.0, 4.5), 2)
            me = far(rng, spots, 0.12, 0.88, ylo=0.55, yhi=0.93, gap=0.17, h=h3d) or far(rng, spots, 0.05, 0.95, ylo=0.5, yhi=0.93, gap=0.155, h=h3d)
            for d in j['draw']:
                if d['name'] == '(you)' and me: d['sx'], d['sy'] = me
        else:  # pixel-hop: our player stands at a chosen screen spot, away from every visitor spot
            me = far(rng, spots, 0.1, 0.9, y=0.79, gap=0.17) or far(rng, spots, 0.04, 0.96, y=0.79, gap=0.155)
            j['me_screen'] = me[0] if me else 0.5
        out.append(j)
    with open(jp, 'w') as f:
        f.write('\n'.join(json.dumps(j) for j in out) + '\n')
    print(a.game, 'resampled', len(only) if only is not None else len(out))


if __name__ == '__main__':
    main()
