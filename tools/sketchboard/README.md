# Sketchboard

A shared whiteboard for discussing 3D ideas: you draw in the browser, Claude draws via a CLI,
and both see the same board. Built on Excalidraw, with state stored on disk.

## Start

    cd tools/sketchboard && npm start   # → http://localhost:4747   (?board=<name> for other boards)
    npm start -- --local-only           # this Mac only (no phone access)

## How it works

- **State on disk** in `boards/<name>/`: `scene.json` (elements), `files/` (images), so refreshing or
  restarting never loses anything. Saves happen automatically ~0.4s after each change.
- **Live sync:** when Claude edits `scene.json`, the open browser updates automatically (status pill turns violet).
- **Claude's eyes:** the browser exports `snapshot.png` (+ `snapshot.json` with the pixel→scene mapping)
  after every change, so Claude can look at what you drew.
- You can paste or drag screenshots straight into the board (Cmd+V).
- Claude's marks are violet (`#7048e8`) and tagged `customData.author = "claude"`.

## Phone

The server also listens on the LAN. **📱 Phone** (top right of the board) shows a QR code; scan it with the
phone on the same Wi-Fi. The phone page takes photos (camera or library, with a caption) and 3D scans/files,
and shows a live picture of the board. Requests from other devices need the token in `.phone-token`
(it is inside the QR link); delete that file and restart to change it.

- Photos: original saved upright, full size, EXIF kept → `boards/<b>/uploads/<time>-<name>.jpg`; a lighter copy
  goes on the board, with `customData.original` pointing at the original (used by `tools/helpers/board_measure.mjs`).
- Scans/files: saved as-is in `boards/<b>/uploads/`, with a note on the board.
- Board picker (top right) switches boards or creates one ("+ new board").

## Claude's CLI

    node cli.mjs boards | uploads | list | snapshot
    node cli.mjs image shot.png [--x --y --w] [--label "front view"]
    node cli.mjs text "too thin here" --x 120 --y 40
    node cli.mjs rect|ellipse --x --y --w --h
    node cli.mjs arrow --from x,y --to x,y [--label "..."]
    node cli.mjs dim "55mm" --from x,y --to x,y      # measure line |— 55mm —| (same as the board's 📏 Measure tool)
    node cli.mjs line --points "x,y x,y ..." [--closed]
    node cli.mjs delete <id...> | clear [--author claude]
    # common: --board name  --color "#e03131"  --dashed  --px (coords = pixels in snapshot.png)

## SolidCraft bridge

Start SolidCraft with the control port: `open -a SolidCraft --args --control 7878`

    node sc.mjs tools                                   # MCP tools of the live app
    node sc.mjs call inspect_design '{}'                # any tool
    node sc.mjs shot --label "iso"                      # render the model → onto the board
    node sc.mjs shot '{"view":"front","grid":false}'    # with screenshot options

## draw spec (whole diagrams in one command)

    node cli.mjs draw spec.json      # or: ... | node cli.mjs draw -

```json
{ "title": "Option A: L-bracket, side view",
  "origin": [0, 0],              // optional scene position; default: right of existing content
  "group": true,                 // default: all items move together
  "items": [
    {"t":"line", "points":[[0,0],[0,200],[160,200]], "closed":true, "fill":"#a5d8ff", "color":"#1e1e1e"},
    {"t":"rect", "x":0, "y":0, "w":200, "h":70, "text":"centered label", "fill":"#d3f9d8"},
    {"t":"ellipse"|"diamond", "x":.., "y":.., "w":.., "h":.., "dashed":true},
    {"t":"text", "x":.., "y":.., "text":"note", "size":20},
    {"t":"arrow", "from":[x,y], "to":[x,y], "label":"callout at the tail", "both":false},
    {"t":"dim", "from":[x,y], "to":[x,y], "label":"160 mm"},
    {"t":"image", "file":"render.png", "x":0, "y":0, "w":600}
  ]}
```
Per-item style: `color`, `fill`, `fillStyle` (solid|hachure|cross-hatch), `dashed`, `width`, `opacity`, `roughness` (0 = clean CAD-like lines).
