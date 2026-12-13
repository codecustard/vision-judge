#!/bin/bash
# Re-sample and re-render the frames the gate rejected for one game, then merge their log lines. Usage: redo.sh <game> <attempt>
set -eu
G=$1; A=$2
python3 -c "
import json; g=json.load(open('data/gate.json'))['frames']
ids=[i for i,f in g.items() if f and i.startswith('$G-')]
open('/tmp/redo_$G.txt','w').write('\n'.join(ids)); print(len(ids),'to redo')"
[ -s /tmp/redo_$G.txt ] || exit 0
python3 scripts/regen.py --game $G --ids /tmp/redo_$G.txt --attempt $A
python3 -c "
import json; ids=set(open('/tmp/redo_$G.txt').read().split())
J=[l for l in open('data/jobs/$G.jobs.jsonl') if json.loads(l)['id'] in ids]
open('/tmp/redo_$G.jobs.jsonl','w').write(''.join(J))"
rm -f /tmp/redo_$G.log.jsonl
if [ $G = pixel-hop ]; then python3 rigs/pixelhop_rig.py --base http://127.0.0.1:8899 --jobs /tmp/redo_$G.jobs.jsonl --log /tmp/redo_$G.log.jsonl
else scripts/render_v2.sh $G /tmp/redo_$G.jobs.jsonl /tmp/redo_$G.log.jsonl; fi
python3 -c "
import json
new={json.loads(l)['id']:l for l in open('/tmp/redo_$G.log.jsonl')}
old=[l for l in open('data/logs/$G.log.jsonl')]
out=[new.get(json.loads(l)['id'], l) for l in old]
open('data/logs/$G.log.jsonl','w').write(''.join(x if x.endswith('\n') else x+'\n' for x in out)); print('merged',len(new))"
