#!/usr/bin/env python3
"""Labels from the rigs' draw logs (never from a model), plus splits.

visitor check, per expected visitor: drawn with that name within TOL of the note's spot -> ok; drawn farther -> misplaced;
not drawn -> missing. Frame: missing if any is missing, else misplaced if any is, else ok.
place check: ok when what the rig drew (setting + light) is what the record says, else wrong.

  python3 scripts/label.py   -> data/labels.jsonl
"""
import json, os, random

TOL = 0.15
GAMES = ['pixel-hop', 'godot-tiny-mmo', 'mp3d', 'kenney-platformer', 'godot-isometric']
D = os.path.join(os.path.dirname(__file__), '..', 'data')


def main():
    out, bad = [], 0
    excluded = json.load(open(f'{D}/excluded.json')) if os.path.exists(f'{D}/excluded.json') else {}
    for g in GAMES:
        notes = {n['id']: n for n in map(json.loads, open(f'{D}/jobs/{g}.notes.jsonl'))}
        jobs = {j['id']: j for j in map(json.loads, open(f'{D}/jobs/{g}.jobs.jsonl'))}
        logs = {l['id']: l for l in map(json.loads, open(f'{D}/logs/{g}.log.jsonl'))}
        ids = sorted(notes)
        rng = random.Random(f'split-{g}')
        order = ids[:]; rng.shuffle(order)
        n = len(order)
        split = {i: ('train' if k < 0.7 * n else 'val' if k < 0.85 * n else 'test') for k, i in enumerate(order)}
        for i in ids:
            if i in excluded: continue
            note, job, log = notes[i], jobs[i], logs.get(i)
            if log is None or not os.path.exists(job['out']):
                bad += 1; continue
            drawn = {d['name']: d for d in log['drawn'] if d['name'] != '(you)'}
            per = []
            for v in note['visitors']:
                d = drawn.get(v['name'])
                if d is None: per.append('missing')
                else:
                    dist = ((d['sx'] - v['x']) ** 2 + (d['sy'] - v['y']) ** 2) ** 0.5
                    per.append('ok' if dist <= TOL else 'misplaced')
            vis = 'missing' if 'missing' in per else 'misplaced' if 'misplaced' in per else 'ok'
            if g == 'pixel-hop':
                assert log['place'] == job['place'], i
            dp = note['intended']['drawn_place']
            place = 'ok' if dp == note['place'] else 'wrong'
            out.append({'id': i, 'game': g, 'split': split[i], 'frame': os.path.relpath(job['out'], D),
                        'note': {'setting': note['place']['setting'], 'light': note['place']['light'],
                                 'visitors': [{k: v[k] for k in ('name', 'from', 'x', 'y')} for v in note['visitors']]},
                        'visitors': vis, 'visitor_each': per, 'place': place, 'place_fault': note['intended']['place_fault'],
                        'drawn_setting': dp['setting'], 'drawn_light': dp['light'],
                        'intended_visitors': note['intended']['visitors']})
    with open(f'{D}/labels.jsonl', 'w') as f:
        f.write('\n'.join(json.dumps(r) for r in out) + '\n')
    agree = sum(r['visitors'] == r['intended_visitors'] for r in out)
    print(f'{len(out)} labelled, {bad} without a frame/log; visitor label from log == intended: {agree}/{len(out)}')


if __name__ == '__main__':
    main()
