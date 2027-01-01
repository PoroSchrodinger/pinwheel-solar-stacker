# Design notes: pinwheel stacker prototype (d = 30 mm)

The detailed engineering record: change history, fits, strength and check results. Start with the
[main README](../README.md) for an overview. File and folder names below are relative to `prototype/`.

A hand-driven prototype of the pinwheel stacker: 4 panels fold onto a fixed centre panel with one turn of a knob.
The panels are toggle-locked when fully open and fully closed, so pushing on a panel cannot move them.
Everything is printed in PETG: no screws, no metal, no bought parts. Base 144 x 144 mm; the open panels span
180 x 180 mm; height 86 mm.

## Latest change

- **2026-12-13: the central shaft is 0.6 mm shorter.** Its top is the gap under the fixed centre panel (the
  shaft's up-stop). Drawn, that gap was 0.4, but parts that rest on each other are drawn 0.1 apart, and that air
  closes when you assemble it:
  - **Settling:** the mid plate, deck and centre panel drop 0.3 in all, the shaft only 0.1, so the real gap was 0.2.
  - **Print tolerance:** four printed heights set the gap (floor, mid plate, deck, shaft), each about +-0.1. The
    pinned-down centre panel could therefore pinch the shaft, which then rubs on every turn.
  - **Now:** 1.0 drawn, 0.8 once settled, at least 0.4 in the worst case. The shaft keeps its full 12 mm in the deck
    bearing and still stands 2 mm deep in its floor pocket when lifted to the panel.
  - **New check (2b):** every layer gap is measured again with the resting faces closed and the printed heights off
    by 0.1 each; a pinned-down part may never pinch what turns under it. It catches the old shaft.
  - **Changed STL:** `21_shaft` only (hash-checked: the other 59 part and STL files are unchanged). Already printed it? Sand or file 0.6 mm off its top end (the end that sticks
    up above the deck), square across, instead of reprinting.
  - **Also fixed:** the assembly file was saved before the drive shaft's last rebuild, so it opened with missing
    references and wouldn't move. It is re-mated now, and the build script re-mates the assembly whenever a part it
    uses is rebuilt.

## Previous changes

- **2026-12-12: the key is replaced by a fluted knob.** The removable key (a 4 mm bow with a thin blade and bit) was
  the most breakable part and could jam in its warded keyhole. It is now a solid Ø30 x 20 mm knob with 12 grip flutes,
  fixed on the drive shaft:
  - **Drive shaft** (`33`, was the key shaft): it now runs on up through the deck's corner boss (a plain bearing,
    0.25 fit, where the keyhole was) into the knob. Still Ø8 D and printed lying down, so its layers run along it.
  - **Knob** (`35`, replaces the key): keyed on the shaft's D (0.25 per side) over 17 mm, resting on the deck's
    boss. A U-clip in the slot across its top snaps into a groove on the shaft's tip, so it can't be pulled off. The
    slot is also the pointer: it lies along the diagonal at both locks.
  - **Detent cam** (`36`, new): a separate disc keyed on the shaft, resting on a collar on the shaft. While
    redesigning the shaft I found a flaw in the old one: its print flat also cut the cam, so for about 135 deg of
    every turn the detent's nose had no rim to ride on and then caught on a steep edge. A separate, flat-printed cam
    has a whole rim. A new check (5) tests that the rim is whole, and proves it catches the old cam.
  - **Up-stop:** the collar sits on the bracket floor; if the knob is pulled, the cam stops 1.3 mm under the deck.
  - **Leverage:** the knob's rim is 15 mm out (the key bow's edge was 13), so the same 10 N twists 15 % harder. If
    a panel is blocked, keep under about 1.7 N at the rim (a light two-finger twist).
  - **Unchanged:** the key bracket and its flexure detent, both gears, and every other part.
  - **Changed STLs:** `01_top_plate`, `33_key_shaft`, `35_knob` (new, replaces `35_key`), `36_cam` (new);
    `41_clip` now x4 (3 + a spare: same part, one more). Hash-checked: nothing else changed.

