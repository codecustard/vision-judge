# Builds vlm_colab.ipynb (kept as a script so the notebook's code is reviewable in diffs).
import nbformat as nbf
C = []
md = lambda s: C.append(nbf.v4.new_markdown_cell(s))
code = lambda s: C.append(nbf.v4.new_code_cell(s.strip()))

md("""# vision-judge: small VLM, zero-shot then LoRA (free Colab GPU)
Runtime → Change runtime type → **T4 GPU**. Then Runtime → Run all.

Downloads the private dataset (link-shared from the owner's Drive only during the run; never public), writes predictions to
`/content/out/` and prints them at the end. Model: **Qwen/Qwen3.5-2B** (Apache 2.0).""")
code("""
CONFIG = dict(
    model='Qwen/Qwen3.5-2B',
    held_out='godot-tiny-mmo',   # LoRA trains on the other two games; this one is the honest test
    heldout_eval_n=300,          # frames of the held-out game to score (random, fixed seed)
    ingame_eval_n=300,           # frames from the trained games' test split
    epochs=1, lr=1e-4, lora_r=16, lora_alpha=32, grad_accum=8, max_new_tokens=24, seed=0,
)
""")
code("""
!pip -q install -U "transformers>=5.0" peft accelerate
import torch, sys, transformers, peft; print(torch.__version__, transformers.__version__, peft.__version__, torch.cuda.get_device_name(0))
""")
code("""
# The private dataset: 24 parts in the owner's Drive, link-shared only while this cell downloads them (no Drive sign-in).
# The data is not in this repo; to rerun elsewhere, bring your own copy (see the README).
import os, glob, hashlib, subprocess, requests
PARTS = open('/content/parts.txt').read().split()  # the 24 Drive file ids; written in the Colab session only, never committed
D = '/content'; os.makedirs(f'{D}/out', exist_ok=True)
with open('/content/vjdata.zip', 'wb') as out:
    for i, fid in enumerate(PARTS):
        r = requests.get('https://drive.usercontent.google.com/download', params={'id': fid, 'export': 'download', 'confirm': 't'}, timeout=120)
        r.raise_for_status(); assert len(r.content) in (6500000, 1528832), (i, len(r.content), r.text[:200])
        out.write(r.content)
h = hashlib.sha256(open('/content/vjdata.zip', 'rb').read()).hexdigest(); print(h)
assert h == '432f183ccadc2b50fb724a005d94088ca5cc67edcae8aaaf1206388023a2b11e', 'zip checksum mismatch'
subprocess.run(['unzip', '-q', '-o', '/content/vjdata.zip', '-d', '/content'], check=True)
print('DATA READY')
""")
code("""
import json, random, re, time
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
rng = random.Random(CONFIG['seed'])
HO = CONFIG['held_out']
train = [r for r in rows if r['game'] != HO and r['split'] == 'train']
ingame = rng.sample([r for r in rows if r['game'] != HO and r['split'] == 'test'], CONFIG['ingame_eval_n'])
heldout = rng.sample([r for r in rows if r['game'] == HO], CONFIG['heldout_eval_n'])
print(len(train), len(ingame), len(heldout))
""")
code("""
from transformers import AutoProcessor, AutoModelForMultimodalLM
proc = AutoProcessor.from_pretrained(CONFIG['model'])
model = AutoModelForMultimodalLM.from_pretrained(CONFIG['model'], dtype=torch.float16, device_map='cuda')
proc.tokenizer.padding_side = 'left'
def prompt(r, with_answer=False):
    msgs = [{'role': 'user', 'content': [{'type': 'image'}, {'type': 'text', 'text': RUBRIC + '\\n\\nNote:\\n' + note_text(r)}]}]
    try: p = proc.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    except TypeError: p = proc.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    return p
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
@torch.no_grad()
def predict(rs, tag, bs=4):
    model.eval(); out, t0 = [], time.time()
    for i in range(0, len(rs), bs):
        b = rs[i:i + bs]
        enc = proc(text=[prompt(r) for r in b], images=[img(r) for r in b], return_tensors='pt', padding=True).to('cuda')
        g = model.generate(**enc, max_new_tokens=CONFIG['max_new_tokens'], do_sample=False)
        for r, s in zip(b, proc.batch_decode(g[:, enc['input_ids'].shape[1]:], skip_special_tokens=True)):
            v, p = parse(s); out.append({'id': r['id'], 'visitors': v, 'place': p, 'raw': s})
    sec = (time.time() - t0) / len(rs)
    with open(f"{D}/out/{tag}.jsonl", 'w') as f: f.write('\\n'.join(json.dumps(o) for o in out) + '\\n')
    score(rs, out, tag, sec); return out
def score(rs, out, tag, sec):
    import math
    def w(k, n, z=1.96):
        p = k / n; d = 1 + z*z/n; c = p + z*z/(2*n); h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)); return f'{k/n:.1%} ({(c-h)/d:.1%}–{(c+h)/d:.1%})'
    n = len(rs); kv = sum(o['visitors'] == r['visitors'] for o, r in zip(out, rs)); kp = sum(o['place'] == r['place'] for o, r in zip(out, rs))
    kb = sum(o['visitors'] == r['visitors'] and o['place'] == r['place'] for o, r in zip(out, rs))
    line = f'{tag}: n={n} place {w(kp,n)} visitors {w(kv,n)} both {w(kb,n)}  {sec:.2f}s/frame'
    print(line); open(f'{D}/out/scores.txt', 'a').write(line + '\\n')
print(prompt(train[0])[:600])
""")
md("## 1. Zero-shot")
code("""
zs_in = predict(ingame, 'zeroshot_ingame')
zs_ho = predict(heldout, f'zeroshot_heldout_{HO}')
print(zs_in[0]['raw'])
""")
md("## 2. LoRA on the two other games' train split")
code("""
from peft import LoraConfig, get_peft_model
names = sorted({n.split('.')[-1] for n, m in model.named_modules() if isinstance(m, torch.nn.Linear) and 'visual' not in n and 'vision' not in n and 'lm_head' not in n})
print('linear layer names in the language model:', names)
tm = r'^(?!.*(visual|vision)).*\\.(' + '|'.join(re.escape(x) for x in names) + r')$'
model.gradient_checkpointing_enable(); model.enable_input_require_grads()
model = get_peft_model(model, LoraConfig(r=CONFIG['lora_r'], lora_alpha=CONFIG['lora_alpha'], lora_dropout=0.05, target_modules=tm, task_type='CAUSAL_LM'))
for p in model.parameters():
    if p.requires_grad: p.data = p.data.float()
model.print_trainable_parameters()
""")
code("""
opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=CONFIG['lr'])
scaler = torch.amp.GradScaler('cuda')
proc.tokenizer.padding_side = 'right'
steps = CONFIG['epochs'] * len(train); sched = torch.optim.lr_scheduler.OneCycleLR(opt, CONFIG['lr'], total_steps=steps // CONFIG['grad_accum'] + 1, pct_start=0.05)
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
        if k % 100 == 0: print(f'{k}/{steps} loss {run/100*CONFIG["grad_accum"]:.4f} {(time.time()-t0)/k:.2f}s/sample', flush=True); run = 0.0
train_min = (time.time() - t0) / 60; print(f'train {train_min:.1f} min')
open(f'{D}/out/scores.txt', 'a').write(f'lora train: {len(train)} samples x {CONFIG["epochs"]} epoch, {train_min:.1f} min, config {json.dumps(CONFIG)}\\n')
model.save_pretrained(f'{D}/out/lora_{HO}')
proc.tokenizer.padding_side = 'left'
""")
md("## 3. LoRA evaluation")
code("""
lo_in = predict(ingame, 'lora_ingame')
lo_ho = predict(heldout, f'lora_heldout_{HO}')
print(open(f'{D}/out/scores.txt').read())
""")
code("""
# Compact predictions, for scoring outside Colab: PRED <run> <id> <visitors> <place>
for f in sorted(glob.glob(f'{D}/out/*.jsonl')):
    for l in open(f):
        o = json.loads(l); print('PRED', os.path.basename(f)[:-6], o['id'], o['visitors'], o['place'])
print('ALL DONE')
""")
nb = nbf.v4.new_notebook(); nb.cells = C
nb.metadata = {'accelerator': 'GPU', 'colab': {'gpuType': 'T4', 'provenance': []}, 'kernelspec': {'name': 'python3', 'display_name': 'Python 3'}}
nbf.write(nb, __file__.replace('make_nb.py', 'vlm_colab.ipynb'))
