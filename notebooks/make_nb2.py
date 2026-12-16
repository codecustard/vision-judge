# Builds vlm_colab_folds.ipynb: leave-one-game-out LoRA folds (round 2). Same model, LoRA config and epochs as
# vlm_colab.ipynb; every fold trains on the same number of frames (1,400), drawn evenly from the training games.
import nbformat as nbf
C = []
md = lambda s: C.append(nbf.v4.new_markdown_cell(s))
code = lambda s: C.append(nbf.v4.new_code_cell(s.strip()))

md("""# vision-judge round 2: leave-one-game-out LoRA folds (free Colab GPU)
Runtime → Change runtime type → **T4 GPU**. Set `RUN` below, then Runtime → Run all.

- `RUN = 'A'`: folds pixel-hop, godot-tiny-mmo, mp3d (about 2.2 h)
- `RUN = 'B'`: folds kenney-platformer, godot-isometric, then one LoRA on all five games scored on every game's test split (about 2.3 h)
- `RUN = 'ISO'`: the godot-isometric fold only (about 45 min); `RUN = 'K'`: kenney-platformer fold, then the all-games run

Each fold: a fresh LoRA on 1,400 frames from the other games' train split (evenly split), scored on 300 frames of the left-out game.
After each fold its predictions are saved and downloaded, so a cut session resumes at the next fold (finished folds are skipped).
Model: **Qwen/Qwen3.5-2B** (Apache 2.0).""")
code("""
RUN = 'ISO'
GAMES = ['pixel-hop', 'godot-tiny-mmo', 'mp3d', 'kenney-platformer', 'godot-isometric']
FOLDS = {'A': ['pixel-hop', 'godot-tiny-mmo', 'mp3d'], 'B': ['kenney-platformer', 'godot-isometric', 'ALL'],
         'ISO': ['godot-isometric'], 'K': ['kenney-platformer', 'ALL']}[RUN]
CONFIG = dict(
    model='Qwen/Qwen3.5-2B',
    train_n=1400,          # per fold, evenly from the training games (same size as round 1)
    heldout_eval_n=300,    # frames of the left-out game (fixed seed)
    epochs=1, lr=1e-4, lora_r=16, lora_alpha=32, grad_accum=8, max_new_tokens=24, seed=0,
)
""")
code("""
!pip -q install -U "transformers>=5.0" peft accelerate
import torch, sys, transformers, peft; print(torch.__version__, transformers.__version__, peft.__version__, torch.cuda.get_device_name(0))
""")
code("""
# The private dataset: parts in the owner's Drive, link-shared only while this cell downloads them (no Drive sign-in).
import os, glob, hashlib, subprocess, requests
LINES = open('/content/parts.txt').read().split()  # line 1: sha256 of the zip; then the Drive file ids (session only, never committed)
SHA, PARTS = LINES[0], LINES[1:]
D = '/content'; os.makedirs(f'{D}/out', exist_ok=True)
if not os.path.exists('/content/vjdata/labels.jsonl'):
    with open('/content/vjdata.zip', 'wb') as out:
        for i, fid in enumerate(PARTS):
            r = requests.get('https://drive.usercontent.google.com/download', params={'id': fid, 'export': 'download', 'confirm': 't'}, timeout=120)
            r.raise_for_status(); assert not r.content[:15].lower().startswith(b'<!doctype html'), (i, r.text[:200])
            out.write(r.content)
    h = hashlib.sha256(open('/content/vjdata.zip', 'rb').read()).hexdigest(); print(h)
    assert h == SHA, 'zip checksum mismatch'
    subprocess.run(['unzip', '-q', '-o', '/content/vjdata.zip', '-d', '/content'], check=True)
print('DATA READY')
""")
code("""
import json, random, re, time, math
from PIL import Image
rows = [json.loads(l) for l in open('/content/vjdata/labels.jsonl')]
RUBRIC = '''You judge one game screenshot against a short note.
The note's place: setting is outdoor, indoor, underground (cave, mine, cellar, dungeon) or water (on or at water: open water, a pond or pool in view, standing in water); light is lit or dark (night, or lights out).
The note's visitors: players from other games who should be visible. Each has a name and a spot (x, y): where its feet should be, as fractions of the picture's width and height (0,0 = top left).
A visitor is a character figure with a name tag "name · game" near it. The figure tagged "(you)" is the camera player, not a visitor. Figures without a visitor's name are the game's own characters: ignore them.
visitors: ok = every listed visitor is visible within about 15% of the picture from its spot; missing = at least one is not shown anywhere; misplaced = all are shown but at least one is far from its spot.
place: ok = the picture looks like the setting and light in the note; wrong = it doesn't.
Answer with one JSON object only: {"visitors": "ok|missing|misplaced", "place": "ok|wrong"}'''
def note_text(r):
    n = r['note']
    vs = '; '.join(f"{v['name']} (from {v['from']}) at ({v['x']:.2f}, {v['y']:.2f})" for v in n['visitors'])
    return f"place: setting={n['setting']}, light={n['light']}\\nvisitors: {vs}"
def target(r): return json.dumps({'visitors': r['visitors'], 'place': r['place']})
def fold_data(ho):
    rng = random.Random(f"{CONFIG['seed']}-{ho}")
    tg = [g for g in GAMES if g != ho]
    per = CONFIG['train_n'] // len(tg)
    train = []
    for g in tg:
        train += rng.sample([r for r in rows if r['game'] == g and r['split'] == 'train'], per)
    rng.shuffle(train)
    if ho == 'ALL':
        test = [r for r in rows if r['split'] == 'test']
    else:
        test = rng.sample([r for r in rows if r['game'] == ho], CONFIG['heldout_eval_n'])
    return train, test
for ho in FOLDS:
    tr, te = fold_data(ho); print(ho, len(tr), len(te))
""")
code("""
from transformers import AutoProcessor, AutoModelForMultimodalLM
from peft import LoraConfig, get_peft_model
proc = AutoProcessor.from_pretrained(CONFIG['model'])
base = AutoModelForMultimodalLM.from_pretrained(CONFIG['model'], dtype=torch.float16, device_map='cuda')
proc.tokenizer.padding_side = 'left'
def prompt(r):
    msgs = [{'role': 'user', 'content': [{'type': 'image'}, {'type': 'text', 'text': RUBRIC + '\\n\\nNote:\\n' + note_text(r)}]}]
    try: return proc.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError: return proc.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
def img(r): return Image.open('/content/vjdata/' + r['frame']).convert('RGB')
LAB_V, LAB_P = ('ok', 'missing', 'misplaced'), ('ok', 'wrong')
def parse(t):
    m = re.search(r'\\{.*?\\}', t, re.S); v = p = None
    if m:
        try: d = json.loads(m.group(0)); v, p = d.get('visitors'), d.get('place')
        except Exception: pass
    if v not in LAB_V: v = next((x for x in ('misplaced', 'missing', 'ok') if x in t), 'ok')
    if p not in LAB_P: p = 'wrong' if 'wrong' in t else 'ok'
    return v, p
def w(k, n, z=1.96):
    p = k / n; d = 1 + z*z/n; c = p + z*z/(2*n); h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)); return f'{k/n:.1%} ({(c-h)/d:.1%}–{(c+h)/d:.1%})'
def score(rs, out, tag, sec):
    n = len(rs); kv = sum(o['visitors'] == r['visitors'] for o, r in zip(out, rs)); kp = sum(o['place'] == r['place'] for o, r in zip(out, rs))
    kb = sum(o['visitors'] == r['visitors'] and o['place'] == r['place'] for o, r in zip(out, rs))
    line = f'{tag}: n={n} place {w(kp,n)} visitors {w(kv,n)} both {w(kb,n)}  {sec:.2f}s/frame'
    print(line); open(f'{D}/out/scores.txt', 'a').write(line + '\\n')
@torch.no_grad()
def predict(model, rs, tag, bs=4):
    model.eval(); out, t0 = [], time.time()
    for i in range(0, len(rs), bs):
        b = rs[i:i + bs]
        enc = proc(text=[prompt(r) for r in b], images=[img(r) for r in b], return_tensors='pt', padding=True).to('cuda')
        g = model.generate(**enc, max_new_tokens=CONFIG['max_new_tokens'], do_sample=False)
        for r, s in zip(b, proc.batch_decode(g[:, enc['input_ids'].shape[1]:], skip_special_tokens=True)):
            v, p = parse(s); out.append({'id': r['id'], 'visitors': v, 'place': p, 'raw': s})
    sec = (time.time() - t0) / len(rs)
    with open(f'{D}/out/{tag}.jsonl', 'w') as f: f.write('\\n'.join(json.dumps(o) for o in out) + '\\n')
    score(rs, out, tag, sec); return out
names = sorted({n.split('.')[-1] for n, m in base.named_modules() if isinstance(m, torch.nn.Linear) and 'visual' not in n and 'vision' not in n and 'lm_head' not in n})
TM = r'^(?!.*(visual|vision)).*\\.(' + '|'.join(re.escape(x) for x in names) + r')$'
base.gradient_checkpointing_enable(); base.enable_input_require_grads()
""")
code("""
def run_fold(ho):
    global base
    tag = 'lora_all_test' if ho == 'ALL' else f'lora_heldout_{ho}'
    if os.path.exists(f'{D}/out/{tag}.jsonl'): print('skip', ho, '(done)'); return
    train, test = fold_data(ho)
    torch.manual_seed(CONFIG['seed'])
    model = get_peft_model(base, LoraConfig(r=CONFIG['lora_r'], lora_alpha=CONFIG['lora_alpha'], lora_dropout=0.05, target_modules=TM, task_type='CAUSAL_LM'))
    for p in model.parameters():
        if p.requires_grad: p.data = p.data.float()
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=CONFIG['lr'])
    scaler = torch.amp.GradScaler('cuda')
    proc.tokenizer.padding_side = 'right'
    steps = CONFIG['epochs'] * len(train)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, CONFIG['lr'], total_steps=steps // CONFIG['grad_accum'] + 1, pct_start=0.05)
    model.train(); t0 = time.time(); k = 0; run = 0.0
    for ep in range(CONFIG['epochs']):
        order = train[:]; random.Random(ep).shuffle(order)
        for r in order:
            p = prompt(r); full = p + target(r) + proc.tokenizer.eos_token
            enc = proc(text=[full], images=[img(r)], return_tensors='pt').to('cuda')
            n_prompt = proc(text=[p], images=[img(r)], return_tensors='pt')['input_ids'].shape[1]
            labels = enc['input_ids'].clone(); labels[:, :n_prompt] = -100
            with torch.autocast('cuda', dtype=torch.float16):
                loss = model(**enc, labels=labels).loss / CONFIG['grad_accum']
            scaler.scale(loss).backward(); run += loss.item(); k += 1
            if k % CONFIG['grad_accum'] == 0:
                scaler.unscale_(opt); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(opt); scaler.update(); opt.zero_grad(); sched.step()
            if k % 200 == 0: print(f'[{ho}] {k}/{steps} loss {run/200*CONFIG["grad_accum"]:.4f} {(time.time()-t0)/k:.2f}s/sample', flush=True); run = 0.0
    mins = (time.time() - t0) / 60
    open(f'{D}/out/scores.txt', 'a').write(f'fold {ho}: train {len(train)} samples x {CONFIG["epochs"]} epoch, {mins:.1f} min, config {json.dumps(CONFIG)}\\n')
    proc.tokenizer.padding_side = 'left'
    predict(model, test, tag)
    if ho == 'ALL': model.save_pretrained(f'{D}/out/lora_all')
    base = model.unload()  # drop this fold's LoRA; the base weights are untouched
    del model, opt, scaler; torch.cuda.empty_cache()
    from google.colab import files
    files.download(f'{D}/out/{tag}.jsonl')
for ho in FOLDS:
    run_fold(ho)
print(open(f'{D}/out/scores.txt').read())
""")
code("""
from google.colab import files
import shutil
open(f'{D}/out/run.txt', 'w').write(RUN)
if os.path.exists(f'{D}/out/lora_all'):
    shutil.make_archive('/content/vj-lora-all', 'zip', f'{D}/out/lora_all'); files.download('/content/vj-lora-all.zip')
files.download(f'{D}/out/scores.txt')
for f in sorted(glob.glob(f'{D}/out/*.jsonl')):
    for l in open(f):
        o = json.loads(l); print('PRED', os.path.basename(f)[:-6], o['id'], o['visitors'], o['place'])
print('ALL DONE')
""")
nb = nbf.v4.new_notebook(); nb.cells = C
nb.metadata = {'accelerator': 'GPU', 'colab': {'gpuType': 'T4', 'provenance': []}, 'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}}
nbf.write(nb, __file__.replace('make_nb2.py', 'vlm_colab_folds.ipynb'))