- **2026-12-12: every keyed fit is now 0.25 mm per side** (the running fit already proven on the printer). The coupon showed the old
  keyed-hub fit was far too tight in PETG: 0.00 and 0.05 per side didn't go in, and 0.10 barely went in and jammed.
  The 0.05 value had never been printed before; it was chosen to keep each keyed joint under 2 deg of play.
  - **Changed fits:** SNUG (D-keyed panel hubs, eccentrics, both gears) 0.05 -> 0.25; SLIDE (key blade in its
    socket) 0.1 -> 0.25; WARD (key bit in the keyhole slot) 0.2 -> 0.25 (the key and keyhole have since gone).
  - **What it costs:** the keyed joints now turn 4.6 to 6.9 deg before they bear, as drawn (about 2.8 to 4.1 deg as
    printed, since holes print about 0.1 small). At the panels' far corners that is up to +-10 mm drawn, about
    +-6 mm printed (the N / S panels on the Ø6 rod D). The toggle locks are unaffected: the play is in the keys, not
    the linkage. If the panel wobble bothers you, the fix is a bigger D (a longer lever), not a tighter fit.
  - **Eccentric spacer hubs** went from Ø11 to Ø11.6, so the wall round the bigger shaft bore stays over 1.2
    (1.45 now; it would have been 1.15).
  - **Coupon:** now optional. It brackets the new fit at 0.20 / 0.25 / 0.30 per side.
  - **Changed STLs (reprint these):** `01_top_plate` (keyhole slot 0.05 wider), `05` to `08` panels,
    `22` to `25` eccentrics, `31_gear_centre`, `32_gear_key`, `33_key_shaft`, `90_tolerance_coupon`.
    Hash-checked: nothing else changed.

- **2026-12-10: panels grown to 60 mm (2d), with corner notches.** All five panels went from 33.9 mm (the brief's
  1.13 d) to 60 mm, about 3x the area. 60 is the largest size that works: open, the five panels make a cross of
  touching squares, so none shades another; closed, all five stack exactly on the centre panel.
  - **Why notches:** each moving panel's far corner now lands on the *other* axis when it closes, where that axis's
    Ø17 hub column stands up through every panel level. Each far corner has a notch shaped to the column's path
    (round end r 9.85 at the corner plus a straight slot, 1.0 mm of air). As the panel opens, the column moves
    off the corner sideways, so the slot follows it until it is clear. The fixed centre panel has a round notch
    (r 9.15) at both axes, for the bearing bosses and the E / W hubs above them.
  - **The tab is gone:** each panel's own corner now sits on its hub, so the panel joins the hub directly. A rib
    under the panel (9 wide, 1.6 deep, 30 long) stiffens that joint. It is 1.6 deep, not 2.0, so it clears the
    panel below by 0.4 when the stack is closed.
  - **Checks:** the strength check now loads the far corner at 84.9 mm (was 66) and has a new row for the panel
    root at its hub. The envelope target is now the open panels' 180 mm span (the base stays 144 mm).
  - **Changed STLs:** `04_centre_panel`, `05_panel_E`, `06_panel_W`, `07_panel_N`, `08_panel_S` (hash-checked:
    nothing else changed). Each panel is 68.5 x 68.5 mm on the bed with its hub, 5 to 6 g.

- **2026-12-09: no-support printing fixed on the eccentrics, and the overhang check made real.** Eccentrics W, N
  and S had their 0.2 mm spacer hub on the bed side, so their Ø37 flange started 0.2 mm above the bed: about
  1000 mm2 held only by the Ø11 hub, which would need supports. The hub now hangs under the eccentric above
  (E, W and N carry it; S has none). It fills the same space, so fits and clearances are unchanged, and every
  eccentric prints flat on its whole flange. The overhang check used to call every flat underside a bridge; it now
  passes a flat underside only when it is bridged (supported both sides within 10 mm) or a ledge within 1 mm of
  support, and fails the rest. The one allowance is the pin hole through each post window's bridged roof (small
  crescents beside the hole, about 1.6 mm2 per window).
  - **Changed STLs:** `22_ecc_E`, `23_ecc_W`, `24_ecc_N`, `25_ecc_S` (nothing printed yet, so nothing to reprint).

- **2026-12-09: tolerance coupon trimmed** to the one unproven fit (the D-keyed hubs). The pin-hole and disc rows
  tested the running fit RUN 0.25, which is already proven on the printer, so they were dropped along with the
  coupon disc. Only `90_tolerance_coupon_x1.STL` changed (nothing printed yet, so nothing to reprint).

