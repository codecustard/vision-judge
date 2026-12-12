#!/bin/bash
J=$PWD/data/jobs; L=$PWD/data/logs; MP=${MP3D:?path to a local godot-3d-multiplayer-template checkout}
split -l 250 -d $J/mp3d.jobs.jsonl $J/mp3d.part.
( for p in $J/mp3d.part.0?; do
  (cd $MP && xvfb-run -a -s "-screen 0 1280x720x24" godot --rendering-driver opengl3 --rendering-method gl_compatibility --audio-driver Dummy --resolution 960x540 --path . res://vj_rig/rig3d.tscn -- $p $p.log > $p.out 2>&1)
done; cat $J/mp3d.part.0?.log > $L/mp3d.log.jsonl; echo mp3d done ) &
python3 rigs/pixelhop_rig.py --base http://127.0.0.1:8899 --jobs $J/pixel-hop.jobs.jsonl --log $L/pixel-hop.log.jsonl; echo pixel-hop done
wait; echo ALL DONE
