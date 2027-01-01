"""Safe SolidWorks session helpers for driving SolidWorks from Python through COM (pywin32).

Import it from a build script (sys.path.insert(0, <this folder>); import sw_session as S) or run it:
    python sw_session.py status      # is SolidWorks running, its private memory, which documents are open
                                     # (never starts SolidWorks)

What it encodes (each learned the hard way):
  * late-bound COM exposes some members as methods and some as properties: prop() reads either
  * out-parameters need BYREF VARIANTs; "Nothing" callout arguments need a VT_DISPATCH None
  * MathUtility.CreateTransform / CreatePoint only work through InvokeTypes under late binding
  * every part window costs ~250 MB: load parts for an assembly with DocumentVisible(False, 1)
  * memory: stop (save first) once SolidWorks's private memory passes a limit (default 6000 MB)
  * close only the documents this script opened; quit SolidWorks only if this script started it
  * SolidWorks 2027 (see the cookbook's section 0): it crashes at random when visible, and sometimes hangs inside a
    COM call: connect() runs it hidden and lets a fresh start settle; guard_user_session(), quiet(), sw_died(),
    kill_mine(), restart() and Watchdog are the rest of the kit; edge_points() samples edges correctly in 2027
"""
import os
import subprocess
import sys
import threading
import time
import types

import numpy as np
import pythoncom
import pywintypes
import win32com.client

MM = 0.001                        # SolidWorks API lengths are metres
TEMPLATE_PART, TEMPLATE_ASM = 8, 9   # swDefaultTemplatePart / swDefaultTemplateAssembly
NOTHING = win32com.client.VARIANT(pythoncom.VT_DISPATCH, None)


def prop(obj, name):
    """read a COM member that late binding may expose either as a property or as a method"""
    v = getattr(obj, name)
    return v() if isinstance(v, types.MethodType) else v


def r8(values):
    """a SAFEARRAY of doubles (transforms, colours, points)"""
    return win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_R8, [float(v) for v in values])


def byref_i4(value=0):
    """an [out] long (OpenDoc6 errors/warnings, AddMate5 error); read .value afterwards"""
    return win32com.client.VARIANT(pythoncom.VT_BYREF | pythoncom.VT_I4, value)


def sw_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq SLDWORKS.exe"], capture_output=True).stdout
    return b"SLDWORKS.exe" in out


def sw_memory_mb():
    """SolidWorks's private memory in MB (0 when it isn't running)"""
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "(Get-Process SLDWORKS -ErrorAction SilentlyContinue | Measure-Object PrivateMemorySize64 -Sum).Sum"],
                         capture_output=True, text=True).stdout.strip()
    return int(float(out or 0) / 2 ** 20)


class MemoryLimit(Exception):
    pass


def memory_guard(where, limit_mb=6000):
    """call between heavy steps; raises MemoryLimit so the caller can save, close its documents and stop"""
    mb = sw_memory_mb()
    if mb > limit_mb:
        raise MemoryLimit(f"SolidWorks private memory {mb} MB at {where}")
    return mb


T0 = time.time()                  # when this script started: kill_mine() ends only SolidWorks started after it


def connect(visible=False, settle_s=20):
    """attach to SolidWorks, starting it if needed.  Returns (sw, started_here).  When it was already
    running, the user may have documents open: touch only what you open yourself.
    Hidden by default: SolidWorks 2027 crashes at random under COM while its window redraws; hidden builds
    haven't crashed, and SaveAs3 still writes .png renders.  A fresh start is given settle_s seconds: 2027 loads its
    start page and add-ins in the background, and driving it then is when it crashed most"""
    started_here = not sw_running()
    print("Starting SolidWorks" if started_here else
          "SolidWorks was already running: only documents this script opens will be closed")
    sw = win32com.client.Dispatch("SldWorks.Application")
    if started_here and settle_s:
        settle(sw, settle_s)
    sw.Visible = bool(visible) if started_here else True     # never hide the user's own session
    return sw, started_here


def sw_version(sw):
    """e.g. '35.0.0' (SolidWorks 2027 = 35, 2026 = 34)"""
    return str(prop(sw, "RevisionNumber"))