- **2026-12-09: first build of this prototype**, from the design brief. Nothing to reprint yet: print everything in the
  parts list below.

## How it works

- **Five panels.** The centre panel is fixed. Panels N and E turn 90 deg about axis A (30, 30); panels S and W turn
  90 deg about axis B (-30, -30). All four land on the centre panel at the same time. Stack, bottom to top:
  centre, E, W, N, S.
- **Panels 60 x 60 mm (2d).** Each moving panel's corner sits on its own axis (its hub). Its far corner has a notch
  that lets the other axis's hub column pass when the panel closes.
- **Coaxial axes.** On each axis a printed tube (E on A, W on B) turns over a printed rod (N on A, S on B). Each
  tube or rod carries a rocker under the deck.
- **One central shaft, 4 eccentrics.** The shaft under the deck carries 4 eccentrics, one per panel. Each eccentric
  drives a strap ring + link, and the link drives its panel's rocker. That is a crank-rocker four-bar:

  | Bar | Length (mm) |
  |---|---|
  | Ground (shaft to axis) | 42.43 |
  | Crank (eccentric offset) | 10.98 |
  | Coupler (link) | 40.98 |
  | Rocker (axis to pin) | 15.53 |

- **Toggle locks.** At shaft 0 deg (OPEN) and 180 deg (CLOSED) every eccentric and its link line up through the
  shaft centre. A push on a panel then only presses the link along the crank: it cannot turn the shaft.
- **Drive levels.** Under the deck, top to bottom: E, W, N, S. Each level is a rocker layer over a link layer.
- **The knob.** A fluted Ø30 knob sits on the deck at the free corner beyond axis A and turns a vertical drive
  shaft. A 30:60 spur pair under the drive levels turns the central shaft, so **one full knob turn = one stroke**
  (open to closed, or back). Turn clockwise to fold.
- **Detent.** A printed flexure arm in the key bracket clicks into a notch in the detent cam at knob 0 deg (shaft
  0 or 180 deg, the two locks). The clip slot across the knob's top then points along the diagonal.

## Deviations from the brief, and why

| # | What I did instead | Why |
|---|---|---|
| a | Hand drive from the **top**, at the deck's free corner, turning a vertical shaft (not a side keyhole with a 1:1 bevel gear; since 2026-12-12 a knob, not a key) | Bevel and crown teeth are not 2.5-D, so this pipeline can't build or verify them. A drive from underneath would need the model lifted on legs over 10 cm. The corner beyond axis A, on the 45 deg diagonal, is the only deck area no panel ever sweeps. |
| b | **2:1 spur gears** (z30 on the key, z60 on the shaft), not 1:1 | A 1:1 pair at that centre distance would stick about 16 mm out of the base. At 2:1, one full knob turn = one stroke, so the detent needs only one notch for both locks. |
| c | Rod **Ø6** and tube **Ø12** (not about 5 and 9-10) | Torsion strength: see the strength table. |
| d | Running fit **RUN = 0.25 mm radial** (not 0.3 diametral) | It is a value proven in earlier prints (the Ø4 snap pin in a Ø4.5 hole), so the tolerance coupon doesn't test it. |
| e | Keyed joints use **SNUG = 0.25 mm per side** (the proven fit) | The first value, 0.05, jammed on the coupon. Each keyed joint now turns up to 6.9 deg before it bears (about 4 deg as printed). |
| f | Print-in-place eccentric + strap + link sets were evaluated and **not used** | They need 45 deg V grooves (not 2.5-D), and sliding the parts on by hand is easy. |
| g | Level marks are **engraved dots** (1 to 4), not letters | Text on these parts (COM) is not proven yet. |
| h | **No solar-cell pocket** in the panels | The panels print face down; a pocket would need supports. |
| i | The central shaft (Ø8 D) has **no collar or clip** | It stands in its floor pocket, and the centre panel 1.0 mm above its top (0.8 once assembled) is its up-stop. A collar would block the deck going on; a clip would sweep into the centre panel's standoffs. Only the two rods get U-clips. |
| j | The detent's nose **overlaps the cam rim by 0.4 mm** on purpose | That is its preload. The clearance and interference checks expect this one overlap. The nose has a 1.4 mm flat tip, so in the notch it bears on both flanks: a firm, centred click. |
| k | **Added** a bracket-to-shaft fit and **gear timing dots** (not in the brief) | So the knob's click lines up with the panels' toggle. |

