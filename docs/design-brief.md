# Pinwheel Toggle Stacker: design brief

The brief this project started from. The goal: develop the concept into real, 3D-printable CAD, verify it with real dimensions, and improve it. The prototype differs in places; see [design notes](design-notes.md).

## The problem
- 5 square solar panels: 1 fixed in the centre, 4 outer panels (N, E, S, W) in a plus/cross layout during the day.
- At night the 4 outer panels must stack on top of the centre panel. In the morning they go back out.
- Goals: 1 motor, panels locked against wind at both ends, easy to 3D print, few supports to the ground.
- Existing prototype: aluminium base plate, printed panels with tabs and pins at the panel edge midpoints. That pin layout forces one-at-a-time motion (see "Why the old layout fails").

## Units
Everything below is normalised by **d** = the old pin spacing = half the distance from the centre to an open panel's centre.
- Open panel centres: N (0, 2d), E (2d, 0), S (0, −2d), W (−2d, 0).
- Panel side from the prototype photo ≈ 1.13 d (half side h = 0.565 d).

## The design

### 1. Twin diagonal pivot axes (pinwheel)
- Axis A at (d, d) carries N and E. Axis B at (−d, −d) carries S and W.
- Each panel rotates **90°** about its axis and lands exactly on the centre:
  - N: +90° (CCW) about A. E: −90° (CW) about A.
  - S: +90° (CCW) about B. W: −90° (CW) about B.
- The two panels on one axis counter-rotate, so each axis is coaxial: an outer tube (lower panel) over an inner rod (upper panel).
- Stack levels used in the concept model (bottom → top): centre panel, E = L1, W = L2, N = L3, S = L4. Any order works.
- Each panel attaches to its axis with a short tab from its inner corner (corner nearest the axis, ≈ 0.615 d long).

**Why it doesn't collide (verified):**
- A panel's farthest reach from its own axis is 2.21 d; the other axis is 2.83 d away, so no panel ever crosses the other pair's support.
- No panel ever comes within 0.615 d of its own axis.
- So supports never pass through another panel's swept area, at any angle and any timing. **All 4 panels can move at the same time.**

### 2. Toggle-lock eccentric drive (1 motor)
- Motor shaft at the centre O, under the base plate. It carries 4 eccentrics (offset discs), one per panel, each on its own level.
- Each eccentric drives a crank-rocker four-bar: eccentric (crank) → strap and link (coupler) → rocker arm on that panel's axis.
- Link lengths (closed form):
  - ground g = √2 · d ≈ 1.414 d (O to axis)
  - crank (eccentric offset) a = (√3 − 1)/2 · d ≈ 0.366 d
  - coupler b = (√3 + 1)/2 · d ≈ 1.366 d
  - rocker c = (√6 − √2)/2 · d ≈ 0.518 d
  - b + a = √3 · d, b − a = d. Grashof crank-rocker. Rocker swing = exactly 90°.
- Eccentric phases at "open" (shaft angle 0): S 30°, W 60°, N 210°, E 240°.
- Rocker pin at open: on the line from O at angle 30° (N), 60° (E), 210° (S), 240° (W), at distance b − a = d from O. At closed it is on the same line at b + a = √3 d.
- The shaft turns 180° from open to closed, and the next 180° (same direction) reopens. One-way motor; stop every 180° (e.g. one magnet + hall sensor, or a cam + microswitch).
- **Dead-centre lock:** at both ends each eccentric and its link are collinear, so a wind load on a panel pushes along the link straight through the shaft centre. That gives zero torque on the motor, so the panels are locked with no power, brake or worm gear.
- Panel speed drops to zero at both ends (soft landing).
- Minimum transmission angle ≈ 42.9° (acceptable, > 40°).

### Verified numbers (from verify_pinwheel.py)
- All 4 panels: 0° → ±90°, monotonic, final centres exactly at (0, 0).
- Min gap panel edge → any shaft centre: 0.615 d (at the stacked end).
- Min distance link bar → its own axis: ≈ 0.35 d; → the other axis: ≈ 1.2 d.
- Crank × coupler cross product = 0 at both ends (dead-centre).

## Example size
For d = 150 mm (panel ≈ 170 mm): axes at 212 mm from centre, eccentric offset ≈ 55 mm, link ≈ 205 mm, rocker ≈ 78 mm. Eccentric discs ≈ 130 mm diameter (offset + shaft + wall). They fit under the centre panel.

## Parts (concept)
| Part | Qty | Notes |
|---|---|---|
| Base plate + 4 legs | 1 | Legs at the corners. Leg at (1.3, 1.3)d is clear of the rocker arms (they never point toward it). |
| Fixed centre panel + standoffs | 1 | |
| Panel with corner tab and hub | 4 | Printed. Tab from inner corner to axis. |
| Coaxial axis (tube over rod) | 2 | Metal: e.g. steel rod in brass/aluminium tube, bushings in the plate. |
| Eccentric disc | 4 | Printed, keyed to the motor shaft at the right phase (D-shaft or keyed). |
| Strap + link | 4 | Printed ring + bar. Strap ring encircles its eccentric. |
| Rocker arm | 4 | Printed, clamped/keyed to the tube or rod below the plate. |
| Motor shaft | 1 | Metal. |
| Gearmotor | 1 | Doesn't need to be self-locking. Size for mid-stroke wind torque. |

## Open items / what to do next
1. Measure the real prototype: panel side and thickness, d, plate size, height available under the plate.
2. Re-run verify_pinwheel.py with real dimensions (include shaft, tube and link widths as clearances).
3. Parametric CAD from one parameter file: panels with corner tabs, coaxial axes, eccentrics, straps and links, rockers, plate holes.
4. Lay out the 4 drive levels under the plate (order in the concept: E, W, N, S from top to bottom). Check each link only meets its own eccentric and rocker on its level, and the straps never hit the axes.
5. Motion study with collision detection for a full 360° shaft turn.
6. Wind load: torque about each axis mid-stroke, then size the motor. At the ends the toggle carries it.
7. Decide how to stop exactly at dead-centre: sensor every 180° plus a small over-travel tolerance check. Near dead-centre the back-drive torque is tiny, so gearbox friction holds it.
8. 3D-printing details: PETG, metal shafts, bushings, eccentric/strap clearance ~0.3 mm, print straps flat.
9. Export STLs and an assembly guide.

## Why the old layout fails (kept for the report)
With pins at the edge midpoints, every panel swings 180° and crosses a neighbouring pin. Each panel's support passes vertically through the lower levels, so simultaneous motion always collides: 0 of 384 combinations of stacking order and swing direction were clash-free, and even opposite pairs (N+S, W+E) collide. Moving the pins to the diagonal corners removes all crossings.

## Fallback design (if the pinwheel is rejected)
Keep the midpoint pins and move panels one at a time with a Geneva-style intermittent drive: 80° toothed sector on the centre gear (R ≈ 0.69 d, pivot gears r_p ≈ 0.31 d), lock disc with a notch, and double-concave locking plates on each pivot. See collision_check_midpoint.py.

## Related files
In [`concept/`](../concept):
- `verify_pinwheel.py`: kinematics + collision + dead-centre check for the pinwheel design.
- `pinwheel_model.html`: interactive three.js concept model (open in a browser).
- `collision_check_midpoint.py`: check for the old midpoint-pin layout (shows why simultaneous motion fails).
