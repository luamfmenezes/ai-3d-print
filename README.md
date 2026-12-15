# 3D modeling workspace

A workspace for designing real objects and 3D-printing them with Claude Code as a modeling partner:
replacement knobs, wall-plate covers, holders, brackets.

You explain what you need with drawings, phone photos and 3D scans. Claude works out the measurements,
builds the model live in **SolidCraft**, shows it to you, and prints it on the **Ender-3 V3 KE** once you
approve.

```
idea / broken part ──► photos, scans, drawings ──► measures ──► 3D model ──► your OK ──► print
                        (phone → sketchboard)      (± known)    (SolidCraft)            (Ender-3 V3 KE)
```

<table>
  <tr>
    <td align="center"><img src="docs/images/sketchboard.jpg" width="420" alt="Sketchboard with renders of the air fryer knob and notes"></td>
    <td align="center"><img src="docs/images/solidcraft.jpg" width="420" alt="Wall switch plate cover modeled in SolidCraft"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Sketchboard</b>: renders, notes and marks for the air fryer knob</sub></td>
    <td align="center"><sub><b>SolidCraft</b>: the wall switch plate cover (<code>projects/capa-tomada</code>)</sub></td>
  </tr>
</table>

## What it can do

| | |
|---|---|
| **Sketchboard** | A shared Excalidraw board at http://localhost:4747. You draw in the browser and Claude draws through a CLI. Both see the same board, and it's saved to disk. There is one board per project. |
| **Phone uploads** | Click **📱 Phone** on the board and scan the QR code. From the phone you can take photos, pick several from the library, or send 3D scan files. They land on the board right away. |
| **Measures** | Estimates sizes from photos using a reference in the shot (tape measure, ruler, A4 sheet), with an error bar. It can also correct perspective, look up manufacturer dimensions, or read a 3D scan. When a size is critical and uncertain, Claude asks you, with a marked picture on the board showing exactly which measure. |
| **3D scans** | Imports OBJ, STL, PLY and USDZ files from phone scanner apps. It fixes units (scans are usually in metres), renders views with dimensions, and brings the scan into SolidCraft as a reference. |
| **Printing** | Slices without opening the slicer window (OrcaSlicer with your Creality Print presets), adds the printer-screen thumbnail and makes a preview. After your OK it uploads, starts and monitors the print. |

## Requirements

- macOS, with the Mac and phone on the same Wi-Fi
- [Claude Code](https://claude.com/claude-code)
- Node.js 22 or newer, and Python 3 with `Pillow` and `numpy` (`pip3 install pillow numpy`)
- **SolidCraft** (`/Applications/SolidCraft.app`)
- **OrcaSlicer** (`brew install --cask orcaslicer`), used only from the command line
- **Creality Print 7.3** with the Ender-3 V3 KE added (its presets are reused)
- Optional: a phone 3D scanner app such as 3d Scanner App, Polycam or Scaniverse

## Setup

```bash
cd tools/sketchboard && npm install && npm start      # board → http://localhost:4747
open -a SolidCraft --args --control 7878               # SolidCraft with its control port, for Claude
claude                                                 # from the repo root
```

`.mcp.json` connects Claude Code to the running SolidCraft (`solidcraft-live`).
Run `npm start -- --local-only` to keep the board on this Mac only (no phone access).

## Daily workflow

1. **Start a project.** Ask Claude for it. It creates a `projects/<name>/` folder and a board with the same name.
2. **Show the object.** Open the board, tap **📱 Phone**, scan the QR code and take photos. Put a tape measure
   or an A4 sheet in the shot, and add a caption ("TV back, tape along the bottom edge").
3. **Measures.** Claude estimates what it can and tells you the ± for each one. It asks only when something must
   fit precisely and the estimate isn't good enough. You can also draw lines over a photo on the board and write
   a known length next to one ("30cm"). Claude then measures the other lines.
4. **Model.** Claude builds in SolidCraft while you watch the viewport. Renders go on the board when useful.
5. **Print.** Claude slices and shows you the preview, time and grams. **Nothing prints until you say ok.**
6. **Record.** The project README keeps the measures and where each one came from, the parameters, print
   settings and version history.

## Layout

```
CLAUDE.md                        instructions Claude reads in every session
.claude/skills/
  sketchboard/                   board, phone uploads, asking questions with pictures
  how-to-handle-measures/        precision levels, sources, photo and scan methods, when to ask
  how-to-control-3d-print/       slice → approve → print → monitor, troubleshooting
tools/
  sketchboard/                   board server, cli.mjs (draw), sc.mjs (SolidCraft bridge), boards/
  helpers/                       measuring and preview scripts (table below)
  print/                         prepare_for_print.mjs, print.mjs, printer.mjs, flatten_presets.mjs, profiles/
projects/
  airfryer-botao/                replacement timer knob for an air fryer
  capa-tomada/                   wall switch plate cover
  suporte-violao/                wall hanger for a classical guitar
```

## Tools

| Command | What it does |
|---|---|
| `node tools/sketchboard/cli.mjs boards \| uploads \| list` | List boards, phone uploads (with original files), or elements |
| `node tools/sketchboard/cli.mjs image x.png --label "..."` | Put an image on the board; `text`, `arrow`, `draw spec.json` and more in its README |
| `node tools/sketchboard/sc.mjs shot --label "iso"` | Render the open SolidCraft model onto the board |
| `python3 tools/helpers/measure.py photo.jpg --ref "…=300mm" --seg "A=…"` | Sizes from pixels, with ±; `--plane` for photos taken at an angle |
| `node tools/helpers/board_measure.mjs --board <b>` | Measure the lines drawn over photos on a board |
| `python3 tools/helpers/mark_image.py in.jpg out.png --line "A=…"` | Lettered marks on a photo, for questions |
| `python3 tools/helpers/generate_preview_from_mesh.py scan.usdz --png v.png` | Mesh or scan info, views with dimensions, `--to-stl` |
| `python3 tools/helpers/generate_preview_from_gcode.py x.gcode out.png` | Preview of a sliced file |
| `python3 tools/helpers/generate_section_from_gcode.py x.gcode out.png` | Cross-section of a sliced file |
| `node tools/print/prepare_for_print.mjs part.stl --profile liso` | Slice, add thumbnails, write a preview |
| `node tools/print/print.mjs status \| send x.gcode --yes \| home-test` | Printer status, print an approved file, diagnose |

## Privacy and git

- The phone link carries a token (`tools/sketchboard/.phone-token`). Devices on the Wi-Fi without it are refused.
  To change it, delete the file and restart the server.
- Full-resolution phone photos (`tools/sketchboard/boards/*/uploads/`), the token, the cached printer address
  and SolidCraft lock files are not committed (see `.gitignore`).
