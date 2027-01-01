"""Pinwheel prototype - print and assembly guide (guide.html -> guide.pdf through Edge headless, plus
ASSEMBLY_GUIDE.md).  Pictures come from build_solidworks.py (renders/), numbers from design.py, check_report.json and
build_report.json, so the guide always matches the model."""
import html
import json
import os
import subprocess
import time

import design as D

HERE = os.path.dirname(os.path.abspath(__file__))
REN = os.path.join(HERE, "renders")
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
BED_WORDS = {"zmin": "bottom face down", "zmax": "top face down (as drawn)", "ymin": "lying on its flat side",
             "ymax": "lying on its flat side", "upright": "lying on its flat side", "xmin": "on its side",
             "xmax": "on its side"}


def load(name):
    p = os.path.join(HERE, name)
    return json.load(open(p)) if os.path.exists(p) else {}


def print_rows(P, chk, bld):
    vols = chk.get("volumes", {})
    rows = []
    for p in P.values():
        if not p.printed or p.name in D.COUPON:
            continue
        b = bld.get("parts", {}).get(p.name, {})
        dims = b.get("stl_dims") or []
        rows.append(dict(file=f"{p.file}_x{p.qty + p.spares}.STL", title=p.title, qty=p.qty, spares=p.spares,
                         bed=BED_WORDS.get(p.bed, p.bed), infill=p.infill, material=p.material, notes=p.notes,
                         mass=vols.get(p.name, {}).get("mass", 0.0) * (p.qty + p.spares),
                         size=" x ".join(f"{d:.0f}" for d in dims) if dims else ""))
    return rows


def img(name, cls="pic"):
    p = os.path.join(REN, name)
    return f'<img class="{cls}" src="renders/{name}">' if os.path.exists(p) else f'<p class="missing">[{name}]</p>'


CSS = """
@page { size: A4; margin: 14mm 13mm; }
body { font: 10pt/1.42 'Segoe UI', Arial, sans-serif; color: #1d1f22; }
h1 { font-size: 21pt; margin: 0 0 2mm; letter-spacing: -0.3px; }
h2 { font-size: 13.5pt; margin: 7mm 0 2mm; border-bottom: 1.5px solid #1d1f22; padding-bottom: 1mm; }
h3 { font-size: 11pt; margin: 4mm 0 1mm; }
.sub { color: #5b6068; margin-bottom: 5mm; }
.accent { color: #d6211c; }
table { border-collapse: collapse; width: 100%; font-size: 8.4pt; margin: 2mm 0 3mm; }
th, td { border-bottom: 0.6px solid #c9ccd1; padding: 1.2mm 1.4mm; text-align: left; vertical-align: top; }
th { background: #eceef1; font-weight: 600; }
td.n { text-align: right; white-space: nowrap; }
.pic { max-width: 100%; max-height: 92mm; display: block; margin: 2mm auto; }
.two { display: flex; gap: 4mm; align-items: center; }
.two > div { flex: 1; text-align: center; font-size: 8.5pt; color: #5b6068; }
.two img { max-height: 70mm; max-width: 100%; }
.step { page-break-inside: avoid; display: flex; gap: 5mm; align-items: flex-start; margin: 3mm 0 4mm; }
.step .txt { flex: 1.05; }
.step .im { flex: 1; }
.step img { max-width: 100%; max-height: 78mm; }
.num { display: inline-block; background: #d6211c; color: #fff; border-radius: 50%; width: 6.5mm; height: 6.5mm;
       text-align: center; line-height: 6.5mm; font-weight: 700; margin-right: 2mm; }
.note { background: #f4f5f7; border-left: 3px solid #d6211c; padding: 2mm 3mm; margin: 2mm 0; }
.pb { page-break-before: always; }
.missing { color: #a00; }
"""


