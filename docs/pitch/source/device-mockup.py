import sys
from PIL import Image, ImageDraw, ImageFilter
S = sys.argv[1]; out = sys.argv[2]
web = Image.open(f"{S}/web.png").convert("RGB")
ios = Image.open(f"{S}/iphone.png").convert("RGB")
W, H = 2600, 1560
canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))

def rounded(size, r, fill):
    m = Image.new("RGBA", size, (0, 0, 0, 0)); ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0]-1, size[1]-1], r, fill=fill); return m
def mask(size, r):
    m = Image.new("L", size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0]-1, size[1]-1], r, fill=255); return m
def shadow(layer, box, r, blur, alpha):
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0)); ImageDraw.Draw(sh).rounded_rectangle(box, r, fill=(0, 0, 0, alpha))
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))

# --- MacBook (midnight) ---
dw, dh = 2000, 1250                      # display (16:10)
bz, bzb = 26, 40                         # bezel sides/top, bottom
lx, ly = 150, 40
sw, shh = dw + 2*bz, dh + bz + bzb       # screen lid
shadow(canvas, [lx+40, ly+60, lx+sw-40, ly+shh+70], 40, 40, 90)
lid = rounded((sw, shh), 34, (24, 27, 32, 255))
ImageDraw.Draw(lid).rounded_rectangle([3, 3, sw-4, shh-4], 32, outline=(58, 62, 70, 255), width=3)
canvas.alpha_composite(lid, (lx, ly))
disp = web.resize((dw, dh), Image.LANCZOS)
canvas.paste(disp, (lx+bz, ly+bz), mask((dw, dh), 10))
nw, nh = 190, 30                         # camera notch
ImageDraw.Draw(canvas).rounded_rectangle([lx+sw//2-nw//2, ly+bz-2, lx+sw//2+nw//2, ly+bz+nh], 12, fill=(24, 27, 32, 255))
ImageDraw.Draw(canvas).ellipse([lx+sw//2-6, ly+bz+8, lx+sw//2+6, ly+bz+20], fill=(40, 44, 52, 255))
# base
bw, bh = sw + 220, 46
bx, by = lx - 110, ly + shh - 4
base = Image.new("RGBA", (bw, bh), (0, 0, 0, 0)); d = ImageDraw.Draw(base)
d.rounded_rectangle([0, 0, bw-1, bh-1], 22, fill=(52, 57, 66, 255))
d.rectangle([0, 0, bw-1, 10], fill=(70, 76, 86, 255))
d.rounded_rectangle([bw//2-170, 0, bw//2+170, 16], 8, fill=(36, 40, 47, 255))
canvas.alpha_composite(base, (bx, by))

# --- iPhone ---
ph = 1240; pw = round(ph * ios.width / ios.height)
pb = 24
ow, oh = pw + 2*pb, ph + 2*pb
px, py = lx + sw - int(ow*0.62), by + bh - oh + 70
shadow(canvas, [px+20, py+40, px+ow-10, py+oh+30], 110, 34, 120)
body = rounded((ow, oh), 118, (16, 17, 19, 255))
ImageDraw.Draw(body).rounded_rectangle([2, 2, ow-3, oh-3], 116, outline=(78, 80, 86, 255), width=4)
canvas.alpha_composite(body, (px, py))
scr = ios.resize((pw, ph), Image.LANCZOS)
canvas.paste(scr, (px+pb, py+pb), mask((pw, ph), 96))
iw, ih = 168, 48                         # dynamic island
cx = px + ow//2
ImageDraw.Draw(canvas).rounded_rectangle([cx-iw//2, py+pb+20, cx+iw//2, py+pb+20+ih], 24, fill=(0, 0, 0, 255))
for (x0, y0, x1, y1) in [(px-6, py+300, px, py+380), (px-6, py+420, px, py+540), (px+ow, py+380, px+ow+6, py+560)]:
    ImageDraw.Draw(canvas).rounded_rectangle([x0, y0, x1, y1], 3, fill=(40, 42, 46, 255))

bbox = canvas.getbbox(); canvas = canvas.crop((max(bbox[0]-20, 0), max(bbox[1]-20, 0), min(bbox[2]+20, W), min(bbox[3]+20, H)))
canvas.save(out)
print(canvas.size)
