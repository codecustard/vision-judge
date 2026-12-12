#!/usr/bin/env python3
"""Features for the baselines, on CPU: CLIP ViT-B/32 (OpenAI weights, same as manasight) and color histograms.

Per frame: one whole-frame vector. Per expected visitor: one crop around the note's spot (the figure stands on the
spot; the crop reaches up to take in a name tag). Saved to data/features.npz.
"""
import json, os, time
import numpy as np
import cv2
import torch
import open_clip
from PIL import Image

D = os.path.join(os.path.dirname(__file__), '..', 'data')
W, H = 960, 540


def crop_box(x, y):
    cw, ch = 0.18 * W, 0.36 * H
    cx, top = x * W, y * H - 0.30 * H
    x0 = int(max(0, min(W - cw, cx - cw / 2))); y0 = int(max(0, min(H - ch, top)))
    return x0, y0, int(x0 + cw), int(y0 + ch)


def hist(img_bgr):
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    h = cv2.calcHist([hsv], [0, 1, 2], None, [8, 4, 4], [0, 180, 0, 256, 0, 256]).ravel()
    return h / max(1.0, h.sum())


def main():
    rows = [json.loads(l) for l in open(f'{D}/labels.jsonl')]
    torch.set_num_threads(2)
    model, _, pre = open_clip.create_model_and_transforms('ViT-B-32-quickgelu', pretrained='openai')
    model.eval()
    G, C, g_hist, c_hist, c_index = [], [], [], [], []
    gbuf, cbuf = [], []
    tclip = [0.0]

    def flush(buf, out):
        if not buf: return
        t0 = time.time()
        with torch.no_grad():
            f = model.encode_image(torch.stack(buf))
        out.append(torch.nn.functional.normalize(f, dim=-1).numpy()); buf.clear()
        tclip[0] += time.time() - t0

    t = time.time()
    for i, r in enumerate(rows):
        bgr = cv2.imread(os.path.join(D, r['frame']))
        if bgr.shape[1] != W: bgr = cv2.resize(bgr, (W, H), interpolation=cv2.INTER_AREA)
        rgb = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
        gbuf.append(pre(rgb)); g_hist.append(hist(bgr))
        for k, v in enumerate(r['note']['visitors']):
            x0, y0, x1, y1 = crop_box(v['x'], v['y'])
            cbuf.append(pre(rgb.crop((x0, y0, x1, y1)))); c_hist.append(hist(bgr[y0:y1, x0:x1])); c_index.append((i, k))
        if len(gbuf) >= 64: flush(gbuf, G)
        if len(cbuf) >= 64: flush(cbuf, C)
        if i % 500 == 0: print(i, f'{time.time() - t:.0f}s', flush=True)
    flush(gbuf, G); flush(cbuf, C)
    G, C = np.concatenate(G), np.concatenate(C)
    tg = tclip[0] * len(G) / (len(G) + len(C)); tc = tclip[0] - tg
    print(f'CLIP: {len(G)} frames + {len(C)} crops, {tclip[0]:.0f}s of CLIP', flush=True)
    np.savez(f'{D}/features.npz', G=G, C=C, GH=np.array(g_hist), CH=np.array(c_hist), CI=np.array(c_index),
             ids=np.array([r['id'] for r in rows]), sec_per_img=np.array((tg + tc) / (len(G) + len(C))))


if __name__ == '__main__':
    main()
