"""5-second clip of the prototype working: the knob turns once to fold the four panels onto the centre panel, then
once more to open them.  Frames are SolidWorks renders (hidden, SolidWorks 2027-safe), every part placed where
design.py puts it at that shaft angle; they are stitched into renders/pinwheel_working.mp4 (H.264, through the
imageio-ffmpeg package's own ffmpeg) and renders/pinwheel_working.gif (Pillow).

    python make_video.py                (parts must be built: build_solidworks.py)
    python make_video.py --encode-only  (reuse the last rendered frames: no SolidWorks)
"""
import os
import shutil
import sys
import time

from PIL import Image

import build_solidworks as B
import design as D
import pngio

S, prop = B.S, B.prop
HERE = os.path.dirname(os.path.abspath(__file__))
FRAMES = os.path.join(os.environ.get("TEMP", HERE), "pinwheel_frames")
OUT = os.path.join(HERE, "renders", "pinwheel_working.gif")
OUT_MP4 = os.path.join(HERE, "renders", "pinwheel_working.mp4")
FPS = 25
HOLD, MOVE = 8, 54                   # frames: pause at each lock, then one knob turn (shaft 180 deg)
WIDTH = 720                          # output width in pixels


def thetas():
    """shaft angles for 125 frames: open pause, fold (knob at a steady speed), closed pause, open"""
    out = [0.0] * HOLD
    out += [180.0 * k / MOVE for k in range(1, MOVE + 1)]
    out += [180.0] * HOLD
    out += [180.0 + 180.0 * k / (MOVE + 1) for k in range(1, MOVE + 2)]
    return out


def render_frames(t0):
    """SolidWorks frames, one per entry of thetas(); returns their paths"""
    if not S.guard_user_session():
        return None
    P, I = D.build()
    shutil.rmtree(FRAMES, ignore_errors=True)
    os.makedirs(FRAMES)
    sw, started = S.connect()
    wd = S.Watchdog(300) if started else None
    my_docs = []
    try:
        paths = sorted({B.part_path(i.part) for i in I})
        S.load_parts_windowless(sw, paths)
        my_docs += paths
        T = B.Assembly(sw, I, mates=False)
        m = T.m
        # one fixed camera for every frame: isometric, fitted to the open pose with a margin for the swing
        m.Extension.SetUserPreferenceToggle(198, 0, True)
        try:
            m.Extension.HideFeatureManager(True)
        except Exception:
            pass
        m.ActiveView.DisplayMode = 5
        B.no_floor_shadow(m)
        T.place(0.0, groups=set(D.GROUPS_MOVING))
        m.ShowNamedView2("*Isometric", -1)
        prop(m, "ViewZoomtofit2")
        m.ActiveView.ZoomByFactor(0.92)
        th = thetas()
        raw = []
        for k, a in enumerate(th):
            if wd:
                wd.beat()
            f = os.path.join(FRAMES, f"f{k:03d}.png")
            if k and a == th[k - 1]:
                shutil.copy(raw[-1], f)      # a pause: same picture
            else:
                T.place(a, groups=set(D.GROUPS_MOVING))
                prop(m, "GraphicsRedraw2")
                if m.SaveAs3(f, 0, 1) != 0:
                    raise RuntimeError(f"frame {k} not saved")
            raw.append(f)
            if k % 25 == 0:
                print(f"  frame {k + 1}/{len(th)} (shaft {a:.1f} deg), {time.time() - t0:.0f} s", flush=True)
        sw.CloseDoc(prop(m, "GetTitle"))
    finally:
        S.close_mine(sw, my_docs, B.MY_TITLES)
        S.quit_if_mine(sw, started)
    return raw


def encode(raw, t0):
    # one crop for all frames: the union of the model's boxes over the cycle (background found by flood fill)
    box = None
    for f in raw[::10] + [raw[HOLD + MOVE]]:
        w, h, ch, pix = pngio.read_png(f)
        x0, y0, x1, y1 = B.whiten(w, h, ch, pix)
        box = (x0, y0, x1, y1) if box is None else (min(box[0], x0), min(box[1], y0), max(box[2], x1), max(box[3], y1))
    mg = 16
    box = (max(0, box[0] - mg), max(0, box[1] - mg), min(w, box[2] + mg), min(h, box[3] + mg))
    frames = []
    for f in raw:
        im = Image.open(f).convert("RGB").crop(box)
        if im.width > WIDTH:
            im = im.resize((WIDTH, round(im.height * WIDTH / im.width)), Image.LANCZOS)
        frames.append(im)
    pal = frames[HOLD + MOVE // 2].quantize(colors=255, method=Image.MEDIANCUT)
    q = [fr.quantize(palette=pal, dither=Image.FLOYDSTEINBERG) for fr in frames]
    q[0].save(OUT, save_all=True, append_images=q[1:], duration=round(1000 / FPS), loop=0, optimize=True)
    print(f"{OUT}: {len(q)} frames, {len(q) / FPS:.1f} s at {FPS} fps, {frames[0].size[0]} x {frames[0].size[1]}, "
          f"{os.path.getsize(OUT) / 2 ** 20:.1f} MB")
    try:
        import imageio_ffmpeg
    except ImportError:
        print("no MP4: pip install imageio-ffmpeg")
        return
    w, h = frames[0].size
    w2, h2 = w - w % 2, h - h % 2                 # H.264 / yuv420p needs even sizes
    wr = imageio_ffmpeg.write_frames(OUT_MP4, (w2, h2), fps=FPS, codec="libx264", pix_fmt_out="yuv420p",
                                     quality=None, macro_block_size=2,
                                     output_params=["-crf", "18", "-preset", "slow", "-movflags", "+faststart"])
    wr.send(None)
    for fr in frames:
        wr.send(fr.crop((0, 0, w2, h2)).tobytes())
    wr.close()
    print(f"{OUT_MP4}: {len(frames)} frames, {len(frames) / FPS:.1f} s at {FPS} fps, {w2} x {h2}, "
          f"{os.path.getsize(OUT_MP4) / 2 ** 20:.2f} MB, {time.time() - t0:.0f} s")


def main():
    t0 = time.time()
    if "--encode-only" in sys.argv:
        raw = [os.path.join(FRAMES, f"f{k:03d}.png") for k in range(len(thetas()))]
        missing = [f for f in raw if not os.path.exists(f)]
        if missing:
            print(f"{len(missing)} frames missing in {FRAMES}: run without --encode-only")
            return 1
    else:
        raw = render_frames(t0)
        if raw is None:
            return 1
    encode(raw, t0)


if __name__ == "__main__":
    sys.exit(main())
