#!/usr/bin/env python3
"""Make render jobs + intended labels for the three games.

Each sample = one frame + one note (what the world record says the place is, and which visitors should be
visible, roughly where). Labels are known before rendering because we decide what is drawn; the rigs log what
they actually drew, and label.py recomputes the labels from those logs.

  python3 scripts/gen.py --n 1000 --seed 7 --out data/jobs
"""
import argparse, json, os, random

TM_MAPS = {
    'outdoor': ['overworld.tscn', 'hub.tscn', 'forest/forest.tscn', 'woodland/woodland.tscn'],
    'indoor': ['spar_house/inside_map.tscn', 'smith_house/inside_map.tscn', 'trade_house/inside_map.tscn',
               'guild_house/inside_map.tscn', 'guild_outpost_base/inside_map.tscn', 'guild_house/jail_room.tscn'],
    'underground': ['dungeon/dungeon.tscn', 'fungus_cave/fungus_cave.tscn'],
}
TM_LOOKS = ['bandit_fighter', 'bandit_scout', 'goblin', 'knight', 'orc', 'orc_rogue', 'orc_shaman', 'rat_base',
            'rat_mage', 'rogue', 'royal_archer', 'royal_priest', 'royal_soldier', 'scholar_cataloguer', 'skeleton',
            'skeleton_mage', 'wizard', 'fungus_immature', 'stone_golem']
HANDLES = ['pip', 'mika', 'bo', 'lu', 'kai', 'nori', 'sumi', 'tala', 'juno', 'rhea', 'ozzy', 'fenn', 'ivy', 'moss',
           'dax', 'wren', 'tobi', 'lark', 'zed', 'yuki', 'remy', 'nell', 'bix', 'sol']
GAMES = ['pixel-hop', 'godot-tiny-mmo', 'mp3d']
SETTINGS = {'pixel-hop': ['outdoor', 'indoor', 'underground', 'water'], 'godot-tiny-mmo': ['outdoor', 'indoor', 'underground'],
            'mp3d': ['outdoor', 'indoor', 'underground', 'water']}
OTHER_GAME = {'pixel-hop': 'Pixel Hop', 'godot-tiny-mmo': 'tiny-mmo', 'mp3d': '3D template'}
PH_COLORS = [['#4dabf7', '#1c3a5e'], ['#69db7c', '#2b5d34'], ['#ffd43b', '#7a5c00'], ['#b197fc', '#3b2a73'],
             ['#ff922b', '#6b3300'], ['#e64980', '#5c1030'], ['#38d9a9', '#0b4d3c'], ['#ced4da', '#343a40']]
SY = {'pixel-hop': (0.79, 0.79), 'godot-tiny-mmo': (0.25, 0.85), 'mp3d': (0.52, 0.9)}


def light_of(rec):
    return 'dark' if rec['night'] else 'lit'


def norm_setting(s):
    return s if s in ('outdoor', 'indoor', 'underground', 'water') else 'outdoor'


def positions(rng, k, game):
    lo, hi = SY[game]
    for _ in range(200):
        pts = [(round(rng.uniform(0.1, 0.9), 3), round(rng.uniform(lo, hi), 3)) for _ in range(k)]
        if all(abs(a[0] - b[0]) >= 0.14 or abs(a[1] - b[1]) >= 0.14 for i, a in enumerate(pts) for b in pts[i + 1:]):
            return pts
    raise RuntimeError('no layout')


