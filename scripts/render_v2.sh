#!/bin/bash
# Render one game's jobs (or a subset file) with rig v2, in batches. Usage: render_v2.sh <game> <jobs.jsonl> <log.jsonl>
set -u
G=$1; J=$2; L=$3; TMP=$(mktemp -d)
split -l 250 -d "$J" $TMP/part.
: > "$L"
for p in $TMP/part.*; do
  case $G in
    mp3d) (cd ${MP3D:?} && xvfb-run -a -s "-screen 0 1280x720x24" godot --rendering-driver opengl3 --rendering-method gl_compatibility --audio-driver Dummy --resolution 960x540 --path . res://vj_rig/rig3d.tscn -- $p $p.log > $p.out 2>&1) ;;
    godot-tiny-mmo) (cd ${TINY_MMO:?} && xvfb-run -a -s "-screen 0 1280x720x24" godot --rendering-driver opengl3 --audio-driver Dummy --path . res://vj_rig/rig.tscn -- $p $p.log > $p.out 2>&1) ;;
    kenney-platformer) (cd ${KENNEY:?} && xvfb-run -a -s "-screen 0 1280x720x24" godot --rendering-driver opengl3 --rendering-method gl_compatibility --audio-driver Dummy --resolution 960x540 --path . res://vj_rig/rig.tscn -- $p $p.log > $p.out 2>&1) ;;
    godot-isometric) (cd ${ISO:?} && xvfb-run -a -s "-screen 0 1280x720x24" godot --rendering-driver opengl3 --audio-driver Dummy --resolution 960x540 --path . res://vj_rig/rig.tscn -- $p $p.log > $p.out 2>&1) ;;
  esac
  cat $p.log >> "$L"
done
echo "$G rendered $(wc -l < "$L")"
