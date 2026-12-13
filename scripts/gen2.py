#!/usr/bin/env python3
"""Round 2: render jobs + intended labels for the two added games. The first three games' jobs are untouched
(gen.py), and each new game has its own random stream, so adding a game never changes another game's frames.

  kenney-platformer   Kenney Starter Kit 3D Platformer (MIT code, CC0 art): all four settings, built from the kit's meshes
  godot-isometric     Godot isometric demo (MIT): a dungeon, so it can only draw underground (lit or dark). Notes still
                      name any setting; a note that says outdoor / indoor / water over the dungeon is a wrong-setting fault.

  python3 scripts/gen2.py --n 1000 --seed 7
"""
import argparse, json, os, random, sys
sys.path.insert(0, os.path.dirname(__file__))
from gen import HANDLES, light_of, norm_setting, positions, moved
import gen
from regen import far

NEW = ['kenney-platformer', 'godot-isometric']
ALL = ['pixel-hop', 'godot-tiny-mmo', 'mp3d'] + NEW
NAME = {'pixel-hop': 'Pixel Hop', 'godot-tiny-mmo': 'tiny-mmo', 'mp3d': '3D template',
        'kenney-platformer': '3D Platformer', 'godot-isometric': 'Isometric'}
SY = {'kenney-platformer': (0.52, 0.88), 'godot-isometric': (0.3, 0.85)}
DRAWABLE = {'kenney-platformer': ['outdoor', 'indoor', 'underground', 'water'], 'godot-isometric': ['underground']}
NOTE_SETTINGS = ['outdoor', 'indoor', 'underground', 'water']
TINTS = [[1, 1, 1], [1, 0.75, 0.75], [0.75, 0.9, 1], [0.8, 1, 0.8], [1, 0.95, 0.6], [0.9, 0.8, 1]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=1000)
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--out', default='data/jobs')
    ap.add_argument('--frames', default='data/frames')
    a = ap.parse_args()
    recs = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'data', 'records.json')))
    for r in recs:
        r['setting'] = norm_setting(r['setting'])
    for game in NEW:
        gen.SY[game] = SY[game]
        rng = random.Random(f'{a.seed}-{game}')
        jobs, notes = [], []
        can = DRAWABLE[game]
        for i in range(a.n):
            sid = f'{game}-{i:04d}'
            place_ok = rng.random() < 0.5
            fault = None if place_ok else ('setting' if rng.random() < 0.6 else 'light')
            if len(can) == 1:  # the note may name a setting the game can't draw: that is the setting fault
                s = can[0] if fault != 'setting' else rng.choice([x for x in NOTE_SETTINGS if x != can[0]])
            else:
                s = can[i % len(can)]
            rec = rng.choice([r for r in recs if r['setting'] == s])
            want = {'setting': s, 'light': light_of(rec)}
            drawn_place = dict(want)
            if fault == 'setting':
                drawn_place['setting'] = rng.choice([x for x in can if x != s])
            elif fault == 'light':
                drawn_place['light'] = 'lit' if want['light'] == 'dark' else 'dark'
            k = rng.choice([1, 2, 2, 3, 3])
            names = rng.sample(HANDLES, k)
            u = rng.random()
            target = rng.randrange(k)
            while True:
                pts = positions(rng, k, game)
                q = moved(rng, pts[target], game, [p for j, p in enumerate(pts) if j != target])
                if q: break
            vis_fault = 'ok' if u < 0.5 else 'missing' if u < 0.75 else 'misplaced'
            draw = [{'name': n, 'sx': p[0], 'sy': p[1]} for n, p in zip(names, pts)]
            if vis_fault == 'missing':
                draw.pop(target)
            elif vis_fault == 'misplaced':
                draw[target] = {'name': names[target], 'sx': q[0], 'sy': q[1]}
            other = rng.choice([g for g in ALL if g != game])
            out = os.path.abspath(os.path.join(a.frames, f'{sid}.png'))
            note = {'id': sid, 'game': game, 'record': {'world': rec['world'], 'place': rec['place'], 'name': rec['name']},
                    'place': want, 'visitors': [{'name': n, 'from': NAME[other], 'x': p[0], 'y': p[1]} for n, p in zip(names, pts)],
                    'intended': {'place': 'ok' if place_ok else 'wrong', 'place_fault': fault, 'drawn_place': drawn_place, 'visitors': vis_fault}}
            me_handle = rng.choice(['ox', 'emm', 'cc', 'host'])
            spots = [(v['x'], v['y']) for v in note['visitors']] + [(d['sx'], d['sy']) for d in draw]
            d = [{**v, 'tag': f"{v['name']} · {NAME[other]}", 'tint': rng.choice(TINTS)} for v in draw]
            lit = drawn_place['light'] == 'lit'
            if game == 'kenney-platformer':
                mx, my = far(rng, spots, 0.12, 0.88, y=0.93, gap=0.14) or (0.5, 0.93)
                d.append({'name': '(you)', 'sx': mx, 'sy': my, 'tag': f'{me_handle} (you)', 'spin': False, 'tint': [1, 1, 1]})
                jobs.append({'id': sid, 'setting': drawn_place['setting'], 'lit': lit, 'sun': rng.randrange(360),
                             'cx': round(rng.uniform(-20, 20), 2), 'cz': round(rng.uniform(-20, 20), 2), 'yaw': rng.randrange(360),
                             'dist': round(rng.uniform(7, 10), 2), 'height': round(rng.uniform(3.0, 4.5), 2), 'draw': d, 'out': out})
            else:
                mx, my = far(rng, spots, 0.1, 0.9, ylo=0.3, yhi=0.85, gap=0.14) or (0.5, 0.5)
                d.append({'name': '(you)', 'sx': mx, 'sy': my, 'tag': f'{me_handle} (you)', 'tint': [1, 1, 1]})
                jobs.append({'id': sid, 'lit': lit, 'cam': [round(rng.random(), 4), 0], 'zoom': round(rng.uniform(0.85, 1.1), 2),
                             'clear': [list(p) for p in spots], 'draw': d, 'out': out})
            notes.append(note)
        with open(os.path.join(a.out, f'{game}.jobs.jsonl'), 'w') as f:
            f.write('\n'.join(json.dumps(j) for j in jobs) + '\n')
        with open(os.path.join(a.out, f'{game}.notes.jsonl'), 'w') as f:
            f.write('\n'.join(json.dumps(n) for n in notes) + '\n')
        print(game, len(jobs))


if __name__ == '__main__':
    main()
