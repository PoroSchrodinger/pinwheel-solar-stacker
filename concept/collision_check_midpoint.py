"""2D swept-collision check for the solar panel stacker.

Model (top view, units normalised so d = centre-to-pin distance = 1):
- 4 outer panels on vertical pins at (0,+-d) and (+-d,0).
- Each panel swings 180 deg about its pin and lands on the centre.
- Panels sit on different levels; a panel's riser (vertical support at radius RR
  from its pin) passes through every lower level, so a clash = a higher panel's
  riser point lying inside a lower panel's square footprint.

Run:  python collision_check.py
Edit D, H, RR with real dimensions (keep the same units).
"""
import itertools
import numpy as np

D = 1.0      # centre-to-pin distance
H = 0.565    # half panel side (panel side = 2H)
RR = 0.405   # riser distance from pin (just inside the panel's inner edge at D-H)
MARGIN = 0.02

PINS = {  # name: (pin position, outward direction)
    "S": ((0, 1), (0, 1)),
    "W": ((-1, 0), (-1, 0)),
    "N": ((0, -1), (0, -1)),
    "E": ((1, 0), (1, 0)),
}


def yaw(v):
    return np.arctan2(-v[1], v[0])


def clashes(state, dirs, layer):
    """state: swing angle (deg) per panel. Returns list of (riser_owner, hit_panel)."""
    phi = {n: yaw(PINS[n][1]) + dirs[n] * np.radians(state[n]) for n in PINS}
    out = []
    for low in PINS:
        for high in PINS:
            if layer[high] <= layer[low]:
                continue
            r = np.array(PINS[high][0]) * D + RR * np.array([np.cos(phi[high]), -np.sin(phi[high])])
            c = np.array(PINS[low][0]) * D + D * np.array([np.cos(phi[low]), -np.sin(phi[low])])
            v = r - c
            u = v[0] * np.cos(phi[low]) - v[1] * np.sin(phi[low])
            w = v[0] * np.sin(phi[low]) + v[1] * np.cos(phi[low])
            if abs(u) < H + MARGIN and abs(w) < H + MARGIN:
                out.append((high, low))
    return out


def run(order, dirs, groups, steps=181):
    """groups: list of lists of panels that move together, in sequence."""
    layer = {n: i for i, n in enumerate(order)}
    state = {n: 0.0 for n in PINS}
    for g in groups:
        for deg in np.linspace(0, 180, steps):
            for n in g:
                state[n] = deg
            hit = clashes(state, dirs, layer)
            if hit:
                return False, (g, round(deg), hit)
    return True, None


if __name__ == "__main__":
    order = ["S", "W", "N", "E"]  # bottom layer first
    dirs = {n: 1 for n in PINS}

    ok, info = run(order, dirs, [[n] for n in order])
    print("Sequential S,W,N,E:", "CLEAR" if ok else f"CLASH {info}")

    ok, info = run(order, dirs, [order])
    print("All four at once:  ", "CLEAR" if ok else f"CLASH {info}")

    n_ok = 0
    for o in itertools.permutations(PINS):
        for dd in itertools.product([1, -1], repeat=4):
            if run(list(o), dict(zip(PINS, dd)), [list(o)])[0]:
                n_ok += 1
    print("Simultaneous combos without clash:", n_ok, "of", 24 * 16)
