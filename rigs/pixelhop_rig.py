#!/usr/bin/env python3
"""Pixel Hop render rig: the real side view (continuum demo/portals side.html) in headless Chrome.

For each job: go to the place, put our player and the visitors where the job says, optionally turn the lights
down, take the canvas only (the side panel lists visitor positions, so it is never in the frame), and log what
was drawn where (screen fractions computed from the game's own camera rule).

  python3 rigs/pixelhop_rig.py --base http://127.0.0.1:8899 --jobs data/jobs/pixel-hop.jobs.jsonl --log data/logs/pixel-hop.log.jsonl
"""
import argparse, json, os
from playwright.sync_api import sync_playwright

SETUP = r"""
async (job) => {
  const P = window.portal, s = P.session;
  if (s.place !== job.place) { await s.go({ to: job.place }); }
  await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  const place = s.currentPlace;
  const STAGE = { small: 320, medium: 520, large: 800 };
  const W = STAGE[place.size] ?? 520, LW = 320;
  const d = (place.exits ?? []).map((e) => e.dir);
  const axis = d.some((x) => x === 'n' || x === 's') && !d.some((x) => x === 'e' || x === 'w') ? 'y' : 'x';
  const along = (at) => axis === 'y' ? 1 - (at?.y ?? 0.5) : (at?.x ?? 0.5);
  // camera: our player in the middle unless at an edge; for water places, look at the water
  let meX = job.me * W;
  const water = (place.things ?? []).find((t) => t.is === 'water' && t.at);
  if (job.me_screen != null) {
    // put our player at a chosen screen spot: left half -> camera at the level's left edge, right half -> right edge
    meX = job.me_screen < 0.5 || W <= LW ? job.me_screen * LW : W - (1 - job.me_screen) * LW;
  } else if (job.water && water) meX = along(water.at) * W;
  meX = Math.min(Math.max(meX, 40), W - 40); // off the level's edge exits, or the game travels
  const camX = Math.min(Math.max(0, meX - LW / 2), Math.max(0, W - LW));
  P.me.x = meX; P.me.vy = 0;
  s.players.clear();
  const drawn = [];
  for (const v of job.draw) {
    const a = (v.sx * LW + camX) / W;
    if (a < 0 || a > 1) continue;
    const at = axis === 'y' ? { x: 0.5, y: 1 - a } : { x: a, y: 0.5 };
    const pid = `${v.name}-${job.id}@${v.engine}`; // fresh id per frame: the game eases a known player from its last spot
    s.players.set(pid, { id: pid, handle: v.name, engine: v.engine, place: s.place, at,
      look: { shape: 'knight', colors: v.colors } });
    drawn.push({ name: v.name, sx: v.sx, sy: v.sy });
  }
  let ov = document.getElementById('vj-dark');
  if (!ov) { ov = document.createElement('div'); ov.id = 'vj-dark'; document.body.appendChild(ov); }
  const c = document.querySelector('main canvas').getBoundingClientRect();
  Object.assign(ov.style, { position: 'fixed', left: c.left + 'px', top: c.top + 'px', width: c.width + 'px', height: c.height + 'px',
    background: 'rgba(6,8,24,0.72)', pointerEvents: 'none', display: job.overlay ? 'block' : 'none', zIndex: 5 });
  for (let i = 0; i < 4; i++) await new Promise((r) => requestAnimationFrame(r));
  return { drawn, place: s.place, camX, W, axis, me: (P.me.x - camX) / LW };
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', required=True)
    ap.add_argument('--jobs', required=True)
    ap.add_argument('--log', required=True)
    a = ap.parse_args()
    jobs = [json.loads(l) for l in open(a.jobs) if l.strip()]
    os.makedirs(os.path.dirname(a.log), exist_ok=True)
    by_world = {}
    for j in jobs:
        by_world.setdefault((j['world'], j['handle']), []).append(j)
    done = set()
    if os.path.exists(a.log):
        done = {json.loads(l)['id'] for l in open(a.log) if l.strip()}
    with sync_playwright() as pw, open(a.log, 'a') as lf:
        br = pw.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--use-gl=swiftshader'])
        def open_page(world, handle):
            pg = br.new_page(viewport={'width': 1400, 'height': 640})
            pg.goto(f'{a.base}/side.html?world={world}&relay=local&handle={handle}')
            pg.wait_for_function('window.portal && window.portal.fps() > 3', timeout=30000)
            return pg
        for (world, handle), js in by_world.items():
            js = [j for j in js if j['id'] not in done]
            if not js: continue
            pg = open_page(world, handle)
            for j in js:
                j = dict(j)
                for attempt in range(3):
                    try:
                        info = pg.evaluate(SETUP, j)
                        if info['place'] != j['place']: raise RuntimeError('wrong place')
                        break
                    except Exception as e:  # the game travelled (an exit) or the page reloaded: start over
                        print(j['id'], 'retry', e.__class__.__name__, str(e)[:80], flush=True)
                        pg.close(); pg = open_page(world, handle)
                else:
                    continue
                canvas = pg.locator('main canvas')
                box = canvas.bounding_box()
                pg.screenshot(path=j['out'], clip=box)
                lf.write(json.dumps({'id': j['id'], 'drawn': info['drawn'], 'place': info['place'], 'camX': info['camX'], 'W': info['W'], 'me': info['me']}) + '\n')
                lf.flush()
            pg.close()
        br.close()


if __name__ == '__main__':
    main()
