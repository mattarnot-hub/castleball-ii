# Re-cut the kid head sprites from "CastleBall_All_Player_Head_Assets.pdf".
# Usage: pdfimages -j CastleBall_All_Player_Head_Assets.pdf img   &&   python3 extract_heads.py img-000.jpg cells
# then pack cells/t{team}_v{view}_k{kid}.png into an 8x8 grid (rows = views, cols = kids) -> heads-purple.webp / heads-white.webp
import numpy as np, sys, os
from PIL import Image
from scipy import ndimage as nd
src, outdir = sys.argv[1], sys.argv[2]
os.makedirs(outdir, exist_ok=True)
img = Image.open(src).convert('RGB'); im = np.asarray(img).astype(int)
nonwhite = im.min(axis=2) < 225
lab, n = nd.label(nd.binary_dilation(nonwhite, iterations=6))
boxes = []
for i, s in enumerate(nd.find_objects(lab)):
    h = s[0].stop - s[0].start; w = s[1].stop - s[1].start
    if w > 900 or h < 120 or w < 120: continue
    y0, y1, x0, x1 = s[0].start, s[0].stop, s[1].start, s[1].stop
    if w > 450:   # two heads touching -> split at emptiest column in the middle
        cols = nonwhite[y0:y1, x0:x1].sum(0); mid = w // 2
        cut = x0 + mid - 80 + int(np.argmin(cols[mid-80:mid+80]))
        boxes += [(y0, y1, x0, cut), (y0, y1, cut, x1)]
    else: boxes.append((y0, y1, x0, x1))
rows = []
for b in sorted(boxes):
    for r in rows:
        if abs(r[0][0] - b[0]) < 60: r.append(b); break
    else: rows.append([b])
assert len(rows) == 32 and all(len(r) == 4 for r in rows), [len(r) for r in rows]
S = 372; OUT = 124     # source cell -> output cell (3x downscale)
TOP = 12
for ri, r in enumerate(rows):
    team = ri // 16; view = (ri % 16) // 2
    rs = sorted(r, key=lambda b: b[2])
    bounds = [0] + [ (rs[i][3] + rs[i+1][2]) // 2 for i in range(3) ] + [im.shape[1]]
    rtop = min(b[0] for b in rs)
    for ci, (y0, y1, x0, x1) in enumerate(rs):
        x0c, x1c = bounds[ci], bounds[ci+1]
        kid = (ri % 2) * 4 + ci
        cx = (x0 + x1) // 2
        X0, Y0 = cx - S // 2, y0 - TOP
        crop = np.full((S, S, 3), 255, int)
        sy0, sy1 = max(Y0, 0), min(Y0 + S, im.shape[0]); sx0, sx1 = max(X0, 0), min(X0 + S, im.shape[1])
        crop[sy0-Y0:sy1-Y0, sx0-X0:sx1-X0] = im[sy0:sy1, sx0:sx1]
        # only keep this head's own pixels (blank out anything outside its box)
        keep = np.zeros((S, S), bool)
        keep[max(rtop-20-Y0,0):, max(x0c-X0,0):max(min(x1c-X0,S),0)] = True
        # never bleed into the next row's band
        keep[min(rtop+360-Y0, S):] = False
        crop[~keep] = 255
        light = (crop.min(2) > 226) & ((crop.max(2) - crop.min(2)) < 22)
        L, _ = nd.label(light)
        border = set(np.unique(np.concatenate([L[0], L[-1], L[:, 0], L[:, -1]]))) - {0}
        bg = np.isin(L, list(border))
        fg = ~bg
        # drop specks, keep main body + attached bits
        FL, fn = nd.label(fg)
        if fn > 1:
            sizes = nd.sum(fg, FL, range(1, fn + 1))
            fg = np.isin(FL, [i + 1 for i, s in enumerate(sizes) if s > 400])
        fg = nd.binary_erosion(fg, iterations=1)
        a = nd.gaussian_filter(fg.astype(float), 0.7)
        rgba = np.dstack([crop * a[..., None], a * 255]).clip(0, 255).astype(np.uint8)  # premultiplied for clean downscale
        pim = Image.fromarray(rgba, 'RGBA').resize((OUT, OUT), Image.LANCZOS)
        p = np.asarray(pim).astype(float); al = p[..., 3:4] / 255
        rgb = np.where(al > 0.004, p[..., :3] / np.maximum(al, 1e-3), 0).clip(0, 255)
        Image.fromarray(np.dstack([rgb, p[..., 3]]).astype(np.uint8), 'RGBA').save(f'{outdir}/t{team}_v{view}_k{kid}.png')
print('done')
