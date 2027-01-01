# Pinwheel Solar Stacker

A 3D-printed mechanism that folds four solar panels onto a fifth with one turn of a knob, and locks them at both ends.

![The four panels folding onto the centre panel and opening again (CAD animation)](prototype/renders/pinwheel_working.gif)

*CAD animation of the assembled mechanism.*

**Status: printed, assembled and working.** This is a small, hand-driven prototype for testing the mechanism. It has no motor, and the panels are plain printed plates without solar cells.

| | |
|---|---|
| Size, open | 180 × 180 × 86 mm |
| Base | 144 × 144 mm |
| Panels | 5, each 60 × 60 mm (1 fixed, 4 moving) |
| Printed parts | 29 different parts, 47 pieces in all |
| Bought parts | None: no screws, no metal |
| Material | PETG, no supports |
| CAD | SolidWorks 2027, built by Python scripts |

## The problem

Five panels laid out in a cross catch the most sun, but at night or in strong wind they should fold into a compact stack. The goals were to move all four outer panels from a single input, hold them against the wind when open and when closed, and keep every part easy to print.

The first idea put each panel's pivot at the middle of its edge. That can't move all the panels at once: in a check of every stacking order and swing direction (384 combinations), each one had a collision.

## How it works

| Open | Closed |
|---|---|
| ![Panels open in a cross](prototype/renders/assembly_open.png) | ![Panels stacked on the centre panel](prototype/renders/assembly_closed.png) |

**Two diagonal axes.** The outer panels pivot at two opposite corners of the centre panel, two panels to each corner. Each panel turns 90° and lands exactly on the centre. Every panel has its own level and notches that clear the other axis, so all four move at the same time without touching.

**One shaft, four linkages.** The knob turns a central shaft through a 2:1 gear pair. The shaft carries four eccentrics (offset discs), and each one drives its panel through a link and a rocker arm. One full turn of the knob folds the panels, and the next turn opens them.

**Locked at both ends.** When the panels are fully open or fully closed, each eccentric and its link line up with the shaft. Pushing on a panel then presses straight through the shaft's centre and can't turn it. A printed spring clicks into place at both positions.

![The drive under the deck: eccentrics, links and rocker arms](prototype/renders/assembly_drive.png)

*The drive with the deck and panels hidden.*

## Print it

The print files are in [`prototype/stl`](prototype/stl), already turned the right way up. The number at the end of each file name is how many to print, so `40_pin_g5p6_x19.STL` means 19 (17 plus 2 spares).

- PETG, 0.4 mm nozzle, 0.2 mm layers, no supports, 3 to 4 walls
- 100 % infill for the pins, clips, shafts, tubes, rods, cam, links and eccentrics
- 60 % for the gears and key bracket, 40 % for the knob, 30 % for the plates and panels

**Check the fit on your printer first.** Keyed joints have 0.25 mm of clearance per side. Print [`90_tolerance_coupon_x1.STL`](prototype/stl/90_tolerance_coupon_x1.STL): the keyed rod should slide into the hole with two notches by hand.

## Build it

The [assembly guide](prototype/ASSEMBLY_GUIDE.md) has 13 steps with pictures, and there is a [PDF version](prototype/guide.pdf) to print. Start by lining up the dots on the two gears, because they time the knob to the panels.

> [!WARNING]
> Don't force the knob if a panel is blocked. By calculation, the thinnest rods and the panel hubs can break at about 10 N (1 kg) on the knob's rim. Free the panel first.

## What has been checked

The prototype has been printed and assembled, and it folds and opens properly. The figures below come from calculation and CAD, not from measurements on the printed model.

| Check | Result |
|---|---|
| Motion | All four panels turn exactly 90° and land on the centre panel |
| Clearance | No unwanted contact over a full cycle |
| Interference in SolidWorks | None at 35 positions, apart from the spring's intended preload |
| Printability | No part needs supports; thinnest wall 1.2 mm |
| Strength, locked, 2 N push on a panel corner | Safety factor of at least 4.3 |
| Strength, knob forced against a blocked panel | **Below 1 for the thin rods and panel hubs** (see the warning above) |

One fit was changed after a test print: an early coupon showed that 0.05 mm per side jams in PETG, so the keyed joints were opened up to 0.25 mm.

The full figures are in the [design notes](docs/design-notes.md) and the [check report](prototype/check_report.txt).

## Known limits

- **Panel wobble:** the keyed joints have some play, which the calculations put at about ±6 mm at the panels' far corners once printed.
- **Weak when forced:** see the warning above.
- **Not weatherproof, and not sized for real wind loads.**

## Possible next steps

- Replace the knob with a gearmotor that stops every half turn of the central shaft
- Use metal shafts and larger keyed joints to reduce wobble
- Scale up to hold real solar cells, with wiring that survives the folding

## Change the design

All dimensions live in [`prototype/design.py`](prototype/design.py). After a change, run these from the `prototype` folder:

```
pip install -r ../requirements.txt
python check_motion.py
python build_solidworks.py
python make_guide.py
```

`check_motion.py` needs only Python and NumPy, and takes about 25 minutes. The SolidWorks model files aren't included; the build script creates them. It needs Windows and SolidWorks, and was written for SolidWorks 2027.

## What's in this repository

| Folder | Contents |
|---|---|
| [`prototype/`](prototype) | Print files, pictures, assembly guide and scripts |
| [`docs/`](docs) | [Design notes](docs/design-notes.md) with the change history, the [design brief](docs/design-brief.md), and an [earlier concept](docs/earlier-geneva-concept.md) that moved one panel at a time |
| [`concept/`](concept) | Early motion checks and interactive models. Download the `.html` files and open them in a browser |

The CAD scripts and documentation were developed with Claude, Anthropic's AI assistant.

## License

© 2027 PoroSchrodinger. Everything in this repository is licensed under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/); the full text is in [`LICENSE`](LICENSE).

You may print, share and change these designs for non-commercial purposes, as long as you give credit, link to the license and say what you changed. For example:

> Pinwheel Solar Stacker by PoroSchrodinger, https://github.com/PoroSchrodinger/pinwheel-solar-stacker, CC BY-NC 4.0
