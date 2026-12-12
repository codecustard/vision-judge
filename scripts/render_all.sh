#!/bin/bash
# Render every job file in batches (one Godot / Chrome process per batch). Paths are local to this workspace.
set -u
J=$PWD/data/jobs; L=$PWD/data/logs; mkdir -p $L
TM=${TINY_MMO:?path to a local godot-tiny-mmo checkout}; MP=${MP3D:?path to a local godot-3d-multiplayer-template checkout}
split -l 250 -d $J/mp3d.jobs.jsonl $J/mp3d.part. ; split -l 250 -d $J/godot-tiny-mmo.jobs.jsonl $J/godot-tiny-mmo.part.
(
for p in $J/mp3d.part.*; do
  (cd $MP && xvfb-run -a -s "-screen 0 1280x720x24" godot --rendering-driver opengl3 --rendering-method gl_compatibility --audio-driver Dummy --resolution 960x540 --path . res://vj_rig/rig3d.tscn -- $p $p.log > $p.out 2>&1)
done
cat $J/mp3d.part.*.log > $L/mp3d.log.jsonl; echo mp3d done
) &
python3 rigs/pixelhop_rig.py --base http://127.0.0.1:8899 --jobs $J/pixel-hop.jobs.jsonl --log $L/pixel-hop.log.jsonl && echo pixel-hop done
for p in $J/godot-tiny-mmo.part.*; do
  (cd $TM && xvfb-run -a -s "-screen 0 1280x720x24" godot --rendering-driver opengl3 --audio-driver Dummy --path . res://vj_rig/rig.tscn -- $p $p.log > $p.out 2>&1)
done
cat $J/godot-tiny-mmo.part.*.log > $L/godot-tiny-mmo.log.jsonl; echo tiny done
wait
echo ALL DONE