Other details you may notice:
- Eccentrics 1 to 3 (E, W, N) carry a 0.2 mm spacer hub (Ø11.6) under their disc. It rests on the next eccentric's
  flange, inside the strap rings, so the discs stay clear of the next level's rockers. (It hangs under the disc rather
  than standing on the flange, so every eccentric prints flat on its whole flange: no supports.) The whole eccentric stack rests
  on the mid plate.
- The bottom eccentric's disc (S) reaches 0.3 mm below its strap, so strap S runs 0.4 mm over the mid plate.
- The key bracket: cavity r 14, body r 15.5, its two pins 19.5 mm from the drive axis (on the side away from axis A).
- The knob: Ø30 x 20, 12 flutes (1.5 deep); its closest approach over the turn is 1.5 mm, to panel N's and panel E's hubs on axis A.

## Fits (from design.py)

| Name | Value (mm) | Where it is used |
|---|---|---|
| RUN | 0.25 radial | Anything that turns in a printed bore: snap pins (Ø4 in Ø4.5), rod in tube, tubes in the deck, shafts in their bearings, strap rings on eccentrics |
| GAP | 0.4 | Between neighbouring moving layers (rockers, links, gears, plates) |
| STACK_TOL | 0.1 per printed height | Where a chain of printed heights sets a gap. The central shaft's top sits GAP + settling 0.2 + 4 x 0.1 = 1.0 under the centre panel (drawn) |
| PLAY | 0.3 | The smallest layer gap the checks accept (eccentric discs over the next level's rockers) |
| MIN_CLEAR | 0.5 | Smallest in-plane gap between parts that should not touch |
| MIN_WALL | 1.2 | Thinnest wall allowed |
| SNUG | 0.25 per side | Keyed D sections: panel hubs on tubes and rods, eccentrics, gears, the knob and the detent cam on their shafts (the proven fit; 0.05 jammed) |
| END_PLAY | 0.3 | Snap lips past the face they click behind; up-stop play of the axes |
| TOUCH | 0.1 | Faces that rest on each other by gravity are modelled 0.1 apart (e.g. each spacer hub on the flange below) |

## Parts list

All STLs are in `stl/`, named `<NN>_<name>_x<qty + spares>.STL`. Material: PETG for all.
Bed face: the face that goes on the print bed (the STLs already stand that way).

| No. | STL file | Part | Qty (+spares) | Bed face | Infill |
|---|---|---|---|---|---|
| 01 | 01_top_plate_x1.STL | Top plate (deck) | 1 | Bottom face | 30 % |
| 02 | 02_mid_plate_x1.STL | Mid plate with 4 posts | 1 | Bottom face, posts up | 30 % |
| 03 | 03_floor_x1.STL | Floor with 5 posts | 1 | Bottom face, posts up | 30 % |
| 04 | 04_centre_panel_x1.STL | Centre panel (fixed), 60 mm, notched at both axes | 1 | Bottom face | 30 % |
| 05 | 05_panel_E_x1.STL | Panel E with hub (tube), 60 mm, far-corner notch | 1 | Face down, hub up | 30 % |
| 06 | 06_panel_W_x1.STL | Panel W with hub (tube), 60 mm, far-corner notch | 1 | Face down, hub up | 30 % |
| 07 | 07_panel_N_x1.STL | Panel N with hub (rod), 60 mm, far-corner notch | 1 | Face down, hub up | 30 % |
| 08 | 08_panel_S_x1.STL | Panel S with hub (rod), 60 mm, far-corner notch | 1 | Face down, hub up | 30 % |
| 11 | 11_tube_A_E_x1.STL | Tube A with rocker E | 1 | Upright, on the rocker | 100 % |
| 12 | 12_tube_B_W_x1.STL | Tube B with rocker W | 1 | Upright, on the rocker | 100 % |
| 13 | 13_rod_A_N_x1.STL | Rod A with rocker N | 1 | Lying on its D flat | 100 % |
| 14 | 14_rod_B_S_x1.STL | Rod B with rocker S | 1 | Lying on its D flat | 100 % |
| 21 | 21_shaft_x1.STL | Central shaft (Ø8 D, 63.0 long, no collar, no clip) | 1 | Lying on its print flat | 100 % |
| 22 | 22_ecc_E_x1.STL | Eccentric E (level 1), 1 dot, spacer hub | 1 | Flange down | 100 % |
| 23 | 23_ecc_W_x1.STL | Eccentric W (level 2), 2 dots, spacer hub | 1 | Flange down | 100 % |
| 24 | 24_ecc_N_x1.STL | Eccentric N (level 3), 3 dots, spacer hub | 1 | Flange down | 100 % |
| 25 | 25_ecc_S_x1.STL | Eccentric S (level 4), 4 dots | 1 | Flange down | 100 % |
| 26 | 26_link_E_x1.STL | Strap and link E | 1 | Top face down | 100 % |
| 27 | 27_link_W_x1.STL | Strap and link W | 1 | Top face down | 100 % |
| 28 | 28_link_N_x1.STL | Strap and link N | 1 | Top face down | 100 % |
| 29 | 29_link_S_x1.STL | Strap and link S | 1 | Top face down | 100 % |
| 31 | 31_gear_centre_x1.STL | Centre gear z60 m1.5, timing dot | 1 | Flat | 60 % |
| 32 | 32_gear_key_x1.STL | Key gear z30 m1.5, timing dot | 1 | Flat | 60 % |
| 33 | 33_key_shaft_x1.STL | Drive shaft with collar (knob to key gear) | 1 | Lying on its print flat | 100 % |
| 34 | 34_key_bracket_x1.STL | Key bracket with flexure detent | 1 | Bottom face | 60 % |
| 35 | 35_knob_x1.STL | Knob (fluted, Ø30) | 1 | Bottom face, clip slot up | 40 %, 4 walls |
| 36 | 36_cam_x1.STL | Detent cam | 1 | Flat | 100 % |
| 40 | 40_pin_g5p6_x19.STL | Snap pin Ø4, grip 5.6 | 17 (+2) | On its flat, split vertical | 100 % |
| 41 | 41_clip_x4.STL | U-clip for the rod tops and the knob | 3 (+1) | Flat | 100 % |
| 90-91 | 90_tolerance_coupon_x1.STL | Optional tolerance coupon bracketing the D-keyed hub fit (0.20 / 0.25 / 0.30): plate (60 %) and rod piece (100 %) in one job | 1 | Flat / rod piece on its D flat | see left |

The 17 pins: 4 deck to tall posts, 5 mid plate to floor posts, 2 key bracket, 2 centre panel, 4 rocker-to-link.

## Strength

Load cases (allowables 55 MPa along the layers, 30 MPa across; margin wanted 3):

1. **Knob jammed:** 10 N at the knob's rim (150 N·mm on the knob) with one panel blocked. All shaft torque goes into
   that panel's four-bar. Near the toggle the force gain would be endless, so it is capped by friction (mu 0.3).
   That gives 300 N·mm on the shaft, 91 N in the link and 1414 N·mm on the rocker.
2. **Panel push:** 2 N at a panel's far corner (84.9 mm from its axis), with the mechanism locked. For the panel
   root also 2 N pressed down on that corner.

| Part | Knob jammed: stress, margin | Panel push: stress, margin |
|---|---|---|
| Inner rod Ø6 in torsion (lying print) | 57.8 MPa, **x0.5** | 6.9 MPa, x4.3 |
| Tube Ø12 in torsion (upright print) | 7.9 MPa, x3.8 | 0.9 MPa, x31.6 |
| Rocker arm bending | 13.0 MPa, x4.2 | 1.6 MPa, x35.2 |
| Link compression | 4.6 MPa, x12.1 | 0.5 MPa, x101 |
| Link buckling | 91 N vs Euler 313 N, x3.4 | - |
| Snap pin shear (link to rocker) | 12.6 MPa, x4.4 | 1.5 MPa, x36.5 |
| Pin bearing in the link (2.2 long) | 10.3 MPa, x5.3 | 1.2 MPa, x44.3 |
| Rod D flat in the N / S hub | 88.4 MPa, **x0.6** | 10.6 MPa, x5.2 |
| Tube D flat in the E / W hub | 72.5 MPa, **x0.8** | 8.7 MPa, x6.3 |
| Panel root at its hub (quarter of the hub rim + the rib) | 21.4 MPa, x2.6 | 7.1 MPa, x7.7 (pressed down) |
| Central shaft Ø8 D in torsion (taken as Ø5.6) | 15.1 MPa, x2.0 | - |
| Drive shaft Ø8 D in torsion (taken as Ø6.0) | 6.1 MPa, x4.9 | - |
| Gear tooth (Lewis) | 2.5 MPa, x22.3 | - |
| Knob's D on the drive shaft (bearing on the flat, 17 mm) | 2.9 MPa, x18.8 | - |

**Honest summary.** The knob itself is now far from the weak point (x18.8; the key's blade was x3.4). In the
knob-jammed case the Ø6 rod (x0.5) and the hub D flats (x0.6 to 0.8) are below 1: they **can break if someone
forces a blocked knob**. The central shaft (x2.0) and the panel root (x2.6) are also under the wanted 3.
If a panel is blocked, **keep under about 1.7 N at the knob's rim** (margin 3 everywhere) and free the panel first.
Normal use is fine: nothing but friction resists the panels, turning needs well under 1 N, and every margin in
the panel-push case is above 4.
## Checks run

`check_motion.py` checks the design in pure Python (no SolidWorks) and writes `check_report.txt` / `.json`.
**Result of the 2026-12-13 run (the shorter central shaft): ALL PASS** (1552 s). Notes: the keyed joints' play (check 4) and the knob-jam strength above.

| # | Check | What it covers | Result |
|---|---|---|---|
| 1 | Kinematics | Each panel turns 0 to 90 deg steadily and back; lands exactly on the centre panel; crank and link in line at both locks; transmission angle; one knob turn per stroke | PASS: all 4 panels exactly 90 deg at shaft 180, steady both ways, land on the centre (error < 1e-14 mm), crank x link 0 at both locks; min transmission angle 42.9 deg; knob 360 deg per stroke |
| 2 | Clearances | 3-D, real parts, over a full shaft turn (4 deg steps, 0.5 deg through both locks): in-plane >= 0.5, layer gaps >= 0.3, bearings >= RUN - 0.06, resting faces >= TOUCH, detent preload as designed, gear teeth not overlapping | PASS: see the clearance line below |
| 2b | Settled gaps | The layer gaps again with every resting face closed (they are drawn 0.1 apart) and each printed height in the two stacks 0.1 off; a pinned-down part must keep 0.3 once settled and never close at the worst case; a part resting by gravity must not settle onto the other; self-test: the old shaft (0.4 drawn) must fail | PASS, 13 gaps: central shaft under the centre panel 1.00 drawn, 0.80 settled, +0.40 worst; eccentric stack under the deck 0.30 / 0.60 / +0.10; gears under the mid plate 0.40 / 0.40 / +0.20; the stacked panels can just touch at the worst case (0.00; they only rest by gravity, so they ride, not pinch). Self-test caught the old shaft (0.20 settled, -0.20 worst) |
| 3 | Gears | Backlash, no overlap through a tooth pitch, contact ratio | PASS: centre distance 67.43; closest tooth gap 0.095 mm; backlash 0.20 to 0.21 mm (design 0.25); contact ratio 1.72 |
| 4 | Keyed joints | Each keyed joint must lock (locking depth >= 1.0); how far it turns before it bears is reported, as drawn and as printed; self-test: a round bore must not hold the D | PASS: central shaft D 5.3 deg (~3.2 printed, depth 1.20); drive shaft D in the key gear, knob and cam 5.8 (~3.5, 1.00); rod D 6.9 (~4.1, 1.00; far corner +-10 mm, ~+-6 printed); tube D 4.6 (~2.8, 1.00; +-7, ~+-4); self-test OK |
| 5 | Detent | The cam's rim is whole outside its notch (the nose never drops off it); the nose sits in the notch at knob 0 deg; self-test: a cam cut by a print flat must fail | PASS: rim whole at r 9.45 outside +-57 deg; nose 0.40 into the rim, centred on the notch (0.0 deg off); self-test caught the old cam |
| 6 | Walls | Thinnest wall of every printed part (pins excluded: proven geometry), >= 1.2 | PASS: thinnest 1.20 (key bracket, clip), then 1.25 (floor, tube B, rod A) |
| 7 | Print rules | Edge treatments against the print orientation; overhang as printed: every flat underside must be bridged (both sides within 10 mm) or a ledge within 1 mm, nothing needs supports | PASS: 53 treated outlines, 0 break a rule; no treatment adds overhang; 0 unsupported area except the allowed pin-hole crescents in the plate post windows (1.4 / 5.8 / 12.2 mm2 on deck / mid plate / floor, allowed 6 / 12 / 15) |
| 8 | Snaps | Strain of the U-clip legs and the detent arm | PASS: U-clip legs 1.00 %; detent arm 0.96 % (4.2 N on the cam rim: a light click) |
| 9 | Strength | The two load cases above | Panel push all above x4.3; knob-jam: see the table (noted, not a fail) |
| 10 | Envelope | Swept size against the open panels' span (180), height 100 | PASS: 180 x 180 x 86 mm |
| 11 | Volumes | Each part's volume and mass; SolidWorks's volumes are compared with these | Done (e.g. deck ~60 g, mid plate ~66 g, floor ~58 g, centre gear ~22 g) |

**Clearance check:** 47 parts, 411 pairs overlap in height, 192 pairs come within reach over the turn: all 192
pass. The big panels pass each other and the other axis's column with at least 0.4 (layer gaps) and clear the
other axis's hub in their notches. Closest moving gaps: snap pins in their links 0.200 (running fit, needs 0.19); eccentric discs over the next
level's pins and rods 0.300 (layer gap, needs 0.29); strap rings on their eccentrics 0.236 (needs 0.19); rods in the
mid plate 0.238; gear teeth 0.097 at the closest; keyed fits 0.230 to 0.250, the U-clips in their rod grooves 0.041 (they snap on; needs 0.02). The only overlap is the
detent's designed 0.40 preload.

## SolidWorks build results

Built with SolidWorks 2027, hidden (see "SolidWorks 2027" below). **0 problems.** The shorter central shaft was
built on 2026-12-13 (0 failed features, volume within 0.02 %, STL 63.0 long). The assembly was re-mated and
re-saved with it and the checks below rerun; a fresh open of the saved assembly gives no load warnings, no failed
features and 44 healthy mates. A mouse drag on the knob in SolidWorks turns the whole mechanism.

| Check | Result |
|---|---|
| Parts | 31 part files (29 mechanism parts + 2 coupon pieces): 0 failed features, 1 body each, all saved with print-oriented STLs |
| Volumes vs design.py | every part within 1.5 % (worst: tube B 1.48 %, eccentrics 1.2 to 1.3 %, coupon 1.06 %; the rest under 0.8 %) |
| Edge treatments | 44 fillet/chamfer steps, all found their edges and built; the volume each removes matches design.py |
| Mates | 44 mates, 0 unhealthy; every component where design.py puts it (worst 0.0000 mm / 0.0000 deg) |
| Driven by the knob | an angle mate on the drive shaft driven so the central shaft goes 0 -> 360 deg in 3 deg steps (121 positions, the knob 2 full turns): 0 positions off, worst component 0.0000 mm / 0.0000 deg; panels N +90 / E -90 at shaft 180 |
| Save and reopen | 47/47 components matched, 44 mates healthy, worst 0.0000 mm / 0.0000 deg |
| Interference | 35 positions (every 15 deg plus fine steps through both locks at 0 and 180 deg): **0 unexpected**. The only interference is the detent nose's designed preload on the cam (key bracket / cam, at most 1.884 mm3, allowed 3) |
| Swept envelope | 180.0 x 180.0 x 86.2 mm (SolidWorks tessellation, 120 positions): the open panels' span; the base is 144 |

### SolidWorks 2027

The original build script was written for SolidWorks 2026. Under 2027 it crashed and hung, so this project's
`build_solidworks.py` adds fixes from an earlier project and two new ones:

- **From the earlier project:**
  - SolidWorks runs hidden, with graphics and feature-tree updates off while a part builds.
  - A fresh start gets 20 s to settle.
  - If SolidWorks dies, the build restarts only the copy it started itself and retries the part.
  - A part that already built cleanly and hasn't changed is kept.
  - The build refuses to run inside your own open SolidWorks unless you pass `--attach`.
- **Watchdog (new):** 2027 also hung once at 100 % of a core inside a COM call. After 5 minutes with no progress, the build ends its own SolidWorks and retries the step. This covers the interference pass too.
- **Edge sampling (new):** in 2027, `GetCurveParams2`'s parameter values no longer match `Evaluate2`. Bore-mouth arcs came back about 60 degrees out of place, so none of the D-bore chamfers found their edges. The build now samples each edge from the parameter `ReverseEvaluate` gives for its true start point, and checks the samples end on its true end point.

## Print settings

- **PETG**, 0.4 mm nozzle, 0.2 mm layers, **no supports**. The STLs are already turned to their bed face.
- **Infill:** 100 % for pins, clips, shafts, tubes, rods, the detent cam, links and eccentrics; the knob 40 %. Others as in the parts list
  (plates and panels 30 %, gears and key bracket 60 %). Use at least 3 to 4 walls (perimeters) so the keyed bores
  print solid. The panel hubs' walls are 2.4 mm thick (6 perimeters), so they print solid anyway. The gears at
  60 % with 4 walls are fine (tooth margin x22.3).
- **Tolerance coupon (optional)** (`90_tolerance_coupon_x1.STL`). Every keyed joint now uses the proven 0.25 per
  side, so you can skip it. If you want to confirm it, its holes bracket the fit: 1 notch = 0.20, 2 = 0.25 (the
  design), 3 = 0.30 per side.
  - The rod piece's D must slide into hole 2 by hand.
  - Free extra check: a U-clip must click onto the rod piece's groove and hold.
  - If hole 1 or 3 fits better, change the constant in `design.py` and rerun the scripts.
- **Colours** (house style):

  | Parts | Filament colour |
  |---|---|
  | Deck (top plate), strap links | Silver |
  | Mid plate, floor, eccentrics, gears, key bracket | Graphite (grey) |
  | Tubes, rods, shafts | Satin black |
  | Centre panel and 4 panels | Dark blue |
  | Knob, pins, clips | Signal red |

## Assembly

Full steps with pictures: `guide.pdf` (or `ASSEMBLY_GUIDE.md`). Build bottom-up, standing on the floor. Every part
fits only its own way. Short list:

1. Gears on the floor (line up the two timing dots)
2. Mid plate
3. Central shaft
4. Level 4: eccentric S, rod B
5. Level 3: eccentric N, rod A
6. Level 2: eccentric W, tube B
7. Level 1: eccentric E, tube A
8. Drive shaft, cam and bracket
9. Deck
10. Centre panel
11. Panels E and W
12. Panels N and S, clips
13. The knob and its clip (one full clockwise turn folds the panels; the next turn opens them)

## Files

| File | What it is |
|---|---|
| `design.py` | The single source of truth: fits, dimensions, part shapes, assembly order |
| `check_motion.py` | Pure-Python checks; writes `check_report.txt` and `check_report.json` |
| `build_solidworks.py` | Builds parts, STLs, the assembly with real mates, driven / interference / envelope checks, pictures; writes `build_report.json` |
| `make_guide.py` | Writes the print and assembly guide (`guide.html`, `guide.pdf`, `ASSEMBLY_GUIDE.md`) |
| `geom.py`, `pngio.py` | Geometry and picture helpers |
| `parts/` | SolidWorks parts (`.SLDPRT`), made by the build script; not in this repository |
| `stl/` | Print files |
| `renders/` | Part, assembly and step pictures |
| `PinwheelPrototype.SLDASM` | The assembly, made by the build script; not in this repository |
| `check_report.*`, `build_report.json` | Check and build results |
| `guide.*`, `ASSEMBLY_GUIDE.md` | Print and assembly guide |

To rerun everything after a change in `design.py`:

```
python check_motion.py
python build_solidworks.py
python make_guide.py
```

`python build_solidworks.py --only a,b` rebuilds only those parts; `--asm-only` reuses every part.