def settle(sw, seconds=20):
    time.sleep(seconds)
    try:
        prop(sw, "RevisionNumber")
    except Exception:
        pass


def guard_user_session(argv=None):
    """a long build inside the user's own SolidWorks can take their work down with it if SolidWorks crashes.
    Returns True (go on) when SolidWorks isn't running or --attach was passed; else prints why and returns False"""
    argv = sys.argv if argv is None else argv
    if sw_running() and "--attach" not in argv:
        print("SolidWorks is already running (your session): close it, or pass --attach to build inside it")
        return False
    return True


def quiet(m, on):
    """graphics updates and the feature tree off (on=True) while a script builds a document, back on before saving.
    2027 crashed mid-build with the part window redrawing after every feature"""
    for obj, name in ((lambda: m.ActiveView, "EnableGraphicsUpdate"), (lambda: m.FeatureManager, "EnableFeatureTree"),
                      (lambda: m.FeatureManager, "EnableFeatureTreeWindow")):
        try:
            setattr(obj(), name, not on)
        except Exception:
            pass


RPC_DEAD = (-2147023170, -2147023174, -2147417848, -2147023169, -2147220995)   # SolidWorks went away


def sw_died(e, watchdog=None):
    """True when an exception means SolidWorks is gone: an RPC error, or (after a Watchdog killed it) whatever
    late binding raised, often AttributeError 'SldWorks.Application.<member>'"""
    if isinstance(e, pywintypes.com_error) and e.args and e.args[0] in RPC_DEAD:
        return True
    return bool(watchdog is not None and watchdog.fired)


def kill_mine():
    """end only SolidWorks processes started after this script began (the one it launched), never an older one"""
    subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Get-Process SLDWORKS -ErrorAction SilentlyContinue | Where-Object { $_.StartTime -gt "
                    f"(Get-Date).AddSeconds(-{time.time() - T0 + 5:.0f}) }} | Stop-Process -Force"],
                   capture_output=True)


def restart(started_here, visible=False):
    """after a crash: end the SolidWorks this script started and start a fresh, settled, hidden one.  Refuses to
    touch a SolidWorks the user started.  Returns (sw, started_here); re-load your parts (load_parts_windowless)
    and redo the step that failed"""
    if started_here:
        kill_mine()
        time.sleep(5)
    elif sw_running():
        raise RuntimeError("SolidWorks (the user's own session) stopped responding: not restarting it")
    sw, started2 = connect(visible)
    sw.SetUserPreferenceToggle(249, False)
    return sw, started_here or started2


class Watchdog:
    """2027 has also hung at 100 % of a core inside a COM call that never returns (once in an interference pass),
    which blocks the script for ever.  Call beat() whenever the build makes progress (e.g. from its log function and
    before each feature / position); after `limit` s without one, kill_mine() ends the script's own SolidWorks so the
    call fails, `fired` is set, and the caller's retry (sw_died(e, wd)) restarts.  Only arm it when started_here"""

    def __init__(self, limit=300.0, log=print):
        self.limit, self.log, self.fired, self.last = limit, log, False, time.time()
        threading.Thread(target=self._run, daemon=True).start()

    def beat(self):
        self.last = time.time()

    def _run(self):
        while True:
            time.sleep(10)
            if time.time() - self.last > self.limit:
                self.log(f"  WATCHDOG: no progress for {self.limit:.0f} s: ending the SolidWorks this script started")
                self.fired = True
                kill_mine()
                self.last = time.time()


