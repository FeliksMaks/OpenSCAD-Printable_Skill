#!/usr/bin/env python3
"""Render an OpenSCAD file and prove it is one printable solid, from the files. Python 3.9+ standard library only.

    python check_scad.py model.scad [--max X,Y,Z] [--openscad PATH] [--no-png]

Prints a human summary and one JSON line starting with "CHECK ". Exit code 0 when ok, 1 when there are problems,
2 when OpenSCAD could not render. "ok" means: no OpenSCAD ERROR (an ERROR means a part was DROPPED even though
OpenSCAD exits with 0), one connected piece, watertight (every edge shared by exactly two triangles), sits on z = 0,
and inside the size limit. Then look at the PNG: numbers do not show a part on the wrong side.
"""
import argparse, json, os, platform, re, shutil, struct, subprocess, sys


def find_openscad(explicit=None):
    cands = [explicit, os.environ.get("OPENSCAD"), shutil.which("openscad"), shutil.which("openscad.com")]
    if platform.system() == "Windows":
        for pf in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
            cands += [os.path.join(pf, "OpenSCAD", "openscad.com"), os.path.join(pf, "OpenSCAD (Nightly)", "openscad.com")]
    elif platform.system() == "Darwin":
        cands += ["/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def read_stl(path):
    """triangles as lists of three (x, y, z) tuples; ASCII or binary STL"""
    data = open(path, "rb").read()
    tris = []
    if data[:5] == b"solid" and b"facet" in data[:1024]:
        pts = re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", data)
        v = [(float(a), float(b), float(c)) for a, b, c in pts]
        tris = [v[i:i + 3] for i in range(0, len(v) - len(v) % 3, 3)]
    else:
        n = struct.unpack_from("<I", data, 80)[0]
        for i in range(n):
            f = struct.unpack_from("<12f", data, 84 + 50 * i)
            tris.append([f[3:6], f[6:9], f[9:12]])
    return tris


def analyse(tris, tol=1e-4):
    key = lambda p: (round(p[0] / tol), round(p[1] / tol), round(p[2] / tol))
    ids, pts, faces = {}, [], []
    for t in tris:
        f = []
        for p in t:
            k = key(p)
            if k not in ids:
                ids[k] = len(pts); pts.append(p)
            f.append(ids[k])
        if len(set(f)) == 3:
            faces.append(f)
    edges = {}
    for f in faces:
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            e = (a, b) if a < b else (b, a)
            edges[e] = edges.get(e, 0) + 1
    parent = list(range(len(pts)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for f in faces:
        r0 = find(f[0])
        for v in f[1:]:
            r = find(v)
            if r != r0:
                parent[r] = r0
    comps = {}
    for f in faces:
        r = find(f[0]); c = comps.setdefault(r, [0, 1e30, -1e30])
        c[0] += 1
        for v in f:
            c[1] = min(c[1], pts[v][2]); c[2] = max(c[2], pts[v][2])
    vol = 0.0
    for f in faces:
        (x1, y1, z1), (x2, y2, z2), (x3, y3, z3) = (pts[i] for i in f)
        vol += (x1 * (y2 * z3 - y3 * z2) - x2 * (y1 * z3 - y3 * z1) + x3 * (y1 * z2 - y2 * z1)) / 6.0
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; zs = [p[2] for p in pts]
    return {
        "triangles": len(faces),
        "bbox_mm": [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)] if pts else None,
        "min_z_mm": round(min(zs), 3) if pts else None,
        "boundary_edges": sum(1 for c in edges.values() if c == 1),
        "non_manifold_edges": sum(1 for c in edges.values() if c > 2),
        "watertight": bool(edges) and all(c == 2 for c in edges.values()),
        "volume_mm3": round(abs(vol), 1),
        "pieces": [{"triangles": c[0], "z_mm": [round(c[1], 2), round(c[2], 2)]} for c in sorted(comps.values(), key=lambda c: -c[0])],
    }


def run(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scad"); ap.add_argument("--max", default="", help="size limit X,Y,Z in mm")
    ap.add_argument("--openscad"); ap.add_argument("--no-png", action="store_true")
    a = ap.parse_args(argv)
    exe = find_openscad(a.openscad)
    r = {"scad": a.scad, "problems": [], "ok": False}
    if not exe:
        r["problems"].append("OpenSCAD not found: install it, put it on PATH, or pass --openscad / set OPENSCAD.")
        print("CHECK " + json.dumps(r)); return r
    base = os.path.splitext(os.path.abspath(a.scad))[0]
    stl = base + ".stl"
    if os.path.exists(stl): os.remove(stl)
    p = subprocess.run([exe, "-o", stl, a.scad], capture_output=True, text=True, errors="replace")
    log = p.stdout + p.stderr
    r["errors"] = re.findall(r"ERROR:[^\n]*", log)
    r["warnings"] = [w for w in re.findall(r"WARNING:[^\n]*", log)][:8]
    m = re.search(r"Volumes:\s*(\d+)", log); r["volumes"] = int(m.group(1)) if m else None
    for e in r["errors"]:
        r["problems"].append(f"OpenSCAD {e} - the part that failed was DROPPED from the result (exit code was {p.returncode}).")
    if any("2-manifold" in w for w in r["warnings"]):
        r["problems"].append("Not a valid 2-manifold: parts only touch each other; overlap them by 0.5-1 mm.")
    if p.returncode or not os.path.exists(stl):
        r["problems"].append("OpenSCAD failed to render:\n" + log[-1500:])
        print("CHECK " + json.dumps(r)); return r
    info = analyse(read_stl(stl))
    r.update(info); r["stl"] = stl
    if len(info["pieces"]) > 1:
        r["problems"].append(f"{len(info['pieces'])} separate pieces {info['pieces']}: everything must be one connected solid "
                             "(overlap every part with its neighbour; a piece whose z range starts above 0 floats).")
    if not info["watertight"]:
        r["problems"].append(f"Not watertight: {info['boundary_edges']} open and {info['non_manifold_edges']} non-manifold edges.")
    if info["min_z_mm"] is not None and abs(info["min_z_mm"]) > 0.01:
        r["problems"].append(f"Lowest point is z = {info['min_z_mm']} mm: the model must sit on z = 0.")
    if a.max and info["bbox_mm"]:
        lim = [float(x) for x in a.max.split(",")]
        if any(b > l + 0.5 for b, l in zip(info["bbox_mm"], lim)):
            r["problems"].append(f"Size {info['bbox_mm']} mm is over the limit {lim} mm (x, y, z).")
    if not a.no_png:
        png = base + ".png"
        subprocess.run([exe, "-o", png, "--imgsize=900,700", "--viewall", "--autocenter", "--colorscheme=Tomorrow", a.scad],
                       capture_output=True)
        if os.path.exists(png): r["preview"] = png
    r["ok"] = not r["problems"]
    print(f"{'OK' if r['ok'] else 'PROBLEMS'}: bbox {info['bbox_mm']} mm, {len(info['pieces'])} piece(s), "
          f"watertight {info['watertight']}, min z {info['min_z_mm']}")
    for pr in r["problems"]: print(" -", pr.splitlines()[0])
    print("CHECK " + json.dumps(r))
    return r


if __name__ == "__main__":
    res = run()
    sys.exit(0 if res.get("ok") else (2 if not res.get("stl") else 1))