def moved(rng, p, game, others):
    lo, hi = SY[game]
    for _ in range(500):
        q = (round(rng.uniform(0.08, 0.92), 3), round(rng.uniform(lo, hi), 3))
        d = ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5
        if d >= 0.3 and all(abs(q[0] - o[0]) >= 0.1 or abs(q[1] - o[1]) >= 0.1 for o in others):
            return q
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--n', type=int, default=1000)
    ap.add_argument('--seed', type=int, default=7)
    ap.add_argument('--out', default='data/jobs')
    ap.add_argument('--frames', default='data/frames')
    a = ap.parse_args()
    rng = random.Random(a.seed)
    recs = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'data', 'records.json')))
    for r in recs:
        r['setting'] = norm_setting(r['setting'])
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(a.frames, exist_ok=True)
    for game in GAMES:
        jobs, notes = [], []
        sets = SETTINGS[game]
        for i in range(a.n):
            sid = f'{game}-{i:04d}'
            # --- the record (what the place is) ---
            s = sets[i % len(sets)]
            pool = [r for r in recs if r['setting'] == s]
            rec = rng.choice(pool)
            want = {'setting': s, 'light': light_of(rec)}
            # --- place label: ok, or render the wrong setting / the wrong light ---
            place_ok = rng.random() < 0.5
            drawn_place = dict(want)
            place_fault = None
            if not place_ok:
                if rng.random() < 0.6:
                    drawn_place['setting'] = rng.choice([x for x in sets if x != s]); place_fault = 'setting'
                else:
                    drawn_place['light'] = 'lit' if want['light'] == 'dark' else 'dark'; place_fault = 'light'
            # --- visitors ---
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
            other = rng.choice([g for g in GAMES if g != game])
            out = os.path.abspath(os.path.join(a.frames, f'{sid}.png'))
            note = {'id': sid, 'game': game, 'record': {'world': rec['world'], 'place': rec['place'], 'name': rec['name']},
                    'place': want, 'visitors': [{'name': n, 'from': OTHER_GAME[other], 'x': p[0], 'y': p[1]} for n, p in zip(names, pts)],
                    'intended': {'place': 'ok' if place_ok else 'wrong', 'place_fault': place_fault, 'drawn_place': drawn_place, 'visitors': vis_fault}}
            me_handle = rng.choice(['ox', 'emm', 'cc', 'host'])
            if game == 'godot-tiny-mmo':
                tm = lambda x: f'res://source/common/gameplay/characters/sprite_frames/{x}.tres'
                dark = drawn_place['light'] == 'dark'
                tint = [round(rng.uniform(0.14, 0.22), 3), round(rng.uniform(0.16, 0.24), 3), round(rng.uniform(0.3, 0.4), 3)] if dark else [round(rng.uniform(0.92, 1), 3)] * 3
                d = [{**v, 'look': tm(rng.choice(TM_LOOKS)), 'tag': f"{v['name']} · {OTHER_GAME[other]}", 'frame': rng.randrange(4), 'flip': rng.random() < 0.5} for v in draw]
                mx, my = positions(rng, 1, game)[0]
                d.append({'name': '(you)', 'sx': mx, 'sy': my, 'look': tm('royal_knight'), 'tag': f'{me_handle} (you)', 'frame': 0})
                jobs.append({'id': sid, 'map': 'res://source/common/gameplay/maps/maps/' + rng.choice(TM_MAPS[drawn_place['setting']]),
                             'cam': [round(rng.random(), 4), 0], 'zoom': round(rng.uniform(2.0, 3.0), 2), 'tint': tint, 'draw': d, 'out': out})
            elif game == 'mp3d':
                d = [{**v, 'tag': f"{v['name']} · {OTHER_GAME[other]}"} for v in draw]
                d.append({'name': '(you)', 'sx': round(rng.uniform(0.4, 0.6), 3), 'sy': 0.93, 'tag': f'{me_handle} (you)', 'spin': False})
                jobs.append({'id': sid, 'setting': drawn_place['setting'], 'lit': drawn_place['light'] == 'lit', 'sun': rng.randrange(360),
                             'cx': round(rng.uniform(-25, 25), 2), 'cz': round(rng.uniform(-25, 25), 2), 'yaw': rng.randrange(360),
                             'dist': round(rng.uniform(7, 11), 2), 'height': round(rng.uniform(3.5, 5.5), 2), 'draw': d, 'out': out})
            else:
                # Pixel Hop draws the place from a real record; pick one whose stage matches what we want drawn.
                ds, dl = drawn_place['setting'], drawn_place['light']
                cands = [r for r in recs if r['setting'] == ds and light_of(r) == dl]
                overlay = False
                if not cands:  # no record is e.g. a dark cave: draw a lit one with the lights turned down
                    cands = [r for r in recs if r['setting'] == ds and light_of(r) == 'lit']; overlay = dl == 'dark'
                dr = rng.choice(cands)
                jobs.append({'id': sid, 'world': dr['world'], 'place': dr['place'], 'overlay': overlay, 'water': ds == 'water', 'me': round(rng.random(), 3),
                             'draw': [{**v, 'engine': {'pixel-hop': 'pixel-hop', 'godot-tiny-mmo': 'tiny-mmo', 'mp3d': '3D template'}[other],
                                       'colors': rng.choice(PH_COLORS)} for v in draw], 'handle': me_handle, 'out': out})
                note['intended']['drawn_record'] = {'world': dr['world'], 'place': dr['place'], 'overlay': overlay}
            notes.append(note)
        with open(os.path.join(a.out, f'{game}.jobs.jsonl'), 'w') as f:
            f.write('\n'.join(json.dumps(j) for j in jobs) + '\n')
        with open(os.path.join(a.out, f'{game}.notes.jsonl'), 'w') as f:
            f.write('\n'.join(json.dumps(n) for n in notes) + '\n')
        print(game, len(jobs))


if __name__ == '__main__':
    main()
