# Logo E: sources and credits

Licence of the Pyxis marks traced from these images: CC BY-SA 4.0. Every source below is public domain, CC0 or
CC BY-SA, so the traced marks can be published under CC BY-SA 4.0 with this credit list. Licences were checked on
the Wikimedia Commons file pages (via the Commons API, `extmetadata`) on 28 Nov 2026. Thumbnails used on the
comparison page are in `logo-sources/` (resized or cropped; the crops of CC BY-SA images stay CC BY-SA 4.0).

| # | Image | Author, date | Licence | Commons page | Used for |
| --- | --- | --- | --- | --- | --- |
| 1 | *Pixis Nautica* beside Argo Navis, plate in *Coelum australe stelliferum* (Paris, 1763), via e-rara.ch | Nicolas-Louis de Lacaille, 1763 | Public domain | https://commons.wikimedia.org/wiki/File:Lacaille%27s_Argo_Navis.jpg | E1: the compass as Lacaille drew it (a square box, a round card, an 8-point rose). Thumbnail: `logo-sources/lacaille-1763-pyxis-nautica.jpg` |
| 2 | *Pyxis Nautica* (with Lochium Funis), *Uranographia* | Johann Elert Bode, 1801 | Public domain | https://commons.wikimedia.org/wiki/File:Bode_Pyxis.jpg | E3 reference: the compass box with its rose, set among the stars. Thumbnail: `logo-sources/bode-1801-pyxis-nautica.jpg` |
| 3 | Compass rose from the Catalan Atlas (BnF, Gallica btv1b55002481n), described on Commons as the first compass rose depicted on a map | Attributed to Abraham Cresques, Majorca, 1375 | Public domain | https://commons.wikimedia.org/wiki/File:Compass_rose_from_Catalan_Atlas_(1375).jpg | E2 and E3: the rose's structure (long cardinal points, shorter diagonals, a ring; north marked by a star). Thumbnail: `logo-sources/catalan-atlas-1375-rose.jpg` |
| 4 | Copper ingot, oxhide-shaped, from the Uluburun shipwreck (c. 1300 BC), Bodrum Museum of Underwater Archaeology | Photo: Zunkir, 13 May 2026 | CC BY-SA 4.0 | https://commons.wikimedia.org/wiki/File:Uluburun_copper_ingot_oxhide_shaped.jpg | E2: the ingot outline, traced from the photo and made symmetric. Thumbnail: `logo-sources/uluburun-oxhide-ingot.jpg` |
| 5 | Copper ingot, Cypriot, c. 1450–1050 BC, The Metropolitan Museum of Art (GR753) | The Metropolitan Museum of Art (Open Access) | CC0 | https://commons.wikimedia.org/wiki/File:Copper_ingot_MET_GR753.jpg | E2 cross-check: a Cypriot ingot with the same concave sides and raised corners. Thumbnail: `logo-sources/met-cypriot-ingot.jpg` |

Considered, not traced: *Urania's Mirror* plate 32 (Sidney Hall, 1824, public domain,
https://commons.wikimedia.org/wiki/File:Sidney_Hall_-_Urania%27s_Mirror_-_Noctua,_Corvus,_Crater,_Sextans_Urani%C3%A6,_Hydra,_Felis,_Lupus,_Centaurus,_Antlia_Pneumatica,_Argo_Navis,_and_Pyxis_Nautica.jpg);
a talent-weight copper ingot at the Leventis Municipal Museum, Nicosia (photo: Xenophon, 2011, CC BY-SA 3.0,
https://commons.wikimedia.org/wiki/File:LMM_-_Kupfertalent.jpg), a later type with long handles, kept as a
Nicosia talking point.

## Star positions

α, β and γ Pyxidis, Hipparcos (van Leeuwen 2007) coordinates as given in the en.wikipedia infoboxes
(https://en.wikipedia.org/wiki/Alpha_Pyxidis, …/Beta_Pyxidis, …/Gamma_Pyxidis):

| Star | RA (J2000) | Dec (J2000) | V mag |
| --- | --- | --- | --- |
| α Pyx | 08h 43m 35.54s | −33° 11′ 11.0″ | 3.67 |
| β Pyx | 08h 40m 06.14s | −35° 18′ 30.0″ | 3.95 |
| γ Pyx | 08h 50m 31.92s | −27° 42′ 35.4″ | 4.01 |

Projected around α (gnomonic, north up, east left, as on a star chart), β lies 2.24° from α and γ 5.70°
from α, so α sits about 28 % of the way from β to γ. The β–γ line leans 16.5° **east** of north (α–γ: 15.7°;
computed on the sphere, β→γ is 17.0°). γ has the larger right ascension, so it lies east of β; a sky chart puts east
on the left, so on the chart the line is drawn leaning left, which is how D2 and E1 drew it. Read as a compass
bearing (016.5°) it leans right of north, which is how logo F1's needle lies. (Corrected 28 Nov 2026; this line
used to say "west of north". See `logo-v3/brief.md` §3.)

## How the tracing was done

No paid software and no auto-tracer: the outlines were measured by hand on gridded copies of the images and
written as SVG geometry in `logo-e-geometry.py` (run it with Python 3 to print the numbers). Summary:

- **Ingot (E2).** On the 1280 px Commons thumbnail of image 4, the ingot spans x 50–1235 and y 35–685 (centre
  642, 360; half-width 592 px). Normalised to a half-width of 1: top and bottom edges dip to ±0.415 at the middle,
  the corner legs end at (±0.985, ±0.52), the sides curve in to ±0.73. The photo is slightly skewed, so the
  quadrant was traced once and mirrored. Result: 1.8 : 1, the proportions of the real ingot (D1's drawn ingot
  is 1.3 : 1). The comparison page overlays the traced outline on the photo.
- **Compass rose (E2, E3).** From image 3: four long cardinal points, four shorter diagonals, a ring. E2 keeps
  four points plus small diagonals as a cut-out (north the longest, like a pointer); E3 keeps E, S, W, the
  diagonals and the ring and replaces the north point with the stars.
- **Compass box (E1).** From image 1: Lacaille's square box became a rounded square; his rose became one
  needle, drawn through the projected star positions above.
