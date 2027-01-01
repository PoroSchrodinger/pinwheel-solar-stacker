# Pinwheel toggle drive - hand-knob prototype

d = 30 mm, about 180 x 180 x 86 mm, everything printed.

![open](renders/assembly_open.png) ![closed](renders/assembly_closed.png)

## Print table

| STL | Part | Qty | On the bed | Infill | Notes |
|---|---|---|---|---|---|
| 01_top_plate_x1.STL | Top plate (deck) | 1 | bottom face down | 30 % | prints on its bottom face; bosses and standoffs up; windows are 6.5 bridges |
| 02_mid_plate_x1.STL | Mid plate with 4 posts | 1 | bottom face down | 30 % | prints on its bottom face, posts up; the post windows are 6.5 bridges |
| 03_floor_x1.STL | Floor with 5 posts | 1 | bottom face down | 30 % | prints on its bottom face, posts up; the post windows are 6.5 bridges |
| 04_centre_panel_x1.STL | Centre panel (fixed) | 1 | bottom face down | 30 % | prints on its bottom face; two pins hold it on the standoffs (heads stay proud, 0.7 under E) |
| 05_panel_E_x1.STL | Panel E with hub (tube) | 1 | top face down (as drawn) | 30 % | prints face down; hub and rib up |
| 06_panel_W_x1.STL | Panel W with hub (tube) | 1 | top face down (as drawn) | 30 % | prints face down; hub and rib up |
| 07_panel_N_x1.STL | Panel N with hub (rod) | 1 | top face down (as drawn) | 30 % | prints face down; hub and rib up |
| 08_panel_S_x1.STL | Panel S with hub (rod) | 1 | top face down (as drawn) | 30 % | prints face down; hub and rib up |
| 11_tube_A_E_x1.STL | Tube A with rocker E | 1 | bottom face down | 100 % | prints upright on the rocker's bottom face; 100 % infill (it carries the panel's torque) |
| 12_tube_B_W_x1.STL | Tube B with rocker W | 1 | bottom face down | 100 % | prints upright on the rocker's bottom face; 100 % infill (it carries the panel's torque) |
| 13_rod_A_N_x1.STL | Rod A with rocker N | 1 | lying on its flat side | 100 % | prints lying on its D flat (layers along the rod), rocker flat on the bed; 100 % infill |
| 14_rod_B_S_x1.STL | Rod B with rocker S | 1 | lying on its flat side | 100 % | prints lying on its D flat (layers along the rod), rocker flat on the bed; 100 % infill |
| 21_shaft_x1.STL | Central shaft | 1 | lying on its flat side | 100 % | prints lying on its print flat; 100 % infill |
| 22_ecc_E_x1.STL | Eccentric E (level 1) | 1 | top face down (as drawn) | 100 % | prints flange down; 1 dot(s) under the disc mark the level; its keyway sets the phase |
| 23_ecc_W_x1.STL | Eccentric W (level 2) | 1 | top face down (as drawn) | 100 % | prints flange down; 2 dot(s) under the disc mark the level; its keyway sets the phase |
| 24_ecc_N_x1.STL | Eccentric N (level 3) | 1 | top face down (as drawn) | 100 % | prints flange down; 3 dot(s) under the disc mark the level; its keyway sets the phase |
| 25_ecc_S_x1.STL | Eccentric S (level 4) | 1 | top face down (as drawn) | 100 % | prints flange down; 4 dot(s) under the disc mark the level; its keyway sets the phase |
| 26_link_E_x1.STL | Strap and link E | 1 | top face down (as drawn) | 100 % | prints top face down, so the tail pocket opens upward; 100 % infill |
| 27_link_W_x1.STL | Strap and link W | 1 | top face down (as drawn) | 100 % | prints top face down, so the tail pocket opens upward; 100 % infill |
| 28_link_N_x1.STL | Strap and link N | 1 | top face down (as drawn) | 100 % | prints top face down, so the tail pocket opens upward; 100 % infill |
| 29_link_S_x1.STL | Strap and link S | 1 | top face down (as drawn) | 100 % | prints top face down, so the tail pocket opens upward; 100 % infill |
| 31_gear_centre_x1.STL | Centre gear z60 m1.5 | 1 | bottom face down | 60 % | prints flat; keyed on the central shaft's D |
| 32_gear_key_x1.STL | Key gear z30 m1.5 | 1 | bottom face down | 60 % | prints flat; keyed on the key shaft's D |
| 33_key_shaft_x1.STL | Drive shaft with collar | 1 | lying on its flat side | 100 % | prints lying on its print flat; 100 % infill |
| 34_key_bracket_x1.STL | Key bracket with flexure detent | 1 | bottom face down | 60 % | prints on its bottom face; the arm prints in the bed's plane (it flexes along the layers) |
| 35_knob_x1.STL | Knob (fluted, Ø30) | 1 | bottom face down | 40 % | prints on its bottom face, clip slot up; 4 walls, 40 % infill |
| 36_cam_x1.STL | Detent cam | 1 | bottom face down | 100 % | prints flat; slides down the drive shaft's D onto its collar (fits one way) |
| 40_pin_g5p6_x19.STL | Snap pin Ø4, grip 5.6 | 17 + 2 | lying on its flat side | 100 % | the proven snap pin; prints lying on its flat, split vertical |
| 41_clip_x4.STL | U-clip for the rod tops and the knob | 3 + 1 | bottom face down | 100 % | prints flat; push it on sideways over the groove until it clicks |

