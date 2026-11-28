# Pitch deck sources

`docs/pitch/Pyxis-pitch.pptx` (and the PDF next to it) is generated, not hand-edited. The slides and their
word-for-word speaker notes come from the web deck at `/pitch` (`web/app/pitch/deck.tsx`), so the two always match.

| File | Makes |
| --- | --- |
| `build-pptx.js` | The PowerPoint: 7 pitch slides + 9 appendix slides, notes read from `deck.tsx`, the demo video embedded |
| `constellation.js` | `web/public/pitch/constellation.png`: the Pyxis constellation (α, β, γ Pyxidis) in a compass ring |
| `device-mockup.py` | `web/public/pitch/web-and-iphone.png`: the web app on a MacBook and the iOS app on an iPhone |

Rebuild (Node with `pptxgenjs` and `sharp`; Python with Pillow):

```bash
cd docs/pitch/source
npm install pptxgenjs sharp          # once
APPLY_THEME=<path to apply_theme.js> node build-pptx.js ../Pyxis-pitch.pptx
```

`build-pptx.js` needs the demo video at `docs/demo/pyxis-demo.mp4` (kept out of git; re-record with
`scripts/demo-video/run.sh`) and the poster at `web/public/pitch/demo-poster.jpg`. `APPLY_THEME` points at a small
helper that writes the Pyxis colours into the deck's theme; without it the deck uses Office's default palette.
