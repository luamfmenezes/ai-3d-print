---
name: sketchboard
description: Shared drawing board between the user and Claude (Excalidraw on localhost:4747), including phone uploads via QR code. Use when the user mentions the board/quadro/desenho, says they drew or sent a photo or scan from the phone, asks to put a render on the board, or when a question is clearer as a picture (e.g. asking which measure is which).
---

# Sketchboard

The deliverable is always the 3D model in SolidCraft. The board is a helper: the user guides with drawings,
text and phone photos; Claude uses it only when a picture genuinely helps (testing an idea, explaining
something hard to say, asking a question about a photo). Never mirror each modeling step on the board.

Code: `tools/sketchboard/` (details in its README). Boards live in `tools/sketchboard/boards/<board>/`.

## Start / check
```bash
curl -s localhost:4747/api/boards || (cd tools/sketchboard && nohup npm start > /tmp/sketchboard.log 2>&1 &)
```
Desktop: http://localhost:4747/?board=<name>. Use one board per project (`tomada`, `persiana`, …); the
board picker (top right) has "+ new board". `node tools/sketchboard/cli.mjs boards` lists them.

## Phone (photos and 3D scans)
- Board top right → **📱 Phone** shows a QR code. The phone must be on the same Wi-Fi. The link holds a token
  (`tools/sketchboard/.phone-token`); requests from other devices without it are refused.
- If the user can't see the button, give them the link: `curl -s localhost:4747/api/phone-link?board=<b>` → `url`.
- The phone page has: Take photo (camera), From library (several), 3D scan / file, a caption field, a live
  picture of the board (so questions Claude puts on the board reach the phone) and "open to draw".
- Each photo is saved upright at full resolution in `boards/<b>/uploads/<time>-<name>.jpg` (EXIF focal length
  kept) and placed on the board with its caption. **Measure on the original, not the board copy.**
- Scans/other files go to `boards/<b>/uploads/` as-is with a 🧊 note on the board.
- List them: `node tools/sketchboard/cli.mjs uploads --board <b>` → element id, original path, size, focal, caption.

## See what the user drew
- Read `tools/sketchboard/boards/<b>/snapshot.png` (re-exported by the open browser after every change).
- `node tools/sketchboard/cli.mjs list --board <b>` gives element ids, author and scene coords.
- Snapshot pixels → scene: `--px` on any draw command, mapping in `snapshot.json`.
- **📏 Measure** (board top right): drag → `|— ? mm —|`, type the value. It is an arrow with bar heads and a
  bound label (`customData.kind = "dimension"`), so the label text is the user's measure; editing it never
  changes the line. Claude draws the same with `cli.mjs dim "55mm" --from x,y --to x,y`.
- Lines the user drew over a phone photo, with a length written next to one ("30cm"), are measurable:
  `node tools/helpers/board_measure.mjs --board <b>` (see the how-to-handle-measures skill).

## Draw / show
```bash
node tools/sketchboard/cli.mjs image render.png --board <b> --label "front view"
node tools/sketchboard/cli.mjs text "A = ?" --x 100 --y 40      # --px to use snapshot pixels
node tools/sketchboard/cli.mjs draw spec.json                   # whole diagram (README "draw spec")
node tools/sketchboard/sc.mjs shot --board <b> --label "v3 iso" '{"view":"iso"}'   # SolidCraft render → board
node tools/sketchboard/cli.mjs clear --author claude            # remove only Claude's marks
```
Claude's marks are violet and tagged `customData.author = "claude"`; the user's are other colors.

## Asking a question with a picture
When a question is about a specific spot or measure in a photo, show it instead of describing it:
1. `python3 tools/helpers/mark_image.py <original.jpg> /tmp/q.png --line "A=x1,y1 x2,y2" --text "A=≈640 mm?" --title "Is A the inner width?"`
   (`--point`, `--box`, `--crop` also available; coordinates are original-photo pixels).
2. `node tools/sketchboard/cli.mjs image /tmp/q.png --board <b> --label "❓ medida A"`
3. Ask in chat too, briefly, and say the picture is on the board (the user may be looking at the phone page).
