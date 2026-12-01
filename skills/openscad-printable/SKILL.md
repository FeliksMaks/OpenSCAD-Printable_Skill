---
name: openscad-printable
description: Model objects for FDM 3D printing in OpenSCAD so they come out as ONE closed solid that prints upright WITHOUT supports, then prove it from the files (render, watertight, one piece, size, no silently dropped parts) and fix from the checker's report. Use when asked to design a printable part or object, to turn a photo, sketch or description into a 3D model, to write or fix OpenSCAD code, or to have any LLM (local or hosted) write and iterate OpenSCAD.
---

# Printable OpenSCAD: one solid, no supports, proven from the files

Works with any agent that can run a shell, and with any model through `scripts/llm_loop.py`. Needs OpenSCAD (2021.01
or newer) and Python 3.9+ (standard library only).

## 1. Turn the request into a spec before writing code

Write down, in mm: overall size limits (x, y, z), each part with its size and position, wall and floor thickness,
which side faces which, and how parts join. From a photo, estimate proportions and pick sizes that fit the limits.
Decide every open choice now (orientation, which side a handle goes, how a ring is attached); a model that has to
choose while coding tends to go back and forth.

## 2. The rules (write the program to these from the start)

1. **Geometry lives in modules, never in variables.** `dish = difference() {...};` is a syntax error. Write
   `module dish() { difference() {...} }` and call `dish();`.
2. **One solid.** Finish with one top-level `union() { ... }`. Every part must OVERLAP its neighbour by 0.5-1 mm;
   touching faces or edges give "not a valid 2-manifold" or a loose second piece.
3. **No overhang flatter than 45 degrees** (from vertical; slicers print up to 45 without support):
   - A base that widens upwards: radius may grow at most 1 mm per 1 mm of height (`cylinder(h = 12, d1 = 40, d2 = 64)`
     is exactly 45 degrees). Never a flat shelf sticking out over air.
   - Roofs and domes over a hollow: a cone or pointed (ogive) top whose INSIDE also rises at >= 45 degrees. A flat or
     hemispherical ceiling over a hollow needs support.
   - Holes through vertical or sloped walls: **teardrops** (a circle hulled with a point r*sqrt(2) above its centre,
     point up). Circles up to ~6 mm bridge acceptably; larger ones must be teardrops.
   - Loops, rings, handles, hooks: a flat plate in a VERTICAL plane; its opening a teardrop (point up); its outline
     tapered to a 45-degree point at the bottom or joined to the body by a 45-degree web. Never a rounded bottom over
     air, and never a lowest point that is not on the bed or on the body (that prints as an island in mid-air).
   - Anything that starts inside a hollow (a neck under a top ring, a post under a lid) sits on a solid plug whose
     underside is a 45-degree cone and which overlaps the solid around it by several mm - not on a point or a flat disc.
4. **Inner cuts follow the outer shape.** If the outside flares at 45 degrees, the inside cut flares the same way at a
   constant wall (horizontal offset = wall * sqrt(2)). A straight cylinder cut through a flared base cuts the part in two.
5. **Avoid `rotate_extrude` profiles that touch or cross x = 0.** OpenSCAD 2021.01 / CGAL then prints
   `ERROR: The given mesh is not closed! Unable to convert to CGAL_Nef_Polyhedron` and silently DROPS that part while
   exiting with 0. Build round bodies from `cylinder(h, d1, d2)` pieces, or keep a profile strictly at x > 0.
6. **Points for hulls:** a tiny triangle `polygon([[-0.4, y - 0.6], [0.4, y - 0.6], [0, y]])`, not `square(0.01)`
   (degenerate faces break the mesh).
7. Walls >= 1.2 mm (2.4 mm is safe for a 0.4 mm nozzle), floors >= 2 mm, `$fn` 48-96, every size a top-level
   variable, no libraries or imports unless asked.
8. **Sits on the bed:** the lowest point at z = 0, with a flat footprint.

`templates/printable_template.scad` has teardrop, radial-hole and loop modules that follow these rules.

## 3. Check from the files (always - "it renders" is not enough)

```
python scripts/check_scad.py model.scad --max 90,90,120
```

It renders with OpenSCAD (found on PATH, in the standard install folders, or via `--openscad` / `OPENSCAD`), then
reads the STL itself and reports: OpenSCAD ERROR lines (= a dropped part), watertightness (every edge shared by exactly
two triangles), the separate pieces with their z ranges (a piece starting above z = 0 floats), the lowest point, the
size against the limit, and a preview PNG. Exit code 0 only when all pass. Then LOOK at the PNG: the numbers do not
show a missing feature, a part on the wrong side, or a joint that is only a point.

## 4. Fix loop

Fix the problems the checker lists, re-run it, and look again. When another model writes the code:

```
python scripts/llm_loop.py spec.txt workdir --base-url http://127.0.0.1:8080/v1 --model <name> --max 90,90,120
```

`llm_loop.py` sends this section's rules as the system prompt and your spec as the request, checks each answer with
`check_scad.py`, and sends the problems back until it passes (any OpenAI-compatible server: llama.cpp, Ollama, vLLM,
LM Studio, or a hosted API with `--api-key` / `OPENAI_API_KEY`). Add one line per visual problem you see in the PNG
(`--feedback "..."` on a re-run starting from the last file with `--start`).

Notes for smaller and local models:
- Reasoning models can deliberate in circles over open choices until the server stops them, and never write code.
  Make every choice in the spec, and end it with "Every choice is already made; do not reconsider. Think briefly,
  then write the code." Use temperature ~0.5-0.6 and a generous token budget.
- Quote the checker's exact lines back. A model cannot see a silently dropped part; if the same shape comes back
  twice, the cause is usually an OpenSCAD ERROR it was not told about.
- Passing the checker is not the end: compare the preview with the request (all features present, sturdy joints).

## 5. Report

The spec, the final `.scad` and `.stl`, the checker's line (size, pieces, watertight), the preview image, what the
model or you changed after the checker passed, and anything not verified (for example: not sliced in a slicer).