def edge_points(e, n=7):
    """n points (metres, n x 3 array) along a body edge.  SolidWorks 2027: GetCurveParams2's start / end points and
    its parameter span are right, but its parameter values no longer match Evaluate2 on GetCurve (a bore-mouth arc
    sampled from them landed 60 deg round, a flat 4 mm along its line; edges parallel to an axis came out right, so
    tests on simple parts still passed).  Start at ReverseEvaluate(start point) instead, and keep the samples only
    when they end on the true end point"""
    c = prop(e, "GetCurve")
    cp = prop(e, "GetCurveParams2")
    ps, pe, span = np.array(cp[0:3]), np.array(cp[3:6]), cp[7] - cp[6]

    def run(t, sgn):
        return np.array([c.Evaluate2(t + sgn * span * k / (n - 1), 0)[:3] for k in range(n)])

    def fits(p):
        return np.linalg.norm(p[0] - ps) < 1e-7 and np.linalg.norm(p[-1] - pe) < 1e-7
    cands = [(cp[6], 1.0)]
    try:
        ts = c.ReverseEvaluate(*ps)
        cands += [(ts, 1.0), (ts, -1.0)]
    except Exception:
        pass
    for t, sgn in cands:
        p = run(t, sgn)
        if fits(p):
            return p
    if prop(c, "IsLine"):
        return np.array([ps + (pe - ps) * k / (n - 1) for k in range(n)])
    return run(cp[6], 1.0)              # nothing fits: points no edge test will accept


def open_documents(sw):
    """[(title, path, unsaved changes?)] of every open document"""
    out = []
    for d in list(prop(sw, "GetDocuments") or []):
        out.append((prop(d, "GetTitle"), prop(d, "GetPathName"), bool(prop(d, "GetSaveFlag"))))
    return out


def open_doc(sw, path, doc_type, silent_readonly=False):
    """doc_type: 1 part, 2 assembly, 3 drawing.  Returns the ModelDoc2 (None on failure) and the error code"""
    e, w = byref_i4(), byref_i4()
    options = (1 | 2) if silent_readonly else 1           # swOpenDocOptions_Silent (| ReadOnly)
    m = sw.OpenDoc6(path, doc_type, options, "", e, w)
    return m, e.value


def load_parts_windowless(sw, paths):
    """AddComponent5 needs each part in memory.  Opening them with windows costs ~250 MB apiece, which once
    took an assembly build past 6 GB; with DocumentVisible(False, 1) they load without windows"""
    sw.DocumentVisible(False, 1)
    try:
        for path in sorted(paths):
            if sw.GetOpenDocumentByName(path) is None:
                open_doc(sw, path, 1)
    finally:
        sw.DocumentVisible(True, 1)


def close_mine(sw, my_paths, my_titles=()):
    """close the documents this script opened (by path, plus unsaved new documents by title); nothing else"""
    mine = {os.path.normcase(p) for p in my_paths}
    for d in list(prop(sw, "GetDocuments") or []):
        path, title = prop(d, "GetPathName"), prop(d, "GetTitle")
        if (path and os.path.normcase(path) in mine) or title in my_titles:
            sw.CloseDoc(title)


def quit_if_mine(sw, started_here):
    """quit SolidWorks only if this script started it and no document is open in it"""
    if started_here and not list(prop(sw, "GetDocuments") or []):
        sw.ExitApp()
        # ExitApp returns before the process has gone; a script run right after would see SolidWorks "already
        # running" (guard_user_session refuses, connect attaches to a dying one).  Wait for it, up to 60 s
        for _ in range(60):
            if not sw_running():
                break
            time.sleep(1)
        return True
    return False


def make_transform(sw, data16):
    """IMathTransform from 16 numbers: 3x3 rotation (rows = the component's x, y, z axes in the assembly),
    translation (m), scale, 3 unused.  CreateTransform only works through InvokeTypes when late-bound"""
    mu = prop(sw, "GetMathUtility")._oleobj_
    raw = mu.InvokeTypes(mu.GetIDsOfNames("CreateTransform"), 0, 1, (9, 0), ((12, 1),), r8(data16))
    return win32com.client.Dispatch(raw)


def status():
    """read-only report; never starts SolidWorks"""
    if not sw_running():
        print("SolidWorks is not running.")
        return
    print(f"SolidWorks is running, private memory {sw_memory_mb()} MB")
    sw = win32com.client.GetActiveObject("SldWorks.Application")
    docs = open_documents(sw)
    print(f"{len(docs)} document(s) open" + (":" if docs else ""))
    for title, path, dirty in docs:
        print(f"  {'UNSAVED ' if dirty else ''}{title}  {path or '(never saved)'}")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "status":
        status()
    else:
        print(__doc__)
