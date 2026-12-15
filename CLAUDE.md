# 3D modeling workspace

The user designs real objects to 3D-print (replacement knobs, covers, holders). The deliverable is the
**3D model in SolidCraft** and, once approved, the printed part.

## Layout
```
CLAUDE.md
.claude/skills/
  sketchboard/               shared drawing board + phone photos/scans (QR code)
  how-to-handle-measures/    where dimensions come from, photo/scan estimates, when to ask
  how-to-control-3d-print/   slice + print on the Ender-3 V3 KE, troubleshooting
tools/
  sketchboard/               board server (localhost:4747), cli.mjs, sc.mjs (SolidCraft bridge), boards/
  helpers/                   measure.py, board_measure.mjs, mark_image.py, generate_preview_from_mesh.py,
                             generate_preview_from_gcode.py, generate_section_from_gcode.py
  print/                     prepare_for_print.mjs, print.mjs, printer.mjs, flatten_presets.mjs, profiles/
projects/<name>/             one folder per object: .sc model, STL/3MF/G-code, renders, README.md
```

## How we work
- Build directly in 3D. The board is a helper: read it when the user refers to a drawing or photo; draw only
  when a picture genuinely helps (testing an idea, explaining, asking about a photo). No per-step drawings.
- Measures: follow the **how-to-handle-measures** skill. Estimate and go when the error bar fits the
  tolerance; ask (with a marked picture on the board) when the measure is fit-critical and uncertain.
- Printing: follow **how-to-control-3d-print**. Remodel → show → wait for the user's OK → slice → print.
- Each project's `README.md` holds its context: files, parameters, **Medidas** (value + source + estimated?),
  print settings, version history, open items. Read it first when resuming; update it when things change.
- New project: `projects/<kebab-name>/` + README + a board of the same name.
- Don't change the user's design without being asked; screenshots/inspect/measure are fine.

## SolidCraft (live CAD app)
Must run with a control port: `open -a SolidCraft --args --control 7878` (check `nc -z 127.0.0.1 7878`; ask before
relaunching, it can lose unsaved work).
- MCP: `.mcp.json` registers `solidcraft-live` (drives the open app; the user watches). Before modeling read its
  skill guides (`skill_reference`, or `solidcraft-cli skill solidcraft-modeling`).
- No MCP tools loaded? Bridge: `node tools/sketchboard/sc.mjs tools | call <tool> '<json>'`.
- Model render → board: `node tools/sketchboard/sc.mjs shot --board <b> --label "..." ['{"view":"front"}']`.
- Save designs as `projects/<name>/<name>.sc` (the MCP may only write inside this repo).