def main():
    P, I = D.build()
    chk, bld = load("check_report.json"), load("build_report.json")
    rows = print_rows(P, chk, bld)
    total = sum(r["mass"] for r in rows)
    st = chk.get("strength", {})
    env = (bld.get("assembly", {}).get("envelope") or chk.get("envelope") or {}).get("size", [0, 0, 0])
    h = [f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>Pinwheel prototype - guide</title>"
         f"<style>{CSS}</style></head><body>"]
    h.append("<h1>Pinwheel toggle drive <span class='accent'>&middot;</span> hand-knob prototype</h1>")
    h.append(f"<div class='sub'>d = {D.D_:g} mm &middot; about {env[0]:.0f} x {env[1]:.0f} x {env[2]:.0f} mm &middot; "
             f"everything printed, no metal &middot; {time.strftime('%Y-%m-%d')}</div>")
    h.append("<div class='two'><div>" + img("assembly_open.png") + "OPEN</div><div>" + img("assembly_closed.png")
             + "CLOSED (one knob turn later)</div></div>")
    h.append("<p>Turn the knob one full turn clockwise: the four panels swing 90&deg; each and land on the centre panel "
             "(stack, bottom to top: centre, E, W, N, S). One more turn opens them. At both ends every eccentric and "
             "its strap are in line through the shaft (toggle lock): pushing a panel can't turn the drive. A flexure "
             "clicks into the detent cam's notch there, and the slot across the knob's top points along the diagonal.</p>")
    h.append("<h2>1 &nbsp;Tolerance coupon (optional)</h2>")
    h.append(f"<p>Every keyed joint now uses your proven fit, {D.SNUG:.2f} mm per side (the first coupon showed that "
             f"0.05 jams in PETG). <b>90_tolerance_coupon_x1.STL</b> brackets it, if you want to confirm it first: "
             f"three holes, marked by 1 to 3 notches.</p><table><tr><th>Test</th><th>Good fit</th>"
             f"<th>If only hole 3 works / hole 1 works</th></tr>"
             f"<tr><td>rod piece's D in hub bores {D.SNUG - 0.05:.2f} / {D.SNUG:.2f} / {D.SNUG + 0.05:.2f} per side"
             f"</td><td>slides on by hand in hole 2</td><td>raise / lower <code>SNUG</code>"
             f"</td></tr><tr><td>a U-clip on the rod piece's groove (free extra check)</td><td>clicks on, holds</td>"
             f"<td>-</td></tr></table><p>Change the constant in <code>design.py</code> and rerun the scripts if the "
             f"coupon says so.</p>")
    h.append("<h2>2 &nbsp;Print table</h2><p>PETG everywhere (snap pins, clips and the detent flex; PLA would crack). "
             "0.4 mm nozzle, 0.2 mm layers, no supports, no brim needed. Every STL already stands on its bed face.</p>")
    h.append("<table><tr><th>STL</th><th>Part</th><th class='n'>Qty</th><th>On the bed</th><th class='n'>Infill</th>"
             "<th class='n'>Size mm</th><th class='n'>g</th><th>Notes</th></tr>")
    for r in rows:
        q = f"{r['qty']}" + (f" + {r['spares']}" if r["spares"] else "")
        h.append(f"<tr><td>{html.escape(r['file'])}</td><td>{html.escape(r['title'])}</td><td class='n'>{q}</td>"
                 f"<td>{r['bed']}</td><td class='n'>{r['infill']} %</td><td class='n'>{r['size']}</td>"
                 f"<td class='n'>{r['mass']:.0f}</td><td>{html.escape(r['notes'])}</td></tr>")
    h.append(f"<tr><th colspan='6'>Total, about</th><th class='n'>{total:.0f}</th><th></th></tr></table>")
    h.append("<div class='note'>Colours (house style): deck silver, frame and drive graphite / satin black, panels "
             "dark blue, the parts you handle - knob, pins, clips - signal red.</div>")
    h.append("<h2 class='pb'>3 &nbsp;Assembly</h2><p>Build it standing on the floor plate, from the bottom up. "
             "Every keyed part fits one way only, so nothing needs measuring. Push snap pins until they click; the "
             "heads end flush. To take a pin out, squeeze its split tail from below with pliers.</p>")
    for k, (title, names, text) in enumerate(D.ASSEMBLY_STEPS):
        parts = []
        for n in names:
            inst = [i for i in I if i.name == n][0]
            parts.append(inst.part.file)
        uniq = []
        for p in parts:
            if p not in uniq:
                uniq.append(p)
        lst = ", ".join(f"{u} x{parts.count(u)}" if parts.count(u) > 1 else u for u in uniq)
        h.append(f"<div class='step'><div class='txt'><h3><span class='num'>{k + 1}</span>{html.escape(title)}</h3>"
                 f"<p>{html.escape(text)}</p><p style='color:#5b6068;font-size:8.5pt'>Parts: {html.escape(lst)}</p>"
                 f"</div><div class='im'>{img(f'step_{k + 1:02d}.png')}</div></div>")
    h.append("<h2 class='pb'>4 &nbsp;Using it</h2>")
    h.append("<div class='two'><div>" + img("assembly_half.png") + "half way (shaft 90&deg;)</div><div>"
             + img("assembly_drive.png") + "the drive under the deck</div></div>")
    safe = st.get("safe_bow_N", 2.0)
    h.append(f"<ul><li>Turn the knob clockwise to fold, clockwise again to open. Each stroke is exactly one turn and "
             f"ends with a click, the clip slot pointing along the diagonal.</li><li>Normal turning needs well under "
             f"1 N at the knob's rim. <b>If a panel is blocked, don't force the knob:</b> above about {safe:.0f} N at "
             f"its rim (a light two-finger twist) the toggle "
             f"can twist a rod or round off a hub's D (the strength table in the README).</li><li>Pushing on a panel "
             f"in either locked position can't move the drive: that is the toggle lock.</li></ul>")
    if os.path.exists(os.path.join(REN, "assembly_below.png")):
        h.append("<h3>From below (floor hidden)</h3>" + img("assembly_below.png"))
    h.append("</body></html>")
    out = os.path.join(HERE, "guide.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(h))
    pdf = os.path.join(HERE, "guide.pdf")
    if os.path.exists(EDGE):
        subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={pdf}", "file:///" + out.replace("\\", "/")], capture_output=True, timeout=120)
        print("guide.pdf", os.path.exists(pdf))
    # Markdown copy
    md = [f"# Pinwheel toggle drive - hand-knob prototype\n", f"d = {D.D_:g} mm, about {env[0]:.0f} x {env[1]:.0f} x "
          f"{env[2]:.0f} mm, everything printed.\n", "![open](renders/assembly_open.png) ![closed](renders/assembly_closed.png)\n",
          "## Print table\n", "| STL | Part | Qty | On the bed | Infill | Notes |", "|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['file']} | {r['title']} | {r['qty']}{' + ' + str(r['spares']) if r['spares'] else ''} | "
                  f"{r['bed']} | {r['infill']} % | {r['notes']} |")
    md.append(f"\nOptional: `90_tolerance_coupon_x1.STL` brackets the keyed-joint fit ({D.SNUG - 0.05:.2f} / {D.SNUG:.2f} / {D.SNUG + 0.05:.2f} mm per side; hole 2 is the design). PETG, 0.2 mm layers, no supports.\n")
    md.append("## Assembly\n")
    for k, (title, names, text) in enumerate(D.ASSEMBLY_STEPS):
        md.append(f"### {k + 1}. {title}\n\n{text}\n\n![step {k + 1}](renders/step_{k + 1:02d}.png)\n")
    with open(os.path.join(HERE, "ASSEMBLY_GUIDE.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(md))
    print("guide.html, ASSEMBLY_GUIDE.md written")


if __name__ == "__main__":
    main()
