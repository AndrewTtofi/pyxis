import json, sys
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.boundsPen import BoundsPen
src, out_ttf, out_json = sys.argv[1:4]
f = instantiateVariableFont(TTFont(src), {"wght": 600, "FLAR": 100, "VOLM": 0, "slnt": 0})
f.save(out_ttf)
gs = f.getGlyphSet(); cmap = f.getBestCmap()
res = {"upm": f["head"].unitsPerEm, "cap": f["OS/2"].sCapHeight, "xh": f["OS/2"].sxHeight, "glyphs": {}}
for ch in "PyxisΠυξίς":
    pen = DecomposingRecordingPen(gs); gs[cmap[ord(ch)]].draw(pen)
    contours, cur = [], []
    for op, args in pen.value:
        cur.append((op, args))
        if op in ("closePath", "endPath"): contours.append(cur); cur = []
    out = []
    for c in contours:
        pts = [p for op, a in c for p in a]
        ys = [p[1] for p in pts]; xs = [p[0] for p in pts]
        out.append({"ops": [[op, [list(p) for p in a]] for op, a in c], "bbox": [min(xs), min(ys), max(xs), max(ys)]})
    res["glyphs"][ch] = {"adv": gs[cmap[ord(ch)]].width, "contours": out}
json.dump(res, open(out_json, "w"))
print(res["upm"], res["cap"], res["xh"], {k: (v["adv"], len(v["contours"])) for k, v in res["glyphs"].items()})
