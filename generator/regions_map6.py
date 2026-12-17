"""Draw the named-regions overlay on the relief map: ../atlas/kreney_regions.webp (labels in the image)."""
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage
import design6 as D

R = json.load(open("regions.json"))["regions"]
reg = np.load("regions_main.npz")["reg"]
base = Image.open("relief_main.webp").convert("RGB"); W, H = base.size
big = np.asarray(Image.fromarray(reg).resize((W, H), Image.NEAREST))
pal = np.array([(0, 0, 0)] + [tuple(r["colour"]) for r in R], np.float32)
b = np.asarray(base).astype(np.float32)
land = big > 0
tint = np.where(land[..., None], 0.55 * b + 0.45 * pal[big], b)
# borders: where the region changes
edge = np.zeros(big.shape, bool)
edge[:, 1:] |= (big[:, 1:] != big[:, :-1]) & (big[:, 1:] > 0) & (big[:, :-1] > 0)
edge[1:, :] |= (big[1:, :] != big[:-1, :]) & (big[1:, :] > 0) & (big[:-1, :] > 0)
edge = ndimage.binary_dilation(edge, iterations=1)
tint = np.where(edge[..., None], np.array([255, 255, 255], np.float32) * 0.85 + tint * 0.15, tint)
im = Image.fromarray(np.clip(tint, 0, 255).astype(np.uint8))
dr = ImageDraw.Draw(im)
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
small = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 24)
x0, x1, y0, y1 = D.EXT_MAIN; RES = (x1 - x0) / W
labels = {}
for i, r in enumerate(R):
    m = big == i + 1
    if not m.any():
        continue
    # label at the region's most interior point, on its largest piece
    lb, n = ndimage.label(m)
    if n > 1:
        sz = ndimage.sum(m, lb, range(1, n + 1)); m = lb == (int(np.argmax(sz)) + 1)
    if r.get("label_at"):
        lx, ly = r["label_at"][:2]; rot = r["label_at"][2] if len(r["label_at"]) > 2 else 0
        xx, yy = int((lx - x0) / RES), int((y1 - ly) / RES)
        labels[r["name"]] = (xx, yy)
        w = int(dr.textlength(r["name"], font=font))
        if rot:
            t = Image.new("RGBA", (w + 20, 56), (0, 0, 0, 0))
            ImageDraw.Draw(t).text((10, 6), r["name"], font=font, fill=(255, 255, 255), stroke_width=4, stroke_fill=(20, 30, 40))
            t = t.rotate(rot, expand=True, resample=Image.BICUBIC)
            im.paste(t, (xx - t.width // 2, yy - t.height // 2), t)
        else:
            dr.text((xx - w / 2, yy - 20), r["name"], font=font, fill=(255, 255, 255), stroke_width=4, stroke_fill=(20, 30, 40))
        continue
    dt = ndimage.distance_transform_edt(ndimage.binary_erosion(m, iterations=2) if m.sum() > 5000 else m)
    yy, xx = np.unravel_index(dt.argmax(), dt.shape)
    labels[r["name"]] = (int(xx), int(yy))
    txt = r["name"]
    lines = txt.replace(", ", ",\n").replace(" and ", "\nand ").split("\n") if len(txt) > 16 else [txt]
    hgt = 40 * len(lines)
    for j, ln in enumerate(lines):
        w = dr.textlength(ln, font=font)
        pos = (xx - w / 2, yy - hgt / 2 + j * 40)
        dr.text(pos, ln, font=font, fill=(255, 255, 255), stroke_width=4, stroke_fill=(20, 30, 40))
im.save("../atlas/kreney_regions.webp", quality=88)
json.dump(labels, open("regions_labels.json", "w"))
print("ok", im.size)