Optional: `90_tolerance_coupon_x1.STL` brackets the keyed-joint fit (0.20 / 0.25 / 0.30 mm per side; hole 2 is the design). PETG, 0.2 mm layers, no supports.

## Assembly

### 1. Gears on the floor

Put the big gear on the floor's middle boss and the small gear on the corner boss, timing dots up. Turn them until the two dots face each other across the mesh. Leave them there: this times the knob to the panels.

![step 1](renders/step_01.png)

### 2. Mid plate

Lower the mid plate onto the five floor posts (its bosses up) without turning the gears. Push a snap pin into each of the five holes over the posts until it clicks; the heads sit flush.

![step 2](renders/step_02.png)

### 3. Central shaft

Drop the central shaft through the mid plate's middle hole. Turn it slowly until its D drops into the big gear, then on into the floor pocket. Don't turn the gears doing it.

![step 3](renders/step_03.png)

### 4. Level 4: eccentric S, rod B

Slip strap S's ring over eccentric S (4 dots) from the dotted side, under its flange. Slide the pair down the shaft, dots down: the D fits one way only. Stand rod B (rocker S) in the mid plate's boss B. Swing the rocker over the strap's end and push a snap pin down through both until it clicks.

![step 4](renders/step_04.png)

### 5. Level 3: eccentric N, rod A

The same with eccentric N (3 dots) and strap N, and rod A (rocker N) in boss A. Pin rocker N to strap N.

![step 5](renders/step_05.png)

### 6. Level 2: eccentric W, tube B

Eccentric W (2 dots) with strap W down the shaft. Slide tube B (rocker W, collar up) down over rod B until it rests on the rod's collar. Pin rocker W to strap W.

![step 6](renders/step_06.png)

### 7. Level 1: eccentric E, tube A

Eccentric E (1 dot) with strap E down the shaft. Slide tube A (rocker E) down over rod A. Pin rocker E to strap E.

![step 7](renders/step_07.png)

### 8. Drive shaft, cam and bracket

Drop the drive shaft, foot first, through the key bracket until its collar sits on the bracket's floor. Slide the detent cam down the shaft's D onto the collar (it fits one way); the flexure arm clicks into its notch. Lower both through the mid plate's corner boss and turn the shaft until its D drops into the small gear and the floor pocket. The bracket can rest on the boss for now.

![step 8](renders/step_08.png)

### 9. Deck

Lower the deck over the central shaft, the drive shaft and the two tubes onto the four tall posts and pin it (4 pins). Lift the key bracket up under the deck's corner, turn it until its pin holes line up and pin it from the top (2 pins).

![step 9](renders/step_09.png)

### 10. Centre panel

Lay the centre panel on its two standoffs and pin it (2 pins, heads stay on top). It also keeps the central shaft from lifting.

![step 10](renders/step_10.png)

### 11. Panels E and W

Slide panel E's hub down onto tube A and panel W's onto tube B. The D only lets each go on pointing outward (open).

![step 11](renders/step_11.png)

### 12. Panels N and S, clips

Slide panel N's hub onto rod A and panel S's onto rod B, then push a U-clip sideways onto each rod's groove until it clicks.

![step 12](renders/step_12.png)

### 13. The knob

Slide the knob down the drive shaft's D (it fits one way) until it rests on the deck's boss. Push the third U-clip into the slot across the knob's top, open end first, until it clicks onto the shaft's groove. Turn the knob one full turn clockwise: the panels fold onto the centre panel and the detent clicks. Turn it again to open.

![step 13](renders/step_13.png)
