# Earlier concept: one panel at a time (not built)

The first concept, kept for reference. It was replaced by the [pinwheel design](design-brief.md), which moves all four panels together.

## The problem
- 5 square solar panels. 1 fixed in the centre, 4 outer panels on vertical pins.
- Daytime: the 4 outer panels sit N, S, E and W of the centre panel (plus/cross layout), all exposed to the sun.
- Night: each outer panel swings 180° about its pin, in the horizontal plane, and stacks on top of the centre panel.
- Pin position: halfway between the panel's open centre and the centre panel's centre. That is why each panel turns exactly 180° and lands on the centre.
- Prototype exists: aluminium base plate, printed panels with tabs, pins at the tab holes.
- Constraint: 1 motor (2 at most).

## Key findings (already verified numerically)
1. **All 4 panels moving at the same time always collides.** Panels sit on different levels, but each panel's riser (the vertical support from hub level up to its own level) passes through every lower level. Lower panels sweep through those risers mid-swing.
   - Checked: all 24 stacking orders × 16 swing-direction combinations × a 15×15 grid of riser positions on the panel. No clash-free solution.
   - Opposite pairs moving together (S+N or W+E) also always collide.
2. **One panel at a time works.** With the riser at the panel's inner edge (r ≈ 0.405 d from the pin) and the tab at hub level below all panels, sequential motion has no clashes in any swing direction.
   - Night: stack bottom layer first. Morning: unstack in reverse (top layer first).
3. A fully toothed middle gear (or 4 arms/arcs spaced 90° apart) forces simultaneous motion, so it collides. Rejected.

## Chosen design: intermittent (Geneva-style) drive, 1 motor
All drive parts hang under the base plate.

| Part | Qty | Notes |
|---|---|---|
| Middle drive part (printed) | 1 | 80° toothed sector on top + lock disc underneath, one piece. On the centre shaft. |
| Pivot part (printed) | 4 | Spur gear on top + double-concave locking plate underneath, one piece. Keyed to pivot shaft. |
| Panel arm (printed) | 4 | Low tab at hub level → riser at panel inner edge → panel mount at that panel's layer. |
| Shafts (metal, 6–8 mm) | 5 | 1 centre + 4 pivots. |
| Bearings (608 or printed bushings) | 5 | Pressed into base plate / motor mount. |
| Worm gearmotor | 1 | Self-locking (single-start, lead angle < ~5°). Drives centre shaft. |
| Base plate + 4 legs | 1 | Existing aluminium plate. Legs tall enough to clear the motor. |

### Geometry (normalised: d = centre-to-pin distance = 1)
- Panel side ≈ 1.13 d (measured from prototype photo: pin ~370 px from centre, panel ~420 px).
- Middle sector pitch radius R, pivot gear pitch radius r_p, sector angle α = 80°:
  - R·α = π·r_p (sector turns pivot gear 180°)
  - R + r_p = d
  - → R ≈ 0.69 d, r_p ≈ 0.31 d
- Pivot gears: even tooth count so teeth realign after each half turn.
- Engagement windows (motor angle): panel k (k = 0..3) moves during [90k + 5°, 90k + 85°]. Order S, W, N, E. Total motor travel ≈ 360°.
- Stack layers: centre panel, then L1..L4 above it, each layer = panel thickness + ~5 mm air gap.
- Riser at r ≈ 0.405 d from pin (just inside the panel's inner edge at 0.435 d).

### Locking
- Lock disc: round rim of radius ≈ 0.8 d with a shallow notch aligned with the toothed sector.
- Each locking plate has a concave arc at both ends (radius ≈ lock-rim radius + clearance), so it locks in both the open (0°) and the stacked (180°) position.
- Idle panels are held by the lock rim. The moving panel is held by the gear mesh and the self-locking worm. No panel is ever free.
- Optional: spring-loaded detents at 0° and 180° to take up gear backlash in wind.

## 3D-printing guidance
- Material: PETG (PLA softens in strong sun).
- Gear module ≥ 1.5–2 for FDM.
- Clearances: ~0.3 mm gear backlash, 0.2–0.3 mm shaft holes.
- Print gear+lock parts gear-side down; the drive part lock-disc-side down (no supports). Print arms on their side.
- Metal shafts, not printed.

## Motor sizing notes
- Horizontal swing: no lifting against gravity. Load = bearing friction + inertia + **wind** (dominant).
- Size from wind torque on one panel about its pin. The sector multiplies torque by R/r_p ≈ 2.2.
- A small worm gearmotor (a few N·m, a few rpm) is likely enough for the prototype. Confirm once panel area and design wind speed are known.

## Open items / what to do next
1. Get real dimensions: panel size, panel thickness, pin distance d, base plate size, available height under the plate.
2. Build parametric CAD (one parameter file) for: drive part, pivot part, panel arm, base plate holes.
3. Design the lock disc notch and locking-plate concave ends precisely. Verify they unlock exactly while the sector meshes, and lock again after.
4. Run a motion study / swept-volume check with collision detection for the full night and morning cycle. Pay most attention to risers vs. other panels.
5. Check gear mesh (centre distance, tooth count, backlash) and that sector entry/exit doesn't jam.
6. Size the motor from wind load.
7. Export STLs and an assembly guide.

## Related files
In [`concept/`](../concept):
- `collision_check_midpoint.py`: 2D swept-collision check (risers vs. lower panels) for sequential and simultaneous motion. Re-run it with real dimensions.
- `geneva_model.html`: interactive three.js concept model (open in a browser). Heights exaggerated, teeth simplified.
