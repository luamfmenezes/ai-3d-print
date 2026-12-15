---
name: how-to-handle-measures
description: How to get real-world dimensions for a part - from the user's tape/caliper, manufacturer datasheets found on the web, pixel estimates on phone photos with a reference, or 3D scans - and when to ask instead of guessing. Use whenever a model depends on the size of an existing object (TV, socket, knob, shaft, wall, guitar, appliance) or the user sends photos or a scan to measure from.
---

# Handling measures

A part that has to fit something real is only as good as its measures. For every measure, decide how
precise it must be, get it from the best source available, and record where it came from.

## 1. How precise must it be?
| Kind | Examples | Needs |
|---|---|---|
| **Fit-critical** | shaft/hole fits, screw spacing, snap fits, plug or clip into an existing part, clearance under ~1 mm | ±0.1–0.5 mm |
| **Functional** | a cover that must overlap a plate, a hook depth, a bracket width with slack | ±1–3 mm |
| **Overall / cosmetic** | total size, rounded corners, decoration, anything with lots of slack | ±5 mm or more |

**Rule:** compute the estimate's error bar. If `±` ≤ half of what the fit tolerates → use it, say the value
and the ± in one line, and keep going (don't ask). If not → try a better source (datasheet, standard,
scan); if still not good enough → **ask the user** to measure, showing exactly which measure (section 5).
Photo estimates are never enough for fit-critical measures; scans only rarely (see 4).

## 2. Sources, best first
1. **The user's own measurement** (caliper / tape). Trust it; ask for caliper for anything under ~2 cm that is fit-critical.
2. **Manufacturer data**: identify the item (brand/model from the photo, the label, or ask for a photo of the
   label), then WebSearch for "<brand model> dimensions / manual pdf / datasheet / ficha técnica". Prefer the
   manufacturer's manual or spec sheet; retailer pages are often wrong. Also standards (VESA hole patterns, screw
   sizes, NBR plug/socket standards, A4 = 210×297). Cross-check with a photo estimate: if they disagree by more
   than ~5%, say so and ask.
3. **3D scan** (section 4).
4. **Photo + reference** (section 3).

## 3. Measuring from photos
The user puts a reference in the shot (tape measure, ruler, A4 sheet, credit card 85.6×54.0, a known object).
Work on the full-resolution original: `node tools/sketchboard/cli.mjs uploads --board <b>`.

Find pixel coordinates by looking at the photo (Read it, crop/zoom with PIL when needed; check by marking
the points with `mark_image.py` and looking at the result before trusting them).

**Scale mode** (reference in the same plane, photo roughly square to it):
```bash
python3 tools/helpers/measure.py photo.jpg --ref "812,1990 2410,1985=300mm" --seg "A=900,400 2300,410" --seg "B=..."
```
Several `--ref` → it reports their spread; > 3% means perspective or different planes.

**Plane mode** (four corners of a known rectangle on the surface; corrects perspective):
```bash
python3 tools/helpers/measure.py photo.jpg --plane "x,y x,y x,y x,y=210x297mm" --seg "A=..." --rectify /tmp/top.png
```
Corners in order TL, TR, BR, BL. `--rectify` writes a top-down picture with a mm grid; useful to read many
sizes or trace an outline.

**User-drawn lines on the board**: the user draws a line over the tape's known span with "30cm" next to it and
lines (labelled "A", "B" or nothing) over what they want; then
`node tools/helpers/board_measure.mjs --board <b>` measures every line on every phone photo.

Error sources the ± does NOT include: things out of the reference plane (10% farther from the camera reads ~10%
smaller), lens distortion near the edges, a bent or slanted tape. Say so when they apply.

Good-photo tips to give the user: reference flat on the same surface and along the dimension; camera square
to the surface and a bit far back with zoom (less perspective); whole object in frame; good light; a second
photo from the side for depths.

## 4. 3D scans
Phone apps: with LiDAR (iPhone Pro) "3d Scanner App", Polycam or Scaniverse; without LiDAR, photogrammetry/
Object Capture modes. Export **OBJ, STL, PLY or USDZ** and send it from the phone page (🧊 button).
Typical accuracy: LiDAR room/large objects ±1–2 cm; object/photogrammetry mode ±1–2 mm at best; photogrammetry
scale can be off unless there is a reference: check one dimension against a tape measure.

```bash
python3 tools/helpers/generate_preview_from_mesh.py scan.usdz --png /tmp/scan.png --y-up            # info, sizes, views
python3 tools/helpers/generate_preview_from_mesh.py scan.obj --units m --y-up --to-stl /tmp/scan.stl # mm STL
```
Scans are usually metres and Y-up: check `units` and `size_mm` against something known before using them.
In SolidCraft (`find_commands` for exact params): `file.insert_mesh` (stl/obj/ply/glb/3mf) or `pointcloud.insert`
(ply/e57/xyz…), `scan.align` to put the reference surface on a plane, `mesh.section_stack` /
`sketch.fit_curves_to_section` to turn sections into sketch geometry, then model around it and check with
`inspect.interference` / `pointcloud.deviation`. The scan is a reference, never the part.

## 5. Asking
Ask when the measure is fit-critical and no source gives it within tolerance, or sources disagree. Ask once,
grouped (all the measures you need), and make it unambiguous with a picture on the board (sketchboard skill,
"Asking a question with a picture"): letters on the photo, your current estimate next to each ("A ≈ 64 mm?"),
and which tool fits (caliper / tape). Don't ask for measures you can get within tolerance yourself.

## 6. Record
Each project README (`projects/<name>/README.md`) keeps a **Medidas** table: name, value, source
(user / datasheet + URL / photo ±x / scan / estimated), and whether it is still an estimate. Parameters in the
SolidCraft model use the same names. Mark estimated values clearly so they get confirmed before printing.
